# Volvo XC90 B5 (D420T2) — vLinker telemetry plan

Status: reference research only; neither IHU RFCOMM transport nor these
parameters have been validated on the owner's specific vehicle. The tested
Homebrew branch is not changed.

## Standards-based first milestone

Use the adapter's documented ELM-compatible read-only current-data interface
and a supported-parameter list, never an arbitrary diagnostic command console.
Select only reported supported signals. Missing or stale values remain N/A.

| Dashboard metric | Candidate standard OBD-II PID(s) | Interpretation |
|---|---|---|
| Coolant | 05 | degrees Celsius |
| Oil temperature | 5C | degrees Celsius, optional |
| Engine RPM | 0C | RPM |
| Road speed | 0D | km/h |
| Intake pressure and barometer | 0B, 33 | absolute kPa; subtract ambient, not a constant |
| Extended manifold pressure | 87 | optional, higher range than 0B; verify format and support |
| Torque | 62, 63 | actual percentage times reference torque in Nm |
| Engine power | RPM + torque | estimated mechanical engine hp = Nm × RPM / 7121; excludes electric assist and drivetrain losses |
| 12 V electrical reading | 42 or adapter supply measurement | distinguish control-module/OBD supply voltage from measured battery-terminal voltage |
| Fuel economy | 5E + road speed | optional L/h, derive L/100 km only with valid moving speed |
| Intake air | 0F | degrees Celsius |
| EGT | 78, 79 | optional banks/sensors; verify sensor location |
| DPF differential pressure and temperature | 7A, 7C | not soot mass |
| SCR / reagent | 85 | optional standardized reagent-system data, not a confirmed AdBlue level |
| Lambda | appropriate supported measured oxygen-sensor equivalence-ratio item | do not present commanded ratio as measured; verify sensor and meaning |

The legacy intake-pressure PID maxes out at 255 kPa absolute. On this B5 the
owner previously reported around 335–340 kPa absolute, so legacy MAP cannot
represent the entire operating range. Do not silently clamp or invent boost.

A Volvo-specific export is needed to validate gearbox temperature, oil pressure,
oil level, soot mass, AdBlue level, and the 48 V system. The OBDb XC90 catalog
lists candidate signals including engine oil temperature/pressure, turbo
pressure, transmission fluid temperature, torque and DPF soot; several are
flagged debug and the database spans different years and engines. No OEM
request IDs, addresses, payloads, or scaling definitions are imported here.
Do not infer DPF grams from percent or differential pressure, or 48 V
battery SoC from the generic hybrid battery lifetime parameter.

G-force would need a verified acceleration data source; engine RPM/torque
are not acceleration sensors.

## Validation with owner's iPhone and vLinker FD+

Car Scanner documents a Volvo SPA four-cylinder profile and recorded
live-data export. Select the suitable profile, choose the actual sensor
names available, capture a brief recording while safely parked, and export
only relevant measurements (no VIN, GPS, device identifiers, or raw diagnostic
traffic). Use the existing offline replay normalizer to compare displayed
values with an identified measurement source. No driving test is necessary
for the initial recording. Keep real recordings out of the public repository.

## References

- Standard data definitions: https://www.csselectronics.com/pages/obd2-pid-table-on-board-diagnostics-j1979
- Python-OBD command reference: https://python-obd.readthedocs.io/en/latest/Command%20Tables/
- Vgate FD+: https://vgatemall.com/products-detail/i-23
- OBDb XC90 (reference catalog only): https://github.com/OBDb/Volvo-XC90
- Car Scanner profile history: https://www.carscanner.info/profile-database-changelog/
- Car Scanner recordings: https://www.carscanner.info/records/

OBDb data is CC BY-SA 4.0; if dataset definitions are later incorporated,
provide appropriate credit, comply with the license, and contact the
maintainers per the project's stated request. This document maps public
standard OBD-II concept names independently; it does not redistribute the
OBDb signal definitions.
