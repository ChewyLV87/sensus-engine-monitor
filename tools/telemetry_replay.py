#!/usr/bin/env python3
"""Convert normalized, offline telemetry CSV into Engine Monitor replay frames.

No vehicle connection, diagnostic commands, or network access.
"""
import argparse
import csv
from datetime import datetime
import math
from pathlib import Path
import unittest

# Display order must match METRICS in apps/engine-monitor/src/lib.rs.
DISPLAY = ("boost", "horsepower", "torque", "coolant", "oil_temp", "gforce",
           "dpf_soot", "fuel_consumption", "oil_level", "adblue", "battery_12v")
# Conservative sanity limits; not assertions about any particular car.
FIELDS = {
    "boost": ("bar", -1, 8), "horsepower": ("hp", 0, 1500),
    "torque": ("Nm", -1500, 1500), "coolant": ("degC", -45, 160),
    "oil_temp": ("degC", -45, 180), "gforce": ("g", 0, 5),
    "dpf_soot": ("g", 0, 150), "fuel_consumption": ("L/100km", 0, 300),
    "oil_level": ("%", 0, 100), "adblue": ("%", 0, 100),
    "battery_12v": ("V", 5, 20), "map_abs": ("kPa", 0, 900),
    "barometer": ("kPa", 50, 120), "rpm": ("rpm", 0, 9000),
    "torque_actual_pct": ("%", -125, 125), "torque_ref": ("Nm", 1, 1500),
    "speed": ("km/h", 0, 350), "fuel_rate": ("L/h", 0, 300),
}
COLUMNS = ["time_utc", "signal", "value", "unit", "quality"]
MAX_FRAMES = 10000
MAX_ROWS = MAX_FRAMES * len(FIELDS)

def normalized_frames(rows):
    """Only combine values from exactly the same timestamp; never carry stale data."""
    snapshots = {}
    seen = set()
    for i, row in enumerate(rows, 1):
        if i > MAX_ROWS:
            raise ValueError("Recording too large")
        if set(row) != set(COLUMNS) or any(row[k] is None for k in COLUMNS):
            raise ValueError("Malformed CSV row")
        signal = row["signal"]
        if signal not in FIELDS:
            continue  # unknown signals never reach the UI
        t = datetime.fromisoformat(row["time_utc"].replace("Z", "+00:00"))
        if t.utcoffset() is None or t.utcoffset().total_seconds() != 0:
            raise ValueError("time_utc must include UTC timezone")
        snapshot = snapshots.setdefault(t, {})
        if len(snapshots) > MAX_FRAMES:
            raise ValueError("Too many frames")
        key = (t, signal)
        if key in seen:
            # Even duplicates with equal values are ambiguous.
            snapshot[signal] = None
            continue
        seen.add(key)
        unit, low, high = FIELDS[signal]
        if row["quality"] != "valid" or row["unit"] != unit:
            snapshot[signal] = None
            continue
        try:
            n = float(row["value"])
        except (ValueError, TypeError):
            n = math.nan
        snapshot[signal] = n if math.isfinite(n) and low <= n <= high else None

    def derive(s, target, operands, fn):
        # A supplied but invalid direct reading is never silently replaced.
        if target in s or any(s.get(k) is None for k in operands):
            return
        n = fn(*(s[k] for k in operands))
        _, low, high = FIELDS[target]
        s[target] = n if math.isfinite(n) and low <= n <= high else None

    frames = []
    for _, s in sorted(snapshots.items()):
        derive(s, "boost", ("map_abs", "barometer"), lambda a, b: (a-b)/100)
        derive(s, "torque", ("torque_actual_pct", "torque_ref"), lambda a, b: a*b/100)
        derive(s, "horsepower", ("torque", "rpm"), lambda a, b: a*b/7121)
        if s.get("speed") is not None and s["speed"] > 5:
            derive(s, "fuel_consumption", ("fuel_rate", "speed"), lambda a, b: 100*a/b)
        frames.append(tuple(s.get(k) for k in DISPLAY))
    if not frames:
        raise ValueError("No recognized telemetry frames")
    return frames

def demo_rows():
    for second, coolant, oil, pressure, rpm, pct, speed, rate in (
        (0, 62, 54, 105, 1500, 25, 30, 2),
        (1, 74, 66, 165, 1900, 40, 50, 3.9),
        (2, 86, 76, 222, 2200, 70, 70, 5.2),
        (3, 92, None, 130, 1800, 30, 70, 3.6),
    ):
        for key, value in {
            "coolant": coolant, "oil_temp": oil, "map_abs": pressure,
            "barometer": 100, "rpm": rpm, "torque_actual_pct": pct,
            "torque_ref": 420, "speed": speed, "fuel_rate": rate,
        }.items():
            if value is not None:
                yield dict(zip(COLUMNS, (f"2000-01-01T00:00:{second:02d}Z",
                                         key, str(value), FIELDS[key][0], "valid")))

def rust_source(frames, synthetic):
    label = "TEST RECORDING" if synthetic else "RECORDED DATA"
    lines = ["// Offline replay: no live data, raw timestamps or personal identifiers.",
             f'pub const LABEL: &str = "{label}";',
             "pub const FRAMES: &[[Option<f32>; 11]] = &["]
    for frame in frames:
        values = ["None" if n is None else f"Some({n:.6f})" for n in frame]
        lines.append("    [" + ", ".join(values) + "],")
    return "\n".join(lines + ["];",""])

class Tests(unittest.TestCase):
    def test_demo(self):
        frames = normalized_frames(demo_rows())
        self.assertEqual(len(frames), 4)
        self.assertAlmostEqual(frames[2][0], 1.22)
        self.assertAlmostEqual(frames[2][2], 294)
        self.assertAlmostEqual(frames[2][1], 294*2200/7121)
        self.assertAlmostEqual(frames[2][7], 100*5.2/70)
        self.assertIsNone(frames[-1][4])
        self.assertIsNone(frames[2][10])

    def test_no_stale(self):
        rows = list(demo_rows())
        rows = [r for r in rows if not (r["signal"] == "barometer" and
                                       r["time_utc"].endswith("02Z"))]
        self.assertIsNone(normalized_frames(rows)[2][0])

    def test_invalid_and_duplicate(self):
        rows = list(demo_rows())
        first = rows[0]
        self.assertIsNone(normalized_frames(rows + [first])[0][3])
        first["unit"] = "degF"
        self.assertIsNone(normalized_frames(rows)[0][3])
        first["unit"] = "degC"
        first["value"] = "NaN"
        self.assertIsNone(normalized_frames(rows)[0][3])

    def test_voltage_not_battery(self):
        rows = list(demo_rows())
        rows.append(dict(zip(COLUMNS, ("2000-01-01T00:00:00Z",
                                       "module_voltage", "14.4", "V", "valid"))))
        self.assertIsNone(normalized_frames(rows)[0][10])

    def test_low_speed(self):
        rows = list(demo_rows())
        for r in rows:
            if r["signal"] == "speed":
                r["value"] = "0"
        self.assertTrue(all(f[7] is None for f in normalized_frames(rows)))

    def test_label_and_privacy(self):
        data = normalized_frames(demo_rows())
        s = rust_source(data, True)
        self.assertIn("TEST RECORDING", s)
        self.assertNotIn("2000-01-01", s)
        self.assertIn("RECORDED DATA", rust_source(data, False))
        self.assertNotIn("TEST RECORDING", rust_source(data, False))

    def test_quality(self):
        rows = list(demo_rows())
        rows[0]["quality"] = "stale"
        self.assertIsNone(normalized_frames(rows)[0][3])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true")
    source.add_argument("--csv", type=Path)
    source.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.self_test:
        return 0 if unittest.TextTestRunner(verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(Tests)).wasSuccessful() else 1
    if not args.output:
        parser.error("--output is required")
    if args.demo:
        frames = normalized_frames(demo_rows())
    else:
        with args.csv.open(newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != COLUMNS:
                parser.error("Expected CSV header: " + ",".join(COLUMNS))
            frames = normalized_frames(reader)
    # Never overwrite existing source or recordings.
    with args.output.open("x", encoding="utf-8") as file:
        file.write(rust_source(frames, args.demo))
    print(f"{len(frames)} offline frames written to {args.output}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
