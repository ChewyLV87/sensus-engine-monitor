# Sensus Engine Monitor

Native Rust/Slint dashboard project for the Volvo Sensus application development environment.

**Status: 0.2.0-beta — desktop simulator only.** This project is not a verified in-car release. The author reported a successful simulator launch. The reference layout is adapted to the 427 × 489 application area.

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

No vehicle communication, ECU firmware, or installation package is provided. Live-data support and hardware compatibility are not confirmed; the project must not be relied on for safety-critical vehicle monitoring. The reference image is an illustrative design preview, not a simulator capture.

## Data/privacy

The exported recording fixture is synthetic. Raw vehicle data, VIN, logs, personal configurations, build output and VBF files are intentionally excluded. DPF soot is currently displayed in grams; the demo readings are examples rather than real vehicle measurements.

## Licensing

The application retains the source checkout's LICENSE, SPDX identifiers and existing third-party notices. Review those notices and bundled font/icon licenses before any public release. The SDK remains subject to its own licensing.
