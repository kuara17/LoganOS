#!/usr/bin/env python3
"""Verify the externally approved archive before writing any of its entries."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
from zipfile import BadZipFile, ZipFile

ROW = re.compile(r"([0-9a-f]{64})  ([1-9][0-9]*|0)  (PROJECT/.+)")
VERSION = re.compile(r"1\.0\.0-beta\.[0-9]+\.[0-9]+\.[0-9]+")
MAX_BYTES = 512 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_manifest(path, archive, expected_sha):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    binding = f"Aday ZIP SHA-256  {expected_sha}  {archive.name}"
    if lines.count(binding) != 1:
        raise ValueError("External manifest is not bound to the approved archive")
    declared = [int(m[1]) for line in lines if (m := re.fullmatch(
        r"Kaynak kökü PROJECT/ - ([0-9]+) dosya, [0-9]+ Kotlin", line))]
    header = lines.index("SHA-256  BAYT  ZIP YOLU")
    entries = {}
    for row in lines[header + 1:]:
        m = ROW.fullmatch(row)
        if not m or m[3] in entries:
            raise ValueError("Invalid or duplicate manifest row")
        entries[m[3]] = (m[1], int(m[2]))
    if declared != [len(entries)] or not entries:
        raise ValueError("Manifest file count is inconsistent")
    return entries


def checked_repo_file(workspace, value):
    candidate = Path(value)
    resolved = (workspace / candidate).resolve(strict=True)
    if candidate.is_absolute() or not resolved.is_relative_to(workspace) or not resolved.is_file():
        raise ValueError("Input must be a file within the checked-out repository")
    return resolved


def validate(archive, manifest, expected_sha, version, code, destination):
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha) or not VERSION.fullmatch(version):
        raise ValueError("Expected SHA-256 and canonical LoganOS version are required")
    if not re.fullmatch(r"[1-9][0-9]{0,9}", code) or int(code) > 2_100_000_000:
        raise ValueError("Invalid expected Android versionCode")
    if archive.stat().st_size > MAX_BYTES:
        raise ValueError("Source archive exceeds the size limit")
    with archive.open("rb") as original:
        digest = hashlib.file_digest(original, "sha256").hexdigest()
        if digest != expected_sha:
            raise ValueError("Source ZIP SHA-256 mismatch")
        entries = read_manifest(manifest, archive, expected_sha)
        with ZipFile(original) as z:
            members = z.infolist()
            names = [m.filename for m in members]
            if len(names) != len(entries) or set(names) != entries.keys():
                raise ValueError("Archive entries do not match the manifest")
            if len({name.casefold() for name in names}) != len(names):
                raise ValueError("Duplicate or case-colliding archive names")
            if sum(m.file_size for m in members) > MAX_BYTES:
                raise ValueError("Uncompressed archive exceeds the size limit")
            for member in members:
                name = member.filename
                parts = PurePosixPath(name).parts
                mode = stat.S_IFMT(member.external_attr >> 16)
                if (not parts or parts[0] != "PROJECT" or len(parts) < 2
                        or name != "/".join(parts) or any(
                            p in {".", ".."} or p.endswith((".", " ")) for p in parts
                        ) or any(c in name for c in "\\:\x00\r\n")
                        or member.is_dir() or mode not in {0, stat.S_IFREG} or member.flag_bits & 1):
                    raise ValueError("Unsafe or unsupported archive entry")
                digest, size = entries[name]
                if member.file_size != size or sha(z.read(member)) != digest:
                    raise ValueError(f"Manifest size or SHA mismatch for {name}")
            # ZipFile.read above verifies CRC for every entry.
            settings = [n for n in names if PurePosixPath(n).name in {"settings.gradle", "settings.gradle.kts"}]
            if settings != ["PROJECT/settings.gradle.kts"]:
                raise ValueError("Exactly one PROJECT Gradle root is required")
            app = z.read("PROJECT/app/build.gradle.kts").decode("utf-8")
            expected = {
                "applicationId": '"com.dcui.loganos"', "versionName": f'"{version}"',
                "versionCode": code, "minSdk": "26", "targetSdk": "35", "compileSdk": "35",
            }
            for key, value in expected.items():
                matches = re.findall(rf"(?m)^\s*{key}\s*=\s*([^\r\n]+?)\s*$", app)
                if matches != [value]:
                    raise ValueError(f"Source identity mismatch: {key}")
            schema = z.read("PROJECT/app/src/main/java/com/dcui/loganos/data/MaintenanceSchema.kt").decode("utf-8")
            store = z.read("PROJECT/app/src/main/java/com/dcui/loganos/data/LoganSqlStore.kt").decode("utf-8")
            if (not re.search(r"\bCURRENT_VERSION\s*=\s*8\b", schema)
                    or not re.search(r"\bCURRENT_DB_VERSION\s*=\s*MaintenanceSchema\.CURRENT_VERSION\b", store)):
                raise ValueError("Expected LoganOS DB schema v8")
            wrapper = z.read("PROJECT/gradle/wrapper/gradle-wrapper.properties").decode("ascii")
            if "distributionSha256Sum=d725d707bfabd4dfdc958c624003b3c80accc03f7037b5122c4b1d0ef15cecab" not in wrapper:
                raise ValueError("Gradle wrapper SHA-256 is not pinned to Gradle 8.9")
            destination.mkdir(parents=True, exist_ok=False)
            for member in members:
                path = destination.joinpath(*PurePosixPath(member.filename).parts)
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as output:
                    output.write(z.read(member))
            (destination / "PROJECT/gradlew").chmod(0o755)
    return {"source_sha256": expected_sha, "source_zip": archive.name, "manifest_sha256": sha(manifest.read_bytes()),
            "files_verified": len(entries), "crc": "verified", "application_id": "com.dcui.loganos",
            "version_name": version, "version_code": int(code), "db": 8, "min_sdk": 26, "target_sdk": 35,
            "compile_sdk": 35, "commit": os.getenv("GITHUB_SHA"), "run_id": os.getenv("GITHUB_RUN_ID"),
            "run_attempt": os.getenv("GITHUB_RUN_ATTEMPT")}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("source-zip", "manifest-file", "expected-sha256", "version-name", "version-code", "destination", "report"):
        cli.add_argument("--" + key, required=True)
    args = cli.parse_args()
    try:
        workspace = Path.cwd().resolve()
        report = validate(checked_repo_file(workspace, args.source_zip), checked_repo_file(workspace, args.manifest_file),
                          args.expected_sha256, args.version_name, args.version_code, Path(args.destination))
        Path(args.report).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report))
    except (OSError, ValueError, KeyError, BadZipFile, UnicodeError) as error:
        print(f"Source gate failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
