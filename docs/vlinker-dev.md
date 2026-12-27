# vLinker connection development — source only

Target: Volvo XC90 2020 Sensus IHU 3.2 and vLinker FD+.
The tested Homebrew branch is intentionally unchanged. This branch is not
a hardware-validated release and contains no VBF or installable package.

## Direct IHU Bluetooth — first milestone

Volvo describes Sensus IHU 3.2 as Bluetooth 2.1+EDR with HFP, PBAP, AVRCP,
A2DP and OPP. Its published list does not include SPP. Windows CE itself
documents AF_BTH/RFCOMM sockets, but we have no evidence that the IHU's
implementation exposes that provider to apps. The new Data settings panel
offers an optional **Check Bluetooth support** action that opens and closes
an unconnected OS socket. It does not pair, scan for or connect to a device,
send commands, modify permissions, or change firmware.

- `RFCOMM socket available. Not connected.` means the provider accepted
  socket creation; it is not evidence that the vLinker can be connected.
- An unavailable library/API or rejected socket means this route has not
  been established. Do not circumvent a platform permission or security
  restriction to proceed.
- The mock test exercises success, missing library/API, startup, socket,
  and cleanup failures. It does not emulate IHU Bluetooth hardware.

From the repository root, run:
```sh
cc -std=c99 -Wall -Wextra -Werror -I tests/vlinker/mock \
  apps/engine-monitor/host/bt_probe.c tests/vlinker/test_bt_probe.c \
  -o /tmp/engine-bt-probe-test
/tmp/engine-bt-probe-test
```

For the cross-compiled Slint application, use a separate app directory
within a compatible local sensus-slint checkout. Run that app's simulator
tests and inspect the new panel before considering a hardware test.

## iPhone fallback (user preference)

`companion/ios` contains a small SwiftUI CoreBluetooth source prototype.
It scans only when the user asks, displays matching vLinker FD names,
connects only to the device the user selects, discovers GATT services,
and releases the link when the app goes to the background. It has a
15-second connection timeout. No GATT characteristic writes, ECU traffic,
diagnostic commands, live readings, local server or CarPlay UI.

Requires macOS with Xcode and XcodeGen, plus normal Apple development
signing for a physical phone. Generate the project with `xcodegen` in
`companion/ios`, choose your development team, and build in Xcode.
This source has not been compiled with Xcode or tested on a phone.
The project's Bluetooth privacy purpose string has been supplied.
Do not install an unsigned or unreviewed IPA.

For the initial iPhone hardware check without building the companion,
a normal BLE browser such as Nordic's nRF Connect can show whether your own
FD+ is discoverable and that a BLE link can be established. No characteristic
writes or firmware updates are needed. Do not share Bluetooth identifiers
or a screenshot containing other people's devices.

## Future milestone

If direct SPP is unsupported: phone reads documented read-only metrics
from its own adapter, then sends normalized values over a supported local
network path to the IHU app. Do not forward arbitrary commands and do not
assume IHU internet permission means local peer connectivity. There is no
verified iPhone-to-IHU local transport yet. The prior branch's telemetry
normalizer remains offline only.

Official references:
- [Volvo IHU 3.2 Bluetooth profiles](https://www.volvocars.com/uk/support/car/xc90/2020/article/e31dfd53c7f6879bc0a81f6f4c0e7fd1/289bd43cc7f7f415c0a81f6f4f8e11f0/b3ceb93c8c293732c0a8cc720426c2ad/fd8110cde8418d5bc0a8015117d81be7/)
- [Microsoft CE Bluetooth sockets](https://learn.microsoft.com/en-us/previous-versions/windows/embedded/aa450956(v=msdn.10))
- [Vgate FD+](https://www.vgatemall.com/products-detail/i-23/)
- [Apple CoreBluetooth central manager](https://developer.apple.com/documentation/corebluetooth/cbcentralmanager)
