#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import ctypes
import http.client
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
import engine_wifi_test as link


class Snapshot(ctypes.Structure):
    _fields_ = [(name, ctypes.c_int) for name, _, _ in link.FIELDS] + [('present', ctypes.c_uint)]


class TestSnapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        lib = Path(cls.tmp.name) / 'parser.so'
        source = Path(__file__).resolve().parents[1] / 'apps/engine-monitor/host/wifi_test_snapshot.c'
        subprocess.run(['cc', '-shared', '-fPIC', '-std=c99', '-Wall', '-Wextra', '-Werror',
                        str(source), '-o', str(lib)], check=True)
        cls.cparse = ctypes.CDLL(str(lib)).engine_wifi_test_parse
        cls.cparse.argtypes = [ctypes.c_char_p, ctypes.c_uint, ctypes.POINTER(Snapshot)]
        cls.cparse.restype = ctypes.c_int

    def assert_agree(self, body, valid=True):
        out = Snapshot()
        out.present = 31
        ok = self.cparse(body, len(body), ctypes.byref(out))
        self.assertEqual(bool(ok), valid)
        if valid:
            py = link.parse(body)
            for i, (name, value) in enumerate(py.items()):
                self.assertEqual(bool(out.present & (1 << i)), value is not None)
                self.assertEqual(getattr(out, name), 0 if value is None else value)
        else:
            with self.assertRaises((ValueError, UnicodeError)):
                link.parse(body)
            self.assertEqual(out.present, 0)

    def test_synthetic_snapshot(self):
        self.assert_agree(link.BODY)

    def test_missing_and_negative(self):
        self.assert_agree(link.BODY.replace(b'720', b'-15').replace(b'615', b'NA'))

    def test_missing_all(self):
        self.assert_agree(b'EMLINK/1 TEST\n' + b''.join(name.encode()+b'=NA\n' for name, *_ in link.FIELDS))

    def test_invalid_snapshots(self):
        for body in (b'', link.BODY[:-1], link.BODY+b'\n', link.BODY+b'x'*160,
                     link.BODY.replace(b'TEST', b'LIVE'), link.BODY.replace(b'720', b'2001'),
                     link.BODY.replace(b'615', b'-401'), link.BODY.replace(b'12400', b'20001'),
                     link.BODY.replace(b'1030', b'6001'), link.BODY.replace(b'1030', b'0.9'),
                     link.BODY.replace(b'720', b'+12'), link.BODY.replace(b'720', b'12e3'),
                     link.BODY.replace(b'720', b'123456'), link.BODY.replace(b'720', b'\xff'),
                     link.BODY.replace(b'oil_c10=', b'coolant_c10='), link.BODY.replace(b'720', b' ..')):
            with self.subTest(body=body):
                self.assert_agree(body, False)

    def test_local_ip_only(self):
        for addr in ('127.0.0.1','172.20.10.1','192.168.10.2','10.0.0.1'):
            self.assertEqual(link.local_ip(addr), addr)
        for addr in ('8.8.8.8','0.0.0.0','::1','localhost','224.0.0.1'):
            with self.assertRaises(ValueError):
                link.local_ip(addr)

    def test_network_roundtrip_and_wrong_path(self):
        # Host-only loopback; never touches a real vehicle or another host.
        with link.make_listener('127.0.0.1', 0) as listener:
            port = listener.getsockname()[1]
            result = []
            worker = threading.Thread(target=lambda: result.append(link.serve_one(listener, 4)))
            worker.start()
            try:
                conn = http.client.HTTPConnection('127.0.0.1', port, timeout=1)
                try:
                    conn.request('GET', '/other-path')
                    self.assertEqual(conn.getresponse().status, 404)
                finally:
                    conn.close()
                self.assertEqual(link.receive('127.0.0.1', port), link.parse(link.BODY))
            finally:
                worker.join(5)
            self.assertEqual(result, [True])

    def test_no_client_timeout(self):
        with link.make_listener('127.0.0.1', 0) as listener:
            self.assertFalse(link.serve_one(listener, 0.02))

if __name__ == '__main__':
    unittest.main()
