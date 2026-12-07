#!/usr/bin/env bash
set -euo pipefail
result=instrumented-evidence
mkdir -p "$result"
trap 'status=$?; printf "Setup or validation failed at line %s (exit %s): %s\n" "$LINENO" "$status" "$BASH_COMMAND" | tee -a "$result/setup-errors.txt" >&2' ERR
trap 'adb logcat -d -v threadtime > "$result/logcat.txt" 2>&1 || true' EXIT

adb shell getprop > "$result/device-getprop.txt"
adb shell getprop ro.build.version.sdk | tr -d '\r' | tee "$result/api.txt"
grep -Fxq 26 "$result/api.txt"
# The boot log records the executable version and build ID. The QEMU version command
# can need audio libraries even when the running emulator was launched with no audio.
if ! "${ANDROID_HOME}/emulator/emulator" -version -no-audio > "$result/emulator-version.txt" 2>&1; then
  printf '%s\n' 'See the emulator launch log for the version and build ID.' >> "$result/emulator-version.txt"
fi
cp "${ANDROID_HOME}/emulator/source.properties" "$result/emulator-package-source.properties"
cp "${ANDROID_AVD_HOME:-$HOME/.android/avd}/loganos-ci.avd/config.ini" "$result/avd-config.ini"
cp "$ANDROID_HOME/system-images/android-26/default/x86_64/source.properties" "$result/system-image-source.properties"
adb shell cat /proc/meminfo > "$result/meminfo.txt"
adb shell cat /proc/cpuinfo > "$result/cpuinfo.txt"
adb shell ime list -s > "$result/ime.txt"
adb shell settings put system accelerometer_rotation 0
adb shell settings put system user_rotation 0
adb shell settings put secure show_ime_with_hard_keyboard 1
{
  adb shell wm size
  adb shell wm density
  adb shell settings get secure show_ime_with_hard_keyboard
} | tee "$result/display-profile.txt"
grep -Fq '1080x1920' "$result/display-profile.txt"
grep -Fq '420' "$result/display-profile.txt"
adb shell svc power stayon true
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb shell mkdir -p /sdcard/Download
adb install -t apks/app-debug.apk | tee "$result/install-app.txt"
adb install -t apks/app-debug-androidTest.apk | tee "$result/install-test.txt"
for package in com.dcui.loganos.debug com.dcui.loganos.debug.test; do
  path="$(adb shell pm path "$package" | tr -d '\r')"
  [[ "$path" == package:*/base.apk ]]
  value="$(adb shell sha256sum "${path#package:}" | cut -d ' ' -f 1)"
  printf '%s  %s\n' "$value" "$package" >> "$result/installed-sha256.txt"
done
grep -Fxq 'e4b6eeb3baad76ccb7eaf428d3ec6cf7062a24338d2c230c58f1601746b4d2f6  com.dcui.loganos.debug' "$result/installed-sha256.txt"
grep -Fxq '180f5a2971cd343b08226afb2fbd43309578ed25a321ea56567d43e4768764eb  com.dcui.loganos.debug.test' "$result/installed-sha256.txt"
adb shell pm grant com.dcui.loganos.debug android.permission.ACCESS_FINE_LOCATION

runner=com.dcui.loganos.debug.test/androidx.test.runner.AndroidJUnitRunner
test='com.dcui.loganos.ui.screens.MaintenanceServiceScreenTest#pastVisitKeepsDraftAndRequiresFreshManualDeclarationsAfterRecreation'
if [[ "$RETEST_SCOPE" == target ]]; then
  command="am instrument -w -r -e class '$test' $runner"
else
  [[ "$RETEST_SCOPE" == full ]]
  command="am instrument -w -r $runner"
fi
printf 'adb shell %s\n' "$command" | tee "$result/adb-command.txt"
set +e
if [[ "${RETEST_CAPTURE:-0}" == 1 ]]; then
  mkdir -p "$result/screenshot"
  (
    for i in $(seq -w 1 24); do
      date -u +%Y-%m-%dT%H:%M:%S.%NZ > "$result/screenshot/$i.utc"
      adb exec-out screencap -p > "$result/screenshot/$i.png"
      sleep 0.6
    done
  ) &
  screenshot_pid=$!
fi
if [[ "${RETEST_VIEWPORT_PROBE:-0}" == 1 ]]; then
  (
    for _ in $(seq 1 40); do
      if grep -q 'test=pastVisitKeepsDraftAndRequiresFreshManualDeclarationsAfterRecreation' "$result/instrumentation.txt" 2>/dev/null; then
        sleep 6
        if grep -q 'INSTRUMENTATION_CODE:' "$result/instrumentation.txt"; then
          echo 'Target had already ended before the probe.'
        else
          echo "$(date -u +%Y-%m-%dT%H:%M:%S.%NZ) -- Capture viewport before scrolling"
          adb exec-out screencap -p > "$result/before-viewport-scroll.png"
          echo "$(date -u +%Y-%m-%dT%H:%M:%S.%NZ) -- adb shell input swipe 530 920 530 345 350"
          adb shell input swipe 530 920 530 345 350
          echo "$(date -u +%Y-%m-%dT%H:%M:%S.%NZ) -- Capture viewport after scrolling"
          adb exec-out screencap -p > "$result/after-viewport-scroll.png"
        fi
        break
      fi
      sleep 0.25
    done
  ) > "$result/viewport-gesture.txt" 2>&1 &
  viewport_pid=$!
fi
adb shell "$command" > "$result/instrumentation.txt" 2> "$result/adb-stderr.txt"
adb_status=$?
if [[ -n "${viewport_pid:-}" ]]; then
  wait "$viewport_pid" || true
fi
if [[ -n "${screenshot_pid:-}" ]]; then
  wait "$screenshot_pid" || true
fi
python3 .github/scripts/instrumentation-evidence.py "$result"
parser_status=$?
set -e
{
  printf 'ADB_EXIT_CODE=%s\nXML_PARSER_EXIT_CODE=%s\n' "$adb_status" "$parser_status"
  grep '^INSTRUMENTATION_CODE:' "$result/instrumentation.txt" || true
} | tee "$result/exit-codes.txt"
[[ "$adb_status" == 0 && "$parser_status" == 0 ]]
