# Engine Monitor 0.2.2-beta — synthetic iPhone link check

Source candidate; not an approved vehicle release. Version code 4, same app ID
0x000000E7. Tested with host C mocks; the ARM/Rust/Slint build and full IHU
simulator regression are still required. No Homebrew ZIP is published here.

## What the UI does

Settings → Link: type the phone's verified private IPv4 address, then press
**Test Wi-Fi link**. **Hotspot example** only fills 172.20.10.1; this is an
example, not detection of the actual phone IP. The request starts only on
explicit button press. It checks TCP port 18765 and requests only the fixed
synthetic endpoint. The app marks the five readings as TEST DATA ONLY.
There is no polling, adapter access, ECU communication, scan or security-policy
change. Permission denial is a failed test, not a reason to bypass policy.

The native worker bounds network I/O to roughly four seconds using nonblocking
Winsock and elapsed time. It validates HTTP status, size, a single Content-Length,
no Transfer-Encoding, and the synthetic body. A new attempt or address edit
clears displayed samples; failures clear all values. Results aren't saved or
used in Live gauges. CarPlay audio behaviour is not changed by this patch.

## Host tests

From the source repository root:

```sh
sh apps/engine-monitor/tests/test_wifi_native.sh
python3 -m unittest discover -s tools -p 'test_engine_wifi_test.py' -v
```

The C mock exercises partial transfers, missing APIs, denied access, timeouts,
malformed/oversized responses, missing readings, cleanup and tick wraparound.
The Python test uses loopback only. These tests are not hardware evidence.
The simulator scene `wifi-ui` checks the UI and rejection of an empty address
without issuing network calls. The simulator's network policy is not changed.

## Build locally in the existing Ubuntu/WSL SDK

Assuming the user's original SDK and repository checkouts are still in their
usual locations, the following creates a separate app directory inside the SDK
and copies the source candidate from the repo. Existing builds are untouched.

```sh
cd ~/sensus-engine-monitor
git fetch origin vlinker-dev
stage=$(mktemp -d)
testdir=$(mktemp -d "$HOME/sensus-slint/apps/engine-monitor-wifi.XXXXXX")
git archive FETCH_HEAD apps/engine-monitor | tar -xf - -C "$stage"
cp -a "$stage/apps/engine-monitor/." "$testdir/"
sh "$testdir/tests/test_wifi_native.sh"
make -C "$testdir" test
```

Do not package or install if any test fails. Once the full simulator suite is
successful, inspect Settings → Link using `make -C "$testdir" run`.
The synthetic iPhone server and IHU connection must be validated while parked,
with the phone's normal network permissions, before describing the link as
working on the target. For the phone server see [iphone-ihu-link-test.md](iphone-ihu-link-test.md).
The iPhone server implementation is currently a Python test endpoint rather
than an installed iOS app; the BLE companion remains unbuilt and unsigned.

If a later candidate is published, retain the established Homebrew repository
and same package ID, increment the version code and run the repository integrity
check. Do not modify the current Homebrew catalog until the build is validated.
