#!/usr/bin/env python3
"""Read-only candidate, release history, checksum and approved-note checks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

OTA_REPOSITORY = "kuara17/LoganOS"
EXPECTED_PIN = "c70451189fbc2d9ca25e8663d1cefc5c876367593d3acac8593cede55ea62290"
MARKER = re.compile(r"<!--\s*LOGANOS_NOTES_(TR|EN)_(START|END)\s*-->", re.I)
HEX = re.compile(r"[0-9a-f]{64}")
CONFIRM = {"no-publish": "BUILD PRIVATE APK", "stage-draft": "STAGE VERIFIED DRAFT",
           "publish-draft": "PUBLISH VERIFIED DRAFT"}


def gh(*args, json_output=True):
    result = subprocess.run(["gh", *args], text=True, capture_output=True, check=True, encoding="utf-8")
    return json.loads(result.stdout) if json_output else result.stdout


def candidate_inputs(env):
    mode = env["RELEASE_MODE"]
    if env["GITHUB_REF"] != "refs/heads/main" or env.get("GITHUB_REF_PROTECTED") != "true":
        raise ValueError("Production mode requires the protected main branch")
    if CONFIRM.get(mode) != env["RELEASE_CONFIRM"]:
        raise ValueError("Release mode lacks its exact confirmation")
    if mode == "no-publish" and env.get("REPO_PRIVATE") != "true":
        raise ValueError("Signed APK artifacts require a private repository; refusing before signing")
    if mode != "no-publish" and env["GITHUB_REPOSITORY"].casefold() != OTA_REPOSITORY.casefold():
        raise ValueError("Draft and publish modes require the canonical OTA repository")
    if env["UPDATE_REPOSITORY"].casefold() != OTA_REPOSITORY.casefold():
        raise ValueError("Wrong OTA repository")
    pin = re.sub(r"[:\s]", "", env["SIGNER_PIN"]).lower()
    if pin != EXPECTED_PIN:
        raise ValueError("Configured production signer pin does not match the trusted pin")
    expected = env["EXPECTED_SHA"]
    if not HEX.fullmatch(expected):
        raise ValueError("Valid expected source SHA-256 required")
    return pin


def notes(text):
    markers = list(MARKER.finditer(text))
    order = [(m[1].upper(), m[2].upper()) for m in markers]
    if order != [("TR", "START"), ("TR", "END"), ("EN", "START"), ("EN", "END")]:
        raise ValueError("Release notes must contain one ordered TR/EN marker set")
    for start, end in ((0, 1), (2, 3)):
        if not text[markers[start].end():markers[end].start()].strip():
            raise ValueError("Localized release note section is empty")
    if len(text.encode("utf-8")) > 32768:
        raise ValueError("Release notes exceed the size limit")
    return text[markers[0].start():markers[-1].end()] + "\n"


def badging(text, version, code, package="com.dcui.loganos"):
    first = re.search(r"(?m)^package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'", text)
    if not first or first.groups() != (package, str(code), version):
        raise ValueError("APK package or version mismatch")
    for key, value in ((r"(?:minSdkVersion|sdkVersion)", 26), ("targetSdkVersion", 35)):
        if not re.search(rf"(?m)^{key}:'{value}'\s*$", text):
            raise ValueError("APK SDK mismatch")


def cert_pin(text, expected):
    certs = re.findall(r"(?m)^Signer #\d+ certificate SHA-256 digest:\s*([0-9a-fA-F:]+)\s*$", text)
    if [s.replace(":", "").lower() for s in certs] != [expected]:
        raise ValueError("APK signing certificate mismatch")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify_checksum(apk, checksum):
    fields = checksum.read_text(encoding="ascii").strip().split()
    if len(fields) != 2 or fields[1] != apk.name or not HEX.fullmatch(fields[0]) or digest(apk) != fields[0]:
        raise ValueError("APK SHA-256/checksum mismatch")


def public_badging(item):
    tag, asset = item
    url = asset["browser_download_url"]
    expected_url = f"https://github.com/{OTA_REPOSITORY}/releases/download/{quote(tag)}/{quote(asset['name'])}"
    if url.casefold() != expected_url.casefold() or not 0 < asset["size"] <= 65536:
        raise ValueError("Unexpected historical badging location or size")
    with urlopen(url, timeout=25) as response:
        actual = urlsplit(response.geturl())
        if actual.scheme != "https" or actual.hostname not in {
            "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"
        }:
            raise ValueError("Unexpected asset redirect")
        body = response.read(65537)
    if len(body) != asset["size"] or (asset.get("digest") and
            asset["digest"] != "sha256:" + hashlib.sha256(body).hexdigest()):
        raise ValueError(f"Historical badging digest or size mismatch: {tag}")
    text = body.decode("utf-8")
    result = re.search(r"(?m)^package: name='com\.dcui\.loganos' versionCode='(\d+)' versionName='([^']+)'", text)
    if not result or "v" + result[2] != tag:
        raise ValueError(f"Unverified historical APK identity: {tag}")
    return int(result[1])


def releases_to_check(releases, version):
    output = []
    for release in releases:
        if release["draft"]:
            continue
        tag = release["tag_name"]
        if tag == "v" + version:
            raise ValueError("Candidate tag is already published")
        assets = release["assets"]
        apks = [a for a in assets if a["name"].endswith(".apk")]
        if not apks:
            continue
        name = f"LoganOS-{tag}-release.badging.txt"
        matches = [a for a in assets if a["name"] == name]
        if (len(apks) != 1 or apks[0]["name"] != f"LoganOS-{tag}-release.apk"
                or len(matches) != 1 or matches[0].get("state") != "uploaded"):
            raise ValueError(f"Cannot establish unambiguous versionCode for {tag}")
        output.append((tag, matches[0]))
    return output


def check_codes(codes, candidate_code):
    if not codes or max(codes) >= candidate_code:
        raise ValueError("Published Android versionCode history is unavailable or conflicts with candidate")
    return max(codes)


def reject_existing_tag(refs, tag):
    if any(row["ref"] == f"refs/tags/{tag}" for row in refs):
        raise ValueError("Candidate Git tag already exists")


def remote_assets(release, directory, version):
    if release.get("draft") is not True:
        raise ValueError("Asset verification requires a draft")
    apk = f"LoganOS-v{version}-release.apk"
    expected = {apk, apk + ".sha256", apk.removesuffix(".apk") + ".badging.txt",
                apk.removesuffix(".apk") + ".certificate.txt"}
    assets = release["assets"]
    if len(assets) != len(expected) or {a["name"] for a in assets} != expected:
        raise ValueError("Draft asset set is incomplete or unexpected")
    for row in assets:
        local = directory / row["name"]
        if (row["state"] != "uploaded" or local.stat().st_size != row["size"]
                or row.get("digest") != "sha256:" + digest(local)):
            raise ValueError(f"Draft asset digest or size mismatch: {row['name']}")


def list_releases(repository):
    pages = gh("api", "--paginate", "--slurp", f"repos/{repository}/releases?per_page=100")
    return [item for page in pages for item in page]


def selected_draft(env, tag):
    rows = [r for r in list_releases(OTA_REPOSITORY) if r["tag_name"] == tag and r["draft"]]
    if len(rows) != 1:
        raise ValueError("Exactly one matching draft is required")
    release = gh("api", f"repos/{OTA_REPOSITORY}/releases/{int(rows[0]['id'])}")
    expected_marker = f"<!-- LOGANOS_BUILD {env['EXPECTED_SHA']} {env['GITHUB_SHA']} -->"
    if release["target_commitish"] != env["GITHUB_SHA"] or release["body"].splitlines().count(expected_marker) != 1:
        raise ValueError("Draft is not bound to the approved source SHA and commit")
    normalized = notes(release["body"])
    approved = Path("release-evidence/notes.md").read_text(encoding="utf-8")
    if normalized != notes(approved):
        raise ValueError("Staged release notes differ from the independently checked notes")
    return release


def verify_ci(env, version, code):
    run_id = env["CI_RUN_ID"]
    if not re.fullmatch(r"[1-9][0-9]{0,19}", run_id):
        raise ValueError("Invalid exact-ZIP CI run ID")
    repository = env["GITHUB_REPOSITORY"]
    run = gh("api", f"repos/{repository}/actions/runs/{run_id}")
    if (run["path"].split("@")[0] != ".github/workflows/build-from-zip.yml"
            or run["head_sha"] != env["GITHUB_SHA"] or run["head_branch"] != "main"
            or run["event"] != "workflow_dispatch" or run["conclusion"] != "success"):
        raise ValueError("No successful exact-ZIP CI run exists for this production commit")
    attempt = int(run["run_attempt"])
    with tempfile.TemporaryDirectory(dir=env["RUNNER_TEMP"]) as directory:
        gh("run", "download", run_id, "--repo", repository,
           "--name", f"loganos-zip-build-{run_id}-{attempt}", "--dir", directory, json_output=False)
        files = list(Path(directory).rglob("source-identity.json"))
        if len(files) != 1:
            raise ValueError("CI source identity artifact is missing or ambiguous")
        data = json.loads(files[0].read_text(encoding="utf-8"))
        expected = {"source_sha256": env["EXPECTED_SHA"], "version_name": version, "version_code": code,
                    "commit": env["GITHUB_SHA"], "run_id": run_id, "run_attempt": str(attempt)}
        if any(data.get(key) != value for key, value in expected.items()):
            raise ValueError("CI source identity does not match the production candidate")
    print(f"Exact-ZIP CI verified for run {run_id}, attempt {attempt}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("policy", "history", "notes", "apk", "draft", "download-draft", "ci"))
    parser.add_argument("path", type=Path, nargs="?")
    args = parser.parse_args()
    env = os.environ
    pin = candidate_inputs(env)
    version, code = env["VERSION_NAME"], int(env["VERSION_CODE"])
    tag = "v" + version
    stem = f"LoganOS-{tag}-release"
    if args.operation == "policy":
        print("Trusted ref, mode, OTA repository and signer configuration verified.")
    elif args.operation == "ci":
        verify_ci(env, version, code)
    elif args.operation == "history":
        refs = gh("api", f"repos/{OTA_REPOSITORY}/git/matching-refs/tags/{tag}")
        reject_existing_tag(refs, tag)
        releases = list_releases(OTA_REPOSITORY)
        drafts = [a for a in releases if a["tag_name"] == tag and a["draft"]]
        promoting = env["RELEASE_MODE"] == "publish-draft"
        if (promoting and len(drafts) != 1) or (not promoting and drafts):
            raise ValueError("Candidate draft state is incompatible with the selected mode")
        history = releases_to_check(releases, version)
        with ThreadPoolExecutor(max_workers=8) as pool:
            maximum = check_codes(list(pool.map(public_badging, history)), code)
        print(f"Verified {len(history)} published APK identity reports, maximum versionCode={maximum}.")
    elif args.operation == "notes":
        print(notes(args.path.read_text(encoding="utf-8")), end="")
    elif args.operation == "apk":
        badging((args.path / f"{stem}.badging.txt").read_text(encoding="utf-8"), version, code)
        cert_pin((args.path / f"{stem}.certificate.txt").read_text(encoding="utf-8"), pin)
        verify_checksum(args.path / f"{stem}.apk", args.path / f"{stem}.apk.sha256")
        apk = args.path / f"{stem}.apk"
        print(json.dumps({"apk": apk.name, "bytes": apk.stat().st_size, "apk_sha256": digest(apk),
                          "checksum_sha256": digest(apk.with_suffix(".apk.sha256")), "signer_sha256": pin,
                          "application_id": "com.dcui.loganos", "version_name": version, "version_code": code,
                          "min_sdk": 26, "target_sdk": 35, "source_sha256": env["EXPECTED_SHA"],
                          "commit": env["GITHUB_SHA"], "run_id": env["GITHUB_RUN_ID"]}, indent=2))
    elif args.operation in {"draft", "download-draft"}:
        release = selected_draft(env, tag)
        if args.operation == "download-draft":
            expected = {f"{stem}.apk", f"{stem}.apk.sha256", f"{stem}.badging.txt", f"{stem}.certificate.txt"}
            if {a["name"] for a in release["assets"]} != expected or len(release["assets"]) != len(expected):
                raise ValueError("Draft asset set is incomplete")
            args.path.mkdir(exist_ok=False)
            for row in release["assets"]:
                with (args.path / row["name"]).open("xb") as f:
                    subprocess.run(["gh", "api", f"repos/{OTA_REPOSITORY}/releases/assets/{int(row['id'])}",
                                    "-H", "Accept: application/octet-stream"], stdout=f,
                                   stderr=subprocess.PIPE, check=True)
        remote_assets(release, args.path, version)
        print(int(release["id"]))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        safe = "GitHub query failed; release state is unverified" if isinstance(error, subprocess.CalledProcessError) else str(error)
        print(f"Release gate failed: {safe}", file=sys.stderr)
        sys.exit(1)
