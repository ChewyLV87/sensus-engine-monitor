# Engine Monitor 0.2.4-beta — authenticated live phone link

Source candidate, version code 6, same IHU 3.2 app ID. No hardware evidence or
installable iPhone application yet. Keep the existing Homebrew build until the
WSL simulator regression passes. No changes to IHU permissions or audio focus.

## What this implements

- iPhone CoreBluetooth: manually select the user's FD+; use only known Vgate
  serial GATT service/characteristic pairs if actually exposed. No arbitrary
  GATT writes. Prepare standard ELM formatting and automatic OBD protocol.
- Read only supported SAE J1979 current-data parameters, one at a time,
  initially while parked. No direct CAN transmission, UDS, DTC clearing,
  custom identifiers, raw console, ECU write or programming. Disconnect VTools
  first. Stop on timeout, repeated invalid responses, or app background.
- Coolant and optional oil temperature, relative boost when unsaturated MAP
  and ambient pressure are both valid, actual torque estimate from reference
  and percentage, estimated mechanical horsepower excluding hybrid assist,
  fuel L/100 km with valid moving speed, ECU supply voltage (not battery
  terminal voltage). Standard MAP is limited to 255 kPa absolute: at that
  value boost is unavailable. Unsupported DPF soot mass, oil level, AdBlue
  and G-force stay N/A; no Volvo-specific PID guesses.
- Real data is sent only through a separate authenticated endpoint. It never
  uses the unauthenticated synthetic link test. IHU polls once per ~0.9s
  plus bounded transfer duration; no requests when hidden or disabled.
  Failure clears values and stops polling. Values older than 5 seconds on
  either device are discarded. No telemetry or pairing code persisted/logged.
- The phone generates a 24-digit random session pairing code. Enter it only
  locally on the IHU. The OS secure random source (CeGenRandom) generates a
  fresh 128-bit request nonce. If this API or ordinary TCP access is
  unavailable, the app stops, not circumvents permissions.
- HTTP port 18765: GET /engine-monitor/live?nonce=<32 lowercase hex>&mac=<64
  lowercase HMAC-SHA256 hex>. Request MAC covers ASCII "GET\n<nonce>\n".
  Response must be HTTP 200, exact Content-Length, no transfer encoding;
  body is EMLINK/2 LIVE followed by nonce=<nonce>, eleven fixed-order
  milli-unit fields (NA when unavailable), mac=<HMAC of all preceding body
  bytes>, each terminated by LF. HMAC key is the ASCII decimal session code.
  This authenticates data but does not encrypt it; use only the trusted
  personal hotspot. No internet forwarding, discovery or command endpoint.

## Tests without going to the car

From repository root:
```sh
sh apps/engine-monitor/tests/test_wifi_native.sh
python3 tools/test_live_protocol.py
```
The native mock tests cover request construction, successful authenticated
response, bad MAC, unavailable secure RNG, denied network and bad pairing
code. Python independently checks HMAC and frame validation. The Swift decoder
fixtures and unsigned iOS build are checked by the iOS CI workflow where
available. No simulator is claimed here; run the full suite in the real WSL
SDK with the existing simulator support fixes.

## Physical verification (one parked session when ready)

1. Build/sign the iPhone app from companion/ios with macOS Xcode (XcodeGen).
   An unsigned GitHub Actions build cannot be installed on an iPhone. a-Shell
   remains useful for the synthetic network test, not the BLE reader.
2. Connect Volvo to the iPhone personal hotspot; enable Bluetooth and local
   network permission normally. Disconnect VTools, select your vLinker FD-IOS
   in Engine Monitor Link, choose Start read-only data, then Start phone link.
   Keep the app in the foreground. Verify supported readings on the phone.
3. In Engine Monitor on IHU: Settings > Data > iPhone live link, enter verified
   phone IPv4 (the hotspot example is 172.20.10.1, not auto detection) and its
   current pairing code. Start live link. Press Live to return to dashboard.
4. Verify values against phone while parked, then disconnect and ensure N/A
   returns. Do not perform driving tests with the known suspected coolant
   problem. CarPlay audio remains a separate unresolved regression.
5. The hardware route is not guaranteed: GATT firmware layout, hotspot
   reachability, ordinary IHU socket permission, and CE random API need
   confirmation. If denied, stop and retain the working demo/recording mode.

References: [Vgate FD+ iOS connection](https://forum.vgatemall.com/printthread.php?tid=250),
[OBD-II standard signals](https://python-obd.readthedocs.io/en/latest/Command%20Tables/),
[public Vgate GATT layout references](https://github.com/AlveeeRahman/OpenCarMind/blob/main/docs/ADAPTERS.md).
