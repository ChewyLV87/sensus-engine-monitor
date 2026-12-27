# iPhone → IHU local link test (development only)

The direct RFCOMM probe is not a connection. A rejected RFCOMM socket does not
establish that every Bluetooth interface on the head unit is unavailable.
The alternative architecture is the user's iPhone connected to their adapter,
with the IHU receiving read-only normalized measurements over the user's local
network. The current stage is deliberately limited to synthetic fixtures.

## What exists here

* `tools/engine_wifi_test.py`: one fixed synthetic HTTP endpoint, and a
  desktop test client. No adapter access, ECU requests, file serving, commands,
  automatic address discovery, forwarding, or external network destinations.
  The server binds to an explicitly selected private IPv4 address and exits
  after one successful request or 120 seconds. It never accepts real telemetry.
* `apps/engine-monitor/host/wifi_test_snapshot.{h,c}`: small portable C parser
  for the response body. It is not linked into the IHU executable yet.
* `tools/test_engine_wifi_test.py`: host tests of the C and Python parsers and
  loopback HTTP. They exercise invalid/missing values, address constraints,
  rejected paths, and no-client timeout.

HTTP GET on port 18765 at `/engine-monitor/test` returns `EMLINK/1 TEST` and five
fixed-order ASCII integer fields. `NA` indicates missing data. No arbitrary
requests or passthrough to vehicle equipment are allowed. The units are:

| Field | Unit | Meaning |
| --- | --- | --- |
| coolant_c10 | 0.1 °C | coolant temperature |
| oil_c10 | 0.1 °C | engine oil temperature |
| gearbox_c10 | 0.1 °C | gearbox oil temperature |
| battery_mv | mV | battery voltage |
| boost_abs_mbar | mbar | absolute manifold pressure (not gauge boost) |

A value of zero is not equivalent to unavailable. No conversion to relative
boost is implied without separately validated ambient pressure. DPF differential
pressure is not soot mass; oil level in millimeters is not percent; torque
adaptation is not actual engine torque. Keep separate definitions and do not
substitute these fields for missing measurements. Only documented, verified
read-only sources are suitable for later real-data work.

## Run the offline host tests

From the repository root in Ubuntu/WSL, with Python 3 and a C compiler:

```sh
python3 -m unittest discover -s tools -p 'test_engine_wifi_test.py' -v
```

Optional manual loopback test, in two terminals from the repo root:

```sh
python3 tools/engine_wifi_test.py serve 127.0.0.1
# in the other terminal, before 120 seconds have elapsed:
python3 tools/engine_wifi_test.py receive 127.0.0.1
```

The output must always be marked TEST DATA, never LIVE. No vehicle or phone is
required.

## Next validation gates

1. Integrate the parser and a user-triggered native IHU network test using only
   the device's ordinary documented network APIs. Bound timeouts and input size,
   keep the UI responsive, respect local network permissions, and stop if access
   is denied. No security setting or firewall changes. Compile and run the IHU
   simulator tests before packaging.
2. Test the iPhone local server and IHU connection while parked. The iPhone must
   expose the actual selected hotspot/private IPv4 address to reach it. A Python
   environment such as a-Shell may be useful for the synthetic-only server, but
   iOS/hotspot reachability and server operation are still unverified. If no
   approved local route works, do not bypass restrictions.
3. Connect the iPhone companion to the user's adapter with its supported API,
   keeping actual vehicle acquisition separate from the local network test. The
   existing iOS source is not a signed build or a confirmed BLE telemetry client.
4. Before real-data transport, require an authenticated local protocol,
   explicit user pairing, age/validity checks, and fail-closed handling of loss.
   Do not expose real vehicle data through the unauthenticated synthetic endpoint.
5. Keep CarPlay audio independent; validate coexistence with a parked audio test.

The current Homebrew release is unchanged. This source is not a new installable
IHU build and does not claim that iPhone-to-IHU hotspot networking is supported.
