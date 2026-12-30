#!/bin/bash
set -eu
sdk=${ANDROID_HOME:?}
export PATH="$sdk/build-tools/34.0.0:$sdk/android-14:$PATH"
jar="$sdk/android-34/android.jar"
java com.sun.tools.javac.Main -parameters -source 8 -target 8 -cp "$jar" -d classes src/*.java
mkdir -p out
d8 --min-api 31 --lib "$jar" --output out classes/lv/engine/monitor/bridge/b5/*.class
aapt package -f -M AndroidManifest.xml -I "$jar" -F out/raw.apk
cd out
aapt add raw.apk classes.dex
zipalign -f 4 raw.apk aligned.apk
apksigner sign --ks "$KEYSTORE" --ks-pass env:STOREPASS --out EngineMonitor-B5.apk aligned.apk
apksigner verify --verbose EngineMonitor-B5.apk
