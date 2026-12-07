#!/usr/bin/env bash
set -euo pipefail
result=instrumented-evidence
mkdir -p "$result"
trap 'adb logcat -d -v threadtime > "$result/logcat.txt" 2>&1 || true' EXIT
adb shell getprop ro.build.version.sdk | tr -d '\r' | tee "$result/api.txt"
grep -Fxq "$LOGANOS_CI_API" "$result/api.txt"
adb shell svc power stayon true
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb shell mkdir -p /sdcard/Download
adb install -t apks/app-debug.apk | tee "$result/install-app.txt"
adb install -t apks/app-debug-androidTest.apk | tee "$result/install-test.txt"
if [[ "$LOGANOS_CI_API" == "26" ]]; then
  adb shell pm grant com.dcui.loganos.debug android.permission.ACCESS_FINE_LOCATION
fi
adb shell am instrument -w -r com.dcui.loganos.debug.test/androidx.test.runner.AndroidJUnitRunner \
  | tee "$result/instrumentation.txt"
python3 .github/scripts/instrumentation-evidence.py "$result"
