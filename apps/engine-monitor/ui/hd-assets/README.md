# Smooth reference artwork

Approved Engine Monitor concept: the neutral chrome bezel and six pictograms are extracted from the original three-theme render. Digits, ticks, and live glow are still drawn by Slint. Frames are antialiased at 2x; background textures are low-pass filtered. All PNGs are committed, so no additional dependency is required to build the app. Regeneration is optional: `python tools/smooth_assets.py reference.png ui/ref-assets ui/hd-assets` (Pillow + NumPy; run from the app directory).

The 0.2.3-beta UI candidate retains the existing IHU 3.2 screen geometry and experimental synthetic Wi-Fi link. Hardware and simulator validation are pending.
