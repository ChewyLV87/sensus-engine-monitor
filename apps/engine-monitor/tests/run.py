#!/usr/bin/env python3
"""Uses the built package in the simulator, several scenes at a time.

  run.py package-folder/ output-folder/

Every `look` in a scene is also checked for mistakes in the screen (sim/ihu_look.py has the steps and the checks).
This shows that the program works against stand-ins for Qt and the HMI. It does not show that a car accepts it."""
import re
import shutil
import struct
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

APP, out = Path(__file__).resolve().parents[1], Path(sys.argv[2])
sys.path.insert(0, str(APP.parents[1] / 'sim'))
import ihu_look  # noqa: E402
import ihu_logs  # noqa: E402
import ihu_loop  # noqa: E402
import ihu_trouble  # noqa: E402

DATA, LOGS = 'root/HDD3/Qt/0x000000E7/data', 'root/HDD3/homebrew/logs/EngineMonitor'


def saved(text, number=1):
    """a file as unit::save writes it"""
    b = text.encode()
    return b'IHU1' + struct.pack('<III', number, len(b), zlib.crc32(struct.pack('<II', number, len(b)) + b)) + b


def kept(d, name):
    """what unit::load would find in the scene's folder after the run"""
    files = [f.read_bytes() for f in (d / DATA).glob(name + '.[ab]')]
    return max(files, key=lambda b: struct.unpack('<I', b[4:8]))[16:].decode() if files else None


# ---- the app's own scenes: add one for each thing the app does ----
# name -> steps; then optionally: files before the start, what must be saved after it (None: nothing), arguments for the simulator such as ('--date', '2027-01-31')
SCENES = {
    'tile': (['tile', 'expect NO DATA', 'look', 'tap Open', 'expect NO DATA'],),
    'dashboard': (['full', 'expect NO DATA', 'expect TURBO BOOST', 'expect TORQUE', 'look'],),
    'demo': (['full', 'tap Settings', 'tap Data', 'tap Demo readings', 'tap Back', 'expect DEMO DATA', 'expect 1.42', 'expect 412', 'look'],),
    'performance': (['full', 'tap Settings', 'tap Red', 'tap Back', 'expect NO DATA', 'look'], {}, {'engine-prefs-ref': '10 0 0 2 1 3 4 6 8 9 7 5 10'}),
    'again': (['full', 'expect COOLANT', 'expect POWER', 'expect NO DATA', 'look'], {'engine-prefs-ref.a': saved('2 1 3 1 0 2 4 5 6 7 8 9 10')}),
    'no-disk': (['full', 'tap Settings', 'tap Red', 'tap Back', 'expect NO DATA', 'look'], {}, {'engine-prefs-ref': None}, ('--fail', 'disk')),
    'junk': (['full', 'expect TURBO BOOST', 'expect NO DATA', 'look'], {'engine-prefs-ref.a': saved('bad')},),
}


# An invalid destination is rejected on the GUI thread before any network API.
# Real/simulated permission denials are not bypassed; transport is tested by host mocks.
SCENES['wifi-ui'] = (['full', 'tap Settings', 'tap Link', 'expect IPHONE LINK TEST', 'tap Test Wi-Fi link', 'expect Enter a private IPv4 address.', 'expect TEST DATA ONLY', 'look', 'tap Back', 'expect NO DATA'],)
SCENES['live-ui'] = (['full', 'tap Settings', 'tap Data', 'tap iPhone live link', 'expect LIVE PHONE LINK', 'tap Live link', 'expect Enter a private IPv4 address.', 'tap Back', 'expect NO DATA'],)
SCENES['reference-trip'] = (['full', 'tap Trip', 'expect TRIP RECORDING', 'tap Live', 'expect NO DATA'],)

# ---- what holds for every app; no need to change it ----
def scene(name, args=(), want=()):
    steps, files, after, args = (SCENES[name] + ({}, {}, ())[len(SCENES[name]) - 1:]) if name in SCENES else (UNIT[name][0], {}, {}, args)
    d = out / name
    (d / DATA).mkdir(parents=True)
    (d / LOGS).mkdir(parents=True)
    (d / LOGS / 'view.log').write_text('the run before')
    (d / 'root/UH1').mkdir()                                       # a USB stick
    for f, b in files.items(): (d / DATA / f).write_bytes(b)
    log, code = ihu_look.run(APP, steps, d, args=args)
    (d / 'log.txt').write_text(log)
    bad = [ln for ln in log.splitlines() if re.search('PROBLEM|ERROR|NOT |panick|Traceback', ln)] + [f'exit code {code}'] * bool(code)
    bad += [f'no {t!r} in the log' for t in want if t not in log]
    bad += [f'{f.stem}: {m}' for f in sorted(d.glob('*.json')) for m in ihu_look.mistakes(f, APP)]
    bad += [f'saved {k} is {kept(d, k)!r}, not {v!r}' for k, v in after.items() if kept(d, k) != v]
    bad += [f'{f} is not on the USB stick' for f in ('EngineMonitor.log', 'EngineMonitor-before.log') if 'disk' not in args and not (d / 'root/UH1' / f).exists()]
    if name == 'idle' and (fps := [1000 * int(m[1]) / int(m[2]) for m in re.finditer(r'(\d+) frames in (\d+) ms', log)][1:]) and max(fps) > 5:
        bad.append(f'nothing changes on the tile, yet it draws {max(fps):.0f} times a second')
    return bad


# name -> steps, arguments for the simulator, texts that must be in the log
UNIT = {
    'idle': (['tile', 'wait 10.5'], (), ()),
    'a15': (['tile', 'wait 1', 'full', 'hide'], ('--cpu', 'a15'), ('hidden',)),                       # the processor of the IHU 3.2
    'no-hmi': (['wait 2'], ('--without', 'iviextension.dll'), ('IVIExtension.dll: error', 'state 4', 'first frame')),
}

shutil.rmtree(out, ignore_errors=True)
with ThreadPoolExecutor(5) as pool:
    loop = pool.submit(ihu_loop.check, APP / 'build/pkg', out / 'loop')      # starts that fail right after the unit's own
    results = dict(zip((*SCENES, *UNIT), pool.map(lambda n: scene(n, *UNIT.get(n, ((),))[1:]), (*SCENES, *UNIT))))
    results['loop'] = loop.result()
    results['trouble'] = ihu_trouble.check(APP / 'build/pkg', out / 'trouble')        # no memory, no disk and the like
    results['logs'] = ihu_logs.check(APP / 'build/pkg', out / 'logs')                 # where they are, and how many
for name, bad in results.items():
    print('PASS' if not bad else 'FAIL', name, *bad, sep='  ')
sys.exit(int(any(results.values())))


