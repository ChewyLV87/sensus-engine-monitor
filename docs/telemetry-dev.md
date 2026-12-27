# Engine Monitor — offline telemetry development

This branch is **source-only / desktop simulator development**. User reported that
the existing 0.2.0-beta Homebrew build opens and runs on a 2020 XC90 B5 with IHU
3.2. Opening it interrupts CarPlay audio; the cause is not yet confirmed.
No other IHU version has been validated by that report.

## Offline replay
Run from the root of this repository:

```sh
python3 tools/telemetry_replay.py --self-test
python3 tools/telemetry_replay.py --demo --output /tmp/engine-demo.rs
```

The generated Rust module has the same layout as
`apps/engine-monitor/src/diagnostics_recording.rs`. The branch also includes the
four synthetic frames as its default fixture. In the simulator select
**Settings → Recording replay** and step through the frames. Never regard the
fixture values as vehicle readings.

A locally retained, normalized offline CSV may be converted with:

```sh
python3 tools/telemetry_replay.py --csv /path/to/normalized.csv --output /tmp/engine-recorded.rs
```

The input header is exactly `time_utc,signal,value,unit,quality`.
Example (synthetic):

```csv
time_utc,signal,value,unit,quality
2000-01-01T00:00:00Z,coolant,92,degC,valid
2000-01-01T00:00:00Z,map_abs,222,kPa,valid
2000-01-01T00:00:00Z,barometer,100,kPa,valid
```

Use only values from an identified, documented read-only export. The normalizer
is not an adapter driver and does not discover ECU identifiers. Direct readings
can include oil temperature, DPF soot mass, oil level, AdBlue, and actual 12 V
battery voltage when the export explicitly identifies them and their units.
Do not translate module supply voltage into battery voltage. An absolute intake
pressure is not boost above ambient: calculate their difference, in bar, only
when both readings share a timestamp. Mechanical horsepower is estimated from
torque in Nm and engine RPM; fuel consumption is inferred from L/h and km/h
only above 5 km/h. A reference torque plus actual torque percentage may be used
only when the export confirms their semantics. All calculations are offline.
No stale carry-forward, and missing, invalid, conflicting or unknown values
are unavailable. Allowed signal names and units are specified by FIELDS.

Do not commit a real recording or export to the public repository. Generated
frames omit timestamps, VIN, GPS and other identification fields, but values
can still be private.

## CarPlay audio regression

App manifest uses Category = 3 and AudioPriority = 1 (INFOTAINMENT_OTHER in
the OpenIHU manifest generator). Value 0 denotes ENTERTAINMENT_MEDIA, not a
mute/no-focus setting. No manifest behavior has been changed in this branch.
While parked, compare CarPlay playback in Homebrew itself, a benign app such as
Stopwatch, and Engine Monitor. Record whether the timeline plays or pauses,
whether the selected source changes, and whether returning to CarPlay restores
sound. This distinguishes an app-specific lifecycle fault from host-level
foreground/audio focus behavior.

## Not implemented or validated

No connection to a vLinker FD+, direct IHU diagnostic transport, or live
vehicle telemetry has been implemented. Do not install this branch on a car.
Its Python tests run independently of the IHU toolchain; the Rust/Slint build
and simulator tests must be run separately.
