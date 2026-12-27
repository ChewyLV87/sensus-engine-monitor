#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Short, opt-in local link test. Never accesses an adapter, ECU or files."""
import argparse
import http.client
import ipaddress
import socket
import time

PORT = 18765
PATH = '/engine-monitor/test'
# Intentionally invented values; never replace with actual vehicle readings.
BODY = (b'EMLINK/1 TEST\ncoolant_c10=720\noil_c10=615\n'
        b'gearbox_c10=540\nbattery_mv=12400\nboost_abs_mbar=1030\n')
FIELDS = (('coolant_c10', -400, 2000), ('oil_c10', -400, 2000),
          ('gearbox_c10', -400, 2000), ('battery_mv', 0, 20000),
          ('boost_abs_mbar', 0, 6000))
NETWORKS = tuple(ipaddress.IPv4Network(n) for n in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))


def local_ip(value):
    addr = ipaddress.IPv4Address(value)
    if addr != ipaddress.IPv4Address('127.0.0.1') and not any(addr in n for n in NETWORKS):
        raise ValueError('Specify an explicit private IPv4 address or 127.0.0.1')
    return str(addr)


def parse(body):
    if len(body) > 160 or not body.endswith(b'\n'):
        raise ValueError('Invalid snapshot length')
    lines = body[:-1].decode('ascii').split('\n')
    if len(lines) != 6 or lines[0] != 'EMLINK/1 TEST':
        raise ValueError('Not a synthetic test snapshot')
    result = {}
    for line, (field, lo, hi) in zip(lines[1:], FIELDS):
        if not line.startswith(field + '='):
            raise ValueError('Unexpected field')
        raw = line[len(field)+1:]
        if raw == 'NA':
            result[field] = None
            continue
        digits = raw[1:] if raw.startswith('-') else raw
        if not (1 <= len(digits) <= 5 and digits.isdigit()):
            raise ValueError('Bad number')
        val = int(raw)
        if not lo <= val <= hi:
            raise ValueError('Out of range')
        result[field] = val
    return result


def make_listener(address, port=PORT):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((local_ip(address), port))
        sock.listen(1)
    except BaseException:
        sock.close()
        raise
    return sock


def serve_one(listener, duration=120):
    """One fixed endpoint, no directory serving, no commands or uploads."""
    deadline = time.monotonic() + duration
    while time.monotonic() < deadline:
        listener.settimeout(max(0.01, deadline-time.monotonic()))
        try:
            conn, peer = listener.accept()
        except socket.timeout:
            return False
        with conn:
            try:
                local_ip(peer[0])
                request = bytearray()
                end = min(deadline, time.monotonic()+2)
                while b'\r\n\r\n' not in request and len(request) < 1024:
                    left = end-time.monotonic()
                    if left <= 0:
                        break
                    conn.settimeout(left)
                    chunk = conn.recv(1024-len(request))
                    if not chunk:
                        break
                    request.extend(chunk)
                header, sep, remainder = request.partition(b'\r\n\r\n')
                first = header.split(b'\r\n',1)[0]
                allowed = (sep and not remainder and first in (
                    b'GET /engine-monitor/test HTTP/1.0', b'GET /engine-monitor/test HTTP/1.1'))
                conn.settimeout(max(0.01, min(1, deadline-time.monotonic())))
                if not allowed:
                    conn.sendall(b'HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
                    continue
                conn.sendall(b'HTTP/1.0 200 OK\r\nContent-Type: text/plain\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: '
                             + str(len(BODY)).encode('ascii') + b'\r\n\r\n' + BODY)
                return True
            except (OSError, ValueError):
                continue
    return False


def receive(address, port=PORT):
    conn = http.client.HTTPConnection(local_ip(address), port, timeout=3)
    try:
        conn.request('GET', PATH, headers={'Connection': 'close'})
        response = conn.getresponse()
        lengths = [v for k,v in response.getheaders() if k.lower() == 'content-length']
        if response.status != 200 or len(lengths) != 1 or not lengths[0].isdigit():
            raise ValueError('Invalid HTTP response')
        length = int(lengths[0])
        if not 0 < length <= 160 or response.getheader('Transfer-Encoding') is not None:
            raise ValueError('Invalid response length')
        body = response.read(length)
        if len(body) != length:
            raise ValueError('Incomplete body')
        return parse(body)
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('serve', 'receive'))
    parser.add_argument('address', help='Explicit device IPv4 address (private or loopback)')
    args = parser.parse_args()
    try:
        address = local_ip(args.address)
        if args.mode == 'serve':
            with make_listener(address) as listener:
                print(f'SYNTHETIC TEST ONLY: {address}:{PORT}. Waiting up to 120 s for one request.', flush=True)
                ok = serve_one(listener)
                print('Test snapshot sent.' if ok else 'Timed out; no test completed.')
                return 0 if ok else 1
        print('TEST DATA — NOT LIVE:', receive(address))
        return 0
    except (OSError, ValueError, http.client.HTTPException) as exc:
        print(f'Link test failed: {exc}')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
