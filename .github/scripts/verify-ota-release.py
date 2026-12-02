"""Verify that an APK is discoverable through the public API used by LoganOS."""

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MAX_RELEASE_JSON_BYTES = 2 * 1024 * 1024
MAX_CHECKSUM_BYTES = 4096
MAX_APK_BYTES = 250 * 1024 * 1024


class OtaListingPending(ValueError):
    pass


def read_public(url, limit, user_agent):
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": user_agent,
    })
    with urlopen(request, timeout=12) as response:
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError(f"Public response exceeds {limit} bytes")
    return content


def ota_assets(releases, repository, tag):
    apk_name = f"LoganOS-{tag}-release.apk"
    checksum_name = f"{apk_name}.sha256"
    prefix = f"https://github.com/{repository}/releases/download/{tag}/"
    release = next((item for item in releases if item.get("tag_name") == tag), None)
    if release is None:
        raise OtaListingPending(f"{tag} is absent from the public OTA release list")
    if release.get("draft", True):
        raise ValueError(f"{tag} is still a draft")
    assets = {asset["name"]: asset for asset in release.get("assets", [])}
    for name in (apk_name, checksum_name):
        asset = assets.get(name, {})
        if (
            asset.get("state") != "uploaded"
            or not asset.get("size", 0)
            or asset.get("browser_download_url", "").casefold() != f"{prefix}{name}".casefold()
        ):
            raise ValueError(f"{tag} has no valid public asset {name}")
    return assets[apk_name], assets[checksum_name]


def verify_ota(repository, tag, expected_digest, user_agent):
    endpoint = f"https://api.github.com/repos/{repository}/releases?per_page=20"
    try:
        releases = json.loads(read_public(endpoint, MAX_RELEASE_JSON_BYTES, user_agent))
    except HTTPError as error:
        if error.code == 429 or (error.code == 403 and error.headers.get("X-RateLimit-Remaining") == "0"):
            raise OtaListingPending("GitHub rate-limited the anonymous OTA list") from error
        raise
    if not isinstance(releases, list):
        raise ValueError("The public OTA endpoint did not return a release array")
    apk, checksum = ota_assets(releases, repository, tag)
    if apk.get("digest") != f"sha256:{expected_digest}":
        raise ValueError(f"{tag} public APK digest does not match the verified build")
    verify_checksum(checksum["browser_download_url"], expected_digest, user_agent, tag)


def verify_checksum(url, expected_digest, user_agent, tag):
    published = read_public(url, MAX_CHECKSUM_BYTES, user_agent)
    if not re.match(rb"^[0-9A-Fa-f]{64}(?:\s|$)", published) or published[:64].decode().lower() != expected_digest:
        raise ValueError(f"{tag} public checksum does not match the verified build")


def verify_public_artifacts(repository, tag, expected_digest, user_agent):
    apk_url = f"https://github.com/{repository}/releases/download/{tag}/LoganOS-{tag}-release.apk"
    verify_checksum(f"{apk_url}.sha256", expected_digest, user_agent, tag)
    digest = hashlib.sha256()
    total = 0
    request = Request(apk_url, headers={"User-Agent": user_agent})
    with urlopen(request, timeout=12) as response:
        for chunk in iter(lambda: response.read(1024 * 1024), b""):
            total += len(chunk)
            if total > MAX_APK_BYTES:
                raise ValueError(f"{tag} public APK exceeds the client size limit")
            digest.update(chunk)
    if not total or digest.hexdigest() != expected_digest:
        raise ValueError(f"{tag} public APK digest does not match the verified build")


def report(message, *, warning=False):
    prefix = "::warning::" if warning else ""
    print(f"{prefix}{message}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as output:
            output.write(f"\n{message}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository")
    parser.add_argument("version")
    parser.add_argument("checksum_file", type=Path)
    parser.add_argument("--allow-index-delay", action="store_true",
                        help="Warn only if public files verify directly and the list is pending or rate-limited.")
    parser.add_argument("--attempts", type=int, choices=range(1, 11), default=6)
    parser.add_argument("--retry-delay", type=int, choices=range(0, 31), default=15)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repository):
        parser.error("repository must be owner/repo")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", args.version):
        parser.error("version contains unsupported characters")
    fields = args.checksum_file.read_text(encoding="ascii").split()
    if not fields or not re.fullmatch(r"[0-9a-fA-F]{64}", fields[0]):
        parser.error("checksum file does not start with a SHA-256 digest")
    tag = f"v{args.version}"
    user_agent = f"LoganOS/{args.version}"
    for attempt in range(1, args.attempts + 1):
        try:
            verify_ota(args.repository, tag, fields[0].lower(), user_agent)
        except (ValueError, URLError, OSError) as error:
            last_error = error
            print(f"OTA visibility attempt {attempt}/{args.attempts}: {error}", flush=True)
            if attempt < args.attempts:
                time.sleep(args.retry_delay)
        else:
            report(f"{tag}: public OTA list, APK digest and checksum verified.")
            return 0
    if args.allow_index_delay and isinstance(last_error, OtaListingPending):
        try:
            verify_public_artifacts(args.repository, tag, fields[0].lower(), user_agent)
        except (ValueError, URLError, OSError) as error:
            print(f"{tag}: public release downloads failed verification: {error}", file=sys.stderr)
        else:
            report(
                f"{tag}: public APK and checksum verified by direct download. "
                f"OTA discovery has not been confirmed: {last_error}.",
                warning=True,
            )
            return 0
    print(
        f"{tag}: OTA verification failed after publishing. "
        "Inspect public Releases visibility and assets before attempting any replacement.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
