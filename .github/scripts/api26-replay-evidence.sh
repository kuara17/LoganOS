#!/usr/bin/env bash
set -euo pipefail
result=instrumented-evidence
mkdir -p "$result"
trap 'status=$?; printf "Setup or validation failed at line %s (exit %s): %s\n" "$LINENO" "$status" "$BASH_COMMAND" | tee -a "$result/setup-errors.txt" >&2' ERR
trap 'adb logcat -d -v threadtime > "$result/logcat.txt" 2>&1 || true' EXIT

adb shell getprop > "$result/device-getprop.txt"
adb shell getprop ro.build.version.sdk | tr -d '\r' | tee "$result/api.txt"
grep -Fxq "$LOGANOS_CI_API" "$result/api.txt"
# The boot log records the executable version and build ID. The QEMU version command
# can need audio libraries even when the running emulator was launched with no audio.
if ! "${ANDROID_HOME}/emulator/emulator" -version -no-audio > "$result/emulator-version.txt" 2>&1; then
  printf '%s\n' 'See the emulator launch log for the version and build ID.' >> "$result/emulator-version.txt"
fi
cp "${ANDROID_HOME}/emulator/source.properties" "$result/emulator-package-source.properties"
cp "${ANDROID_AVD_HOME:-$HOME/.android/avd}/loganos-ci.avd/config.ini" "$result/avd-config.ini"
cp "$ANDROID_HOME/system-images/android-$LOGANOS_CI_API/default/x86_64/source.properties" "$result/system-image-source.properties"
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
case "$LOGANOS_CI_API" in
  26) viewport=1080x1920; density=420 ;;
  35) viewport=1280x720; density=160 ;;
  *) exit 2 ;;
esac
grep -Fq "$viewport" "$result/display-profile.txt"
grep -Fq "$density" "$result/display-profile.txt"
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
grep -Fxq 'cd647c6a87ba0c66077f0ee87dfb1826beaad0abffbb813896c77a5cb0d09786  com.dcui.loganos.debug' "$result/installed-sha256.txt"
grep -Fxq '99ed4463a8af67d9b838d0c7b4a1aa221dd044a72b3298e3e67a8db62963edbd  com.dcui.loganos.debug.test' "$result/installed-sha256.txt"
if [[ "$LOGANOS_CI_API" == 26 ]]; then
  adb shell pm grant com.dcui.loganos.debug android.permission.ACCESS_FINE_LOCATION
fi

runner=com.dcui.loganos.debug.test/androidx.test.runner.AndroidJUnitRunner
test='com.dcui.loganos.ui.screens.MaintenanceServiceScreenTest#pastVisitKeepsDraftAndRequiresFreshManualDeclarationsAfterRecreation'
if [[ "$RETEST_SCOPE" == target ]]; then
  command="am instrument -w -r -e class '$test' $runner"
else
  [[ "$RETEST_SCOPE" == full ]]
  command="am instrument -w -r $runner"
fi
printf 'timeout 540s adb shell %s\n' "$command" | tee "$result/adb-command.txt"
set +e
timeout 540s adb shell "$command" > "$result/instrumentation.txt" 2> "$result/adb-stderr.txt"
adb_status=$?
python3 .github/scripts/instrumentation-evidence.py "$result"
parser_status=$?
set -e
{
  printf 'ADB_EXIT_CODE=%s\nXML_PARSER_EXIT_CODE=%s\n' "$adb_status" "$parser_status"
  grep '^INSTRUMENTATION_CODE:' "$result/instrumentation.txt" || true
} | tee "$result/exit-codes.txt"
[[ "$adb_status" == 0 && "$parser_status" == 0 ]]
