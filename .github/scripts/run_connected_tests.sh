#!/usr/bin/env bash
# LoganOS A2 - connected instrumentation runner. Invoked as one Bash process:
# bash "$GITHUB_WORKSPACE/.github/scripts/run_connected_tests.sh"
# Required env: GRADLE_ROOT (absolute), API_LEVEL, GITHUB_WORKSPACE.
# Exit code: Gradle's non-zero code if Gradle failed; otherwise validator's code.
set -u -o pipefail

: "${GRADLE_ROOT:?GRADLE_ROOT not set}"
: "${API_LEVEL:?API_LEVEL not set}"
: "${GITHUB_WORKSPACE:?GITHUB_WORKSPACE not set}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EV="$GITHUB_WORKSPACE/ci-evidence/api-$API_LEVEL"
GRADLEW="$GRADLE_ROOT/gradlew"
RESULTS="$GRADLE_ROOT/app/build/outputs/androidTest-results/connected"
LOGCAT_PID=""
mkdir -p "$EV" || exit 20

log() { echo "[run_connected_tests] $*" | tee -a "$EV/runner-steps.txt"; }

stop_logcat() {
  if [ -n "$LOGCAT_PID" ]; then
    kill "$LOGCAT_PID" 2>/dev/null || true
    wait "$LOGCAT_PID" 2>/dev/null || true
    LOGCAT_PID=""
  fi
}
trap stop_logcat EXIT

collect_diagnostics() {
  stop_logcat
  {
    echo "== host =="; uname -a; nproc; free -m; df -h "$GITHUB_WORKSPACE" /tmp 2>&1
    echo "== adb devices =="; adb devices -l 2>&1
  } > "$EV/host-info.txt" 2>&1 || true
  adb shell getprop > "$EV/device-getprop.txt" 2>&1 || true
  adb shell getprop ro.build.version.sdk > "$EV/device-api.txt" 2>&1 || true
  adb shell df /data > "$EV/device-df.txt" 2>&1 || true
  adb shell dumpsys dropbox --print > "$EV/dropbox.txt" 2>&1 || true
  adb shell dumpsys meminfo > "$EV/meminfo.txt" 2>&1 || true
  adb shell pm list instrumentation > "$EV/instrumentation-packages.txt" 2>&1 || true
  adb shell pm list packages > "$EV/packages.txt" 2>&1 || true
  if [ -d "$RESULTS" ]; then
    mkdir -p "$EV/androidTest-results"
    cp -r "$RESULTS/." "$EV/androidTest-results/" 2>/dev/null || true
  fi
  if [ -d "$GRADLE_ROOT/app/build/reports/androidTests" ]; then
    mkdir -p "$EV/androidTests-reports"
    cp -r "$GRADLE_ROOT/app/build/reports/androidTests/." "$EV/androidTests-reports/" 2>/dev/null || true
  fi
  if [ -f "$EV/logcat.txt" ]; then
    grep -E "FATAL EXCEPTION|AndroidRuntime|Process crashed|lowmemorykiller|am_kill|dex2oat|ShellCommandUnresponsive|INSTRUMENTATION_" \
      "$EV/logcat.txt" | tail -n 200 > "$EV/logcat-key-lines.txt" || true
  fi
}

finish() {
  local rc="$1"
  collect_diagnostics
  log "exit code = $rc"
  exit "$rc"
}

log "bash=$BASH_VERSION pwd=$(pwd) API_LEVEL=$API_LEVEL"
log "GRADLE_ROOT=$GRADLE_ROOT"
case "$GRADLE_ROOT" in /*) ;; *) log "FAIL: GRADLE_ROOT must be absolute"; finish 10 ;; esac
[ -d "$GRADLE_ROOT" ] || { log "FAIL: GRADLE_ROOT is not a directory"; finish 10; }
[ -f "$GRADLEW" ] || { log "FAIL: gradlew not found at $GRADLEW"; ls -la "$GRADLE_ROOT" 2>&1 | tee -a "$EV/runner-steps.txt"; finish 11; }
[ -x "$GRADLEW" ] || { log "FAIL: gradlew is not executable: $GRADLEW"; ls -l "$GRADLEW" | tee -a "$EV/runner-steps.txt"; finish 12; }
ls -l "$GRADLEW" | tee -a "$EV/runner-steps.txt"
log "androidTest @Test annotations in source (informational only): $(grep -rho '@Test' "$GRADLE_ROOT/app/src/androidTest" 2>/dev/null | wc -l)"

ready=0
for _ in $(seq 1 90); do
  boot="$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')"
  if [ "$boot" = "1" ] && adb shell pm path android >/dev/null 2>&1; then ready=1; break; fi
  sleep 2
done
[ "$ready" -eq 1 ] || { log "FAIL: device not ready after 180 seconds"; finish 13; }
adb shell getprop ro.build.version.sdk | tr -d '\r' | tee "$EV/device-api-early.txt"

adb logcat -c || true
adb logcat -v threadtime > "$EV/logcat.txt" 2>&1 &
LOGCAT_PID=$!

cd "$GRADLE_ROOT" || finish 10
"$GRADLEW" --no-daemon --stacktrace --info :app:connectedDebugAndroidTest 2>&1 | tee "$EV/gradle-connected.log"
GRADLE_RC="${PIPESTATUS[0]}"
log "gradle exit code = $GRADLE_RC"

collect_diagnostics
python3 "$SCRIPT_DIR/validate_connected_reports.py" "$RESULTS" --label "API $API_LEVEL connected" 2>&1 | tee "$EV/validator.txt"
VAL_RC="${PIPESTATUS[0]}"
log "validator exit code = $VAL_RC"

if [ "$GRADLE_RC" -ne 0 ]; then
  log "FAIL: Gradle connected tests failed (rc=$GRADLE_RC)"
  exit "$GRADLE_RC"
fi
if [ "$VAL_RC" -ne 0 ]; then
  log "FAIL: Gradle returned 0 but reports are invalid (rc=$VAL_RC)"
  exit "$VAL_RC"
fi
log "Gradle and report validation passed"
exit 0
