# Sensus Engine Monitor

Native Rust/Slint dashboard project for the Volvo Sensus application development environment.

**Status: 0.2.4-beta — source candidate, not an approved vehicle release.** Earlier builds were reported to open on IHU 3.2; this candidate adds an authenticated iPhone live-data path and retains the smooth reference graphics. The end-to-end live route (BLE, hotspot, IHU socket and secure random support) remains unverified. Read [live-link-024.md](docs/live-link-024.md) for the current plan and offline tests.

![Reference dashboard preview](docs/reference-preview.png)

## Features

- Turbo boost and torque gauges with value-dependent illumination
- Segmented power bar, six metric cards and a G-force panel
- Red, Gold, Silver and Blue themes, plus a manual fallback for Auto
- Configurable layout and Live, Trip and Settings pages
- Clearly marked synthetic demo data and offline recording example; unavailable readings are not fabricated

## Development

The application source is laid out under `apps/engine-monitor/` for the upstream [sensus-slint](https://github.com/AYastrebov/sensus-slint) SDK. It requires the SDK, its documented toolchain and dependencies. See `SDK_REVISION.txt` for the local upstream revision used when exporting this source. SDK components are not bundled here.

After backing up any existing engine-monitor development folder, overlay `apps/engine-monitor/` into a matching SDK checkout. Use the existing SDK's desktop simulator workflow:

```sh
make -C apps/engine-monitor run
```

Run the simulator regression checks with:

```sh
make -C apps/engine-monitor test
```

The companion source implements supported read-only standard OBD-II data over BLE and an authenticated private Wi-Fi endpoint. No ECU write, firmware, or installation package is provided in this source branch; the project must not be relied on for safety-critical vehicle monitoring. The reference image is an illustrative design preview, not a simulator capture.

## iPhone companion

The iOS companion source is in `companion/ios`. Build and sign it using Apple Xcode. The unsigned CI check is not an installable iPhone application. The Homebrew release branch is separate and remains unchanged until simulator validation.

## Data/privacy

The exported recording fixture is synthetic. Raw vehicle data, VIN, logs, personal configurations, build output and VBF files are intentionally excluded. DPF soot is currently displayed in grams; the demo readings are examples rather than real vehicle measurements.

## Licensing

The application retains the source checkout's LICENSE, SPDX identifiers and existing third-party notices. Review those notices and bundled font/icon licenses before any public release. The SDK remains subject to its own licensing.
