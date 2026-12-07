#!/usr/bin/env bash
set -euo pipefail
result=instrumented-evidence
mkdir -p "$result"
trap 'adb logcat -d -v threadtime > "$result/logcat.txt" 2>&1 || true' EXIT
adb shell getprop ro.build.version.sdk | tr -d '\r' | tee "$result/api.txt"
grep -Fxq "$LOGANOS_CI_API" "$result/api.txt"
# Match the previously accepted display envelopes without altering the app or tests.
case "$LOGANOS_CI_API" in
  26) viewport=1080x1920; density=420 ;;
  35) viewport=1280x720; density=160 ;;
  *) exit 2 ;;
esac
adb shell wm size "$viewport"
adb shell wm density "$density"
adb shell settings put system accelerometer_rotation 0
adb shell settings put system user_rotation 0
adb shell settings put secure show_ime_with_hard_keyboard 1
{
  adb shell wm size
  adb shell wm density
  adb shell settings get secure show_ime_with_hard_keyboard
} | tee "$result/display-profile.txt"
grep -Fq "$viewport" "$result/display-profile.txt"
grep -Fq "$density" "$result/display-profile.txt"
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
