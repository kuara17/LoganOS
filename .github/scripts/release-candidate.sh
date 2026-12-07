#!/usr/bin/env bash
set -euo pipefail
case "$1" in
  prepare)
    mkdir -p release-evidence
    python3 .github/scripts/release-gates.py policy
    python3 .github/scripts/validate-source-zip.py \
      --source-zip "$SOURCE_ZIP" --manifest-file "$MANIFEST_FILE" --expected-sha256 "$EXPECTED_SHA" \
      --version-name "$VERSION_NAME" --version-code "$VERSION_CODE" \
      --destination "$RUNNER_TEMP/loganos-release-source" --report release-evidence/source.json
    notes_dir="$RUNNER_TEMP/loganos-release-source/PROJECT/docs"
    mapfile -t files < <(find "$notes_dir" -maxdepth 1 -type f -name 'OTA_RELEASE_NOTES*.md')
    [[ "${#files[@]}" == 1 && "${files[0]}" == "$notes_dir/OTA_RELEASE_NOTES_${VERSION_NAME#1.0.0-beta.}.md" ]]
    if [[ -n "$RELEASE_NOTES_INPUT" ]]; then
      printf '%s\n' "$RELEASE_NOTES_INPUT" > "$RUNNER_TEMP/loganos-notes-input.txt"
      note="$RUNNER_TEMP/loganos-notes-input.txt"
    else
      note="${files[0]}"
    fi
    python3 .github/scripts/release-gates.py notes "$note" > release-evidence/notes.md
    printf '\n<!-- LOGANOS_BUILD %s %s -->\n' "$EXPECTED_SHA" "$GITHUB_SHA" >> release-evidence/notes.md
    ;;
  signed-build)
    python3 .github/scripts/release-gates.py policy
    test -s release-evidence/source.json
    for name in LOGANOS_KEYSTORE_BASE64 LOGANOS_KEY_ALIAS LOGANOS_STORE_PASSWORD LOGANOS_KEY_PASSWORD; do
      if [[ -z "${!name:-}" ]]; then
        echo "::error::Required signing input is absent: $name"
        exit 1
      fi
    done
    umask 077
    keys="$(mktemp -d "$RUNNER_TEMP/loganos-keys.XXXXXXXX")"
    cleanup() {
      rm -f -- "$keys/signing.jks" && rmdir -- "$keys"
    }
    trap cleanup EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    export LOGANOS_KEYSTORE_PATH="$keys/signing.jks" LOGANOS_UPDATE_REPOSITORY="$UPDATE_REPOSITORY"
    printf '%s' "$LOGANOS_KEYSTORE_BASE64" | base64 --decode > "$LOGANOS_KEYSTORE_PATH"
    test -s "$LOGANOS_KEYSTORE_PATH"
    project="$RUNNER_TEMP/loganos-release-source/PROJECT"
    if ! (cd "$project" && ./gradlew --no-daemon :app:assembleRelease) >/dev/null 2>&1; then
      echo '::error::Release build or signing failed; raw signing diagnostics were not retained.'
      exit 1
    fi
    cleanup
    trap - EXIT INT TERM
    unset LOGANOS_KEYSTORE_PATH LOGANOS_KEYSTORE_BASE64 LOGANOS_KEY_ALIAS LOGANOS_STORE_PASSWORD LOGANOS_KEY_PASSWORD
    mkdir -p dist
    mapfile -t apks < <(find "$project/app/build/outputs/apk/release" -maxdepth 1 -name '*.apk' -type f)
    [[ "${#apks[@]}" == 1 ]]
    name="LoganOS-v$VERSION_NAME-release.apk"
    cp "${apks[0]}" "dist/$name"
    (cd dist && sha256sum "$name" > "$name.sha256")
    bash .github/scripts/release-candidate.sh verify-apk
    ;;
  verify-apk)
    stem="LoganOS-v$VERSION_NAME-release"
    "$ANDROID_TOOLS/apksigner" verify --verbose --print-certs "dist/$stem.apk" > "dist/$stem.certificate.txt"
    "$ANDROID_TOOLS/aapt2" dump badging "dist/$stem.apk" > "dist/$stem.badging.txt"
    python3 .github/scripts/release-gates.py apk dist > release-evidence/apk.json
    cat release-evidence/apk.json >> "$GITHUB_STEP_SUMMARY"
    ;;
  *) exit 2 ;;
esac
