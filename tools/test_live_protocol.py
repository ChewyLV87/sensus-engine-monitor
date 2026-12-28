#!/usr/bin/env python3
"""Offline authentication and exact telemetry wire-format tests, no vehicle I/O."""
import ctypes as C
import hashlib
import hmac
from pathlib import Path
import subprocess
import tempfile
import unittest

KEY = b'123456789012345678901234'  # fixture only, not a deployed key
NONCE = b'0123456789abcdef0123456789abcdef'
FIELDS = ('boost', 'power', 'torque', 'coolant', 'oil', 'gforce', 'soot', 'fuel', 'oillevel', 'adblue', 'supply')
VALUES = ('1420', '185500', '412000', '92000', '98000', 'NA', 'NA', '7400', 'NA', 'NA', '12500')
def mac(data):
    return hmac.new(KEY, data, hashlib.sha256).hexdigest().encode()
def signed(body):
    return body + b'mac=' + mac(body) + b'\n'
def payload(mode=b'LIVE', nonce=NONCE, values=VALUES):
    return b'EMLINK/2 ' + mode + b'\nnonce=' + nonce + b'\n' + ''.join(f'{k}={v}\n' for k,v in zip(FIELDS,values)).encode()
class Snapshot(C.Structure):
    _fields_ = [('milli', C.c_int * 11), ('present', C.c_uint)]
class Protocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        path = Path(cls.tmp.name) / 'live.so'
        host = Path(__file__).resolve().parents[1] / 'apps/engine-monitor/host'
        subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-shared','-fPIC',str(host/'live_protocol.c'),'-o',str(path)],check=True)
        cls.lib = C.CDLL(str(path))
        cls.lib.engine_live_parse.argtypes = [C.c_char_p,C.c_uint,C.c_char_p,C.c_char_p,C.POINTER(Snapshot)]
        cls.lib.engine_live_mac.argtypes = [C.c_char_p,C.c_char_p,C.c_uint,C.c_void_p]
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def parse(self, body, nonce=NONCE, key=KEY):
        out = Snapshot()
        out.present = 0xffffffff
        ok = self.lib.engine_live_parse(body,len(body),key,nonce,C.byref(out))
        return ok,out
    def test_digest_matches_python(self):
        for size in (0,1,37,55,56,63,64,65,123,256,512):
            data=b'x'*size
            res=C.create_string_buffer(64)
            self.lib.engine_live_mac(KEY,data,len(data),res)
            self.assertEqual(res.raw,mac(data))
    def test_live_values(self):
        ok,out=self.parse(signed(payload()))
        self.assertEqual(ok,1)
        self.assertEqual(out.present,sum(1<<i for i,v in enumerate(VALUES) if v!='NA'))
        self.assertEqual(list(out.milli),[0 if v=='NA' else int(v) for v in VALUES])
    def test_rejects_bad_data(self):
        body=payload()
        for bad in (signed(payload(b'TEST')), signed(payload(b'SIM')), signed(body.replace(b'boost=1420',b'boost=6000')), signed(body.replace(b'fuel=7400',b'fuel=bad')), signed(body.replace(b'coolant=92000\n',b'')), signed(body+b'extra=1\n'), signed(body)[:-1], signed(body).replace(b'412000',b'413000'),b'', b'x'*513):
            with self.subTest(bad=bad[:40]):
                ok,out=self.parse(bad)
                self.assertEqual((ok,out.present),(0,0))
    def test_nonce_and_key(self):
        for nonce,key in ((b'0'*32,KEY),(NONCE,b'9'*24),(NONCE,b'123')):
            ok,out=self.parse(signed(payload()),nonce,key)
            self.assertEqual((ok,out.present),(0,0))
    def test_valid_zero_not_missing(self):
        ok,out=self.parse(signed(payload(values=('0',)+('NA',)*10)))
        self.assertEqual((ok,out.present,out.milli[0]),(1,1,0))
if __name__ == '__main__': unittest.main()
