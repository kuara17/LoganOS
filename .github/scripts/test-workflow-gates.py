#!/usr/bin/env python3
"""Regression tests for the approved ZIP and production release gates."""
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from zipfile import ZipFile


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


source = load("validate-source-zip")
release = load("release-gates")
runner = load("instrumentation-evidence")
VERSION = "1.0.0-beta.4.22.20"
CODE = "100000870"
PIN = release.EXPECTED_PIN
TR_EN = """<!-- LOGANOS_NOTES_TR_START -->
Türkçe
<!-- LOGANOS_NOTES_TR_END -->
<!-- LOGANOS_NOTES_EN_START -->
English
<!-- LOGANOS_NOTES_EN_END -->
"""


class SourceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.archive = self.root / "source.zip"
        self.manifest = self.root / "source.txt"
        self.destination = self.root / "out"
        self.data = {
            "PROJECT/settings.gradle.kts": b"rootProject.name = \"test\"",
            "PROJECT/gradlew": b"#!/bin/bash\n",
            "PROJECT/app/build.gradle.kts": f"""applicationId = "com.dcui.loganos"
versionName = "{VERSION}"
versionCode = {CODE}
minSdk = 26
targetSdk = 35
compileSdk = 35
""".encode(),
            "PROJECT/app/src/main/java/com/dcui/loganos/data/MaintenanceSchema.kt": b"const val CURRENT_VERSION = 8",
            "PROJECT/app/src/main/java/com/dcui/loganos/data/LoganSqlStore.kt":
                b"const val CURRENT_DB_VERSION = MaintenanceSchema.CURRENT_VERSION",
            "PROJECT/gradle/wrapper/gradle-wrapper.properties":
                b"distributionSha256Sum=d725d707bfabd4dfdc958c624003b3c80accc03f7037b5122c4b1d0ef15cecab",
        }

    def pack(self, files=None, manifest_files=None):
        files = self.data if files is None else files
        manifest_files = files if manifest_files is None else manifest_files
        with ZipFile(self.archive, "w") as z:
            for name, content in files.items():
                z.writestr(name, content)
        digest = source.sha(self.archive.read_bytes())
        lines = [f"Aday ZIP SHA-256  {digest}  {self.archive.name}",
                 f"Kaynak kökü PROJECT/ - {len(manifest_files)} dosya, 2 Kotlin", "SHA-256  BAYT  ZIP YOLU"]
        lines += [f"{source.sha(data)}  {len(data)}  {name}" for name, data in manifest_files.items()]
        self.manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return digest

    def verify(self, digest, version=VERSION, code=CODE):
        return source.validate(self.archive, self.manifest, digest, version, code, self.destination)

    def test_correct_archive(self):
        self.assertEqual(self.verify(self.pack())["files_verified"], len(self.data))

    def test_wrong_source_sha(self):
        self.pack()
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            self.verify("0" * 64)
        self.assertFalse(self.destination.exists())

    def test_missing_manifest_and_zip(self):
        digest = self.pack()
        self.manifest.unlink()
        with self.assertRaises(FileNotFoundError):
            self.verify(digest)
        self.archive.unlink()
        with self.assertRaises(FileNotFoundError):
            self.verify(digest)

    def test_modified_file(self):
        wrong = {**self.data, "PROJECT/gradlew": b"#!/bin/sh\n"}
        with self.assertRaisesRegex(ValueError, "Manifest size or SHA mismatch"):
            self.verify(self.pack(wrong, self.data))

    def test_extra_and_missing_entry(self):
        extra = {**self.data, "PROJECT/extra": b"unexpected"}
        missing = dict(self.data)
        missing.pop("PROJECT/gradlew")
        for wrong in (extra, missing):
            with self.subTest(files=len(wrong)), self.assertRaisesRegex(ValueError, "do not match"):
                self.verify(self.pack(wrong, self.data))

    def test_wrong_root_and_traversal(self):
        for name in ("OTHER/file.txt", "PROJECT/../bad.txt", "PROJECT/sub\\bad.txt", "/PROJECT/file.txt"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.verify(self.pack({**self.data, name: b"unexpected"}))
        self.assertFalse(self.destination.exists())

    def test_duplicate_or_alternate_gradle_root(self):
        for name, expected in (("PROJECT/sub/settings.gradle", "Gradle root"),
                               ("PROJECT/SETTINGS.gradle.kts", "case-colliding")):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, expected):
                self.verify(self.pack({**self.data, name: b"nested"}))

    def test_wrong_identity(self):
        digest = self.pack()
        with self.assertRaisesRegex(ValueError, "versionName"):
            self.verify(digest, version="1.0.0-beta.4.22.21")
        with self.assertRaisesRegex(ValueError, "versionCode"):
            self.verify(digest, code="100000871")
        gradle = "PROJECT/app/build.gradle.kts"
        wrong = {**self.data, gradle: self.data[gradle].replace(b"com.dcui.loganos", b"com.sample")}
        with self.assertRaisesRegex(ValueError, "applicationId"):
            self.verify(self.pack(wrong))

    def test_outside_repository_is_rejected(self):
        within = self.root / "repo"
        within.mkdir()
        self.pack()
        with self.assertRaisesRegex(ValueError, "within the checked-out repository"):
            source.checked_repo_file(within.resolve(), "../source.zip")


class ProductionTests(unittest.TestCase):
    def values(self):
        return {"RELEASE_MODE": "no-publish", "RELEASE_CONFIRM": "BUILD PRIVATE APK",
                "GITHUB_REF": "refs/heads/main", "GITHUB_REF_PROTECTED": "true", "REPO_PRIVATE": "true",
                "GITHUB_REPOSITORY": "kuara17/private", "UPDATE_REPOSITORY": "kuara17/LoganOS",
                "SIGNER_PIN": PIN.upper(), "EXPECTED_SHA": "a" * 64}

    def test_trusted_private_signing_mode(self):
        self.assertEqual(release.candidate_inputs(self.values()), PIN)

    def test_public_artifact_is_rejected_before_signing(self):
        with self.assertRaisesRegex(ValueError, "private repository"):
            release.candidate_inputs({**self.values(), "REPO_PRIVATE": "false"})

    def test_unprotected_ref_wrong_pin_and_confirmation(self):
        for field, value in (("GITHUB_REF_PROTECTED", "false"), ("GITHUB_REF", "refs/heads/topic"),
                             ("SIGNER_PIN", "0" * 64), ("RELEASE_CONFIRM", "PUBLISH"),
                             ("UPDATE_REPOSITORY", "other/Repo"), ("EXPECTED_SHA", "")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                release.candidate_inputs({**self.values(), field: value})

    def test_notes_missing_or_out_of_order(self):
        self.assertEqual(release.notes(TR_EN), TR_EN)
        missing = TR_EN.replace("<!-- LOGANOS_NOTES_TR_END -->", "")
        out_of_order = TR_EN[TR_EN.index("<!-- LOGANOS_NOTES_EN_START -->"):] + TR_EN.split(
            "<!-- LOGANOS_NOTES_EN_START -->")[0]
        for broken in ("plain override", missing, out_of_order, TR_EN.replace("Türkçe", "")):
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                release.notes(broken)

    def test_old_equal_or_already_published_version(self):
        self.assertEqual(release.check_codes([846, 100000866], int(CODE)), 100000866)
        for codes in ([int(CODE)], [int(CODE) + 1], []):
            with self.subTest(codes=codes), self.assertRaises(ValueError):
                release.check_codes(codes, int(CODE))
        release.reject_existing_tag([{"ref": "refs/tags/v1.0.0-beta.4.22.19"}], "v" + VERSION)
        with self.assertRaisesRegex(ValueError, "already exists"):
            release.reject_existing_tag([{"ref": "refs/tags/v" + VERSION}], "v" + VERSION)
        with self.assertRaisesRegex(ValueError, "already published"):
            release.releases_to_check([{"draft": False, "tag_name": "v" + VERSION}], VERSION)

    def test_missing_published_apk_metadata(self):
        tag = "v1.0.0-beta.4.22.19"
        with self.assertRaisesRegex(ValueError, "unambiguous versionCode"):
            release.releases_to_check([{"draft": False, "tag_name": tag,
                                        "assets": [{"name": f"LoganOS-{tag}-release.apk"}]}], VERSION)

    def test_badging_and_signer(self):
        fixture = ("package: name='com.dcui.loganos' versionCode='100000870' versionName='1.0.0-beta.4.22.20'\n"
                   "minSdkVersion:'26'\ntargetSdkVersion:'35'\n")
        release.badging(fixture, VERSION, CODE)
        with self.assertRaisesRegex(ValueError, "package"):
            release.badging(fixture.replace("com.dcui.loganos", "com.dcui.loganos.debug"), VERSION, CODE)
        release.cert_pin(f"Signer #1 certificate SHA-256 digest: {PIN}", PIN)
        with self.assertRaisesRegex(ValueError, "certificate"):
            release.cert_pin(f"Signer #1 certificate SHA-256 digest: {'0' * 64}", PIN)
        with self.assertRaisesRegex(ValueError, "certificate"):
            release.cert_pin(f"Signer #1 certificate SHA-256 digest: {PIN}\nSigner #2 certificate SHA-256 digest: {PIN}\n", PIN)

    def test_mismatched_apk_hash_checksum_and_assets(self):
        with tempfile.TemporaryDirectory() as location:
            d = Path(location)
            stem = f"LoganOS-v{VERSION}-release"
            apk = d / (stem + ".apk")
            apk.write_bytes(b"dummy APK")
            checksum = d / (stem + ".apk.sha256")
            sha = hashlib.sha256(apk.read_bytes()).hexdigest()
            checksum.write_text(f"{sha}  {apk.name}\n", encoding="ascii")
            release.verify_checksum(apk, checksum)
            checksum.write_text(f"{sha}  unexpected.apk\n", encoding="ascii")
            with self.assertRaises(ValueError):
                release.verify_checksum(apk, checksum)
            checksum.write_text(f"{sha}  {apk.name}\n", encoding="ascii")
            for name in ("badging", "certificate"):
                (d / f"{stem}.{name}.txt").write_text("verified metadata", encoding="ascii")
            rows = [{"name": p.name, "state": "uploaded", "size": p.stat().st_size,
                     "digest": "sha256:" + release.digest(p)} for p in sorted(d.iterdir())]
            release.remote_assets({"draft": True, "assets": rows}, d, VERSION)
            for omitted in (apk.name, checksum.name):
                with self.subTest(omitted=omitted), self.assertRaisesRegex(ValueError, "incomplete"):
                    release.remote_assets({"draft": True, "assets": [a for a in rows if a["name"] != omitted]},
                                          d, VERSION)
            apk.write_bytes(b"other APK")
            with self.assertRaises(ValueError):
                release.verify_checksum(apk, checksum)
            with self.assertRaisesRegex(ValueError, "digest or size mismatch"):
                release.remote_assets({"draft": True, "assets": rows}, d, VERSION)

    def test_release_workflow_is_separated(self):
        yaml = Path(__file__).parents[1].joinpath("workflows/publish-secure-release.yml").read_text(encoding="utf-8")
        preflight, modes = yaml.split("  no-publish:\n")
        no_publish, modes = modes.split("  stage-draft:\n")
        stage, publish = modes.split("  publish-draft:\n")
        assert "secrets.LOGANOS_" not in preflight + publish
        assert "repository.private" in no_publish and "contents: write" not in no_publish
        assert "gh release create" in stage and "--draft" in stage
        assert "gh release create" not in no_publish + publish
        assert "--clobber" not in yaml and "if: always()" not in yaml
        assert publish.index("release-gates.py draft") < publish.index("-F draft=false")


class DummySigningTests(unittest.TestCase):
    def test_missing_secret_and_build_failure_stop_without_artifact(self):
        bash = os.environ.get("LOGANOS_TEST_BASH") or (shutil.which("bash") if os.name != "nt" else None)
        if not bash or not Path(bash).is_file():
            self.skipTest("Bash unavailable for dummy signing harness")
        with tempfile.TemporaryDirectory(prefix="loganos-test-") as location:
            root = Path(location)
            script = root / ".github/scripts"
            script.mkdir(parents=True)
            here = Path(__file__).parent
            for name in ("release-candidate.sh", "release-gates.py"):
                shutil.copyfile(here / name, script / name)
            evidence = root / "release-evidence"
            evidence.mkdir()
            (evidence / "source.json").write_text("{}", encoding="ascii")
            project = root / "loganos-release-source/PROJECT"
            project.mkdir(parents=True)
            stub = project / "gradlew"
            stub.write_text("#!/usr/bin/env bash\nprintf '%s\\n' dummy-password\nexit 17\n", encoding="ascii", newline="\n")
            stub.chmod(0o755)
            env = {**os.environ, **ProductionTests().values(), "VERSION_NAME": VERSION, "VERSION_CODE": CODE,
                   "RUNNER_TEMP": root.as_posix(), "LOGANOS_KEYSTORE_BASE64": "ZHVtbXk=",
                   "LOGANOS_KEY_ALIAS": "dummy-alias", "LOGANOS_STORE_PASSWORD": "dummy-password"}
            env.pop("LOGANOS_KEY_PASSWORD", None)

            def run(variables):
                return subprocess.run([bash, ".github/scripts/release-candidate.sh", "signed-build"],
                                      cwd=root, env=variables, capture_output=True, text=True, timeout=25)

            result = run(env)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("LOGANOS_KEY_PASSWORD", result.stdout)
            result = run({**env, "LOGANOS_KEY_PASSWORD": "dummy-key-password"})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Release build or signing failed", result.stdout)
            self.assertNotIn("dummy-password", result.stdout + result.stderr)
            self.assertFalse(list(root.glob("loganos-keys.*")))
            self.assertFalse((root / "dist").exists())


class InstrumentationTests(unittest.TestCase):
    def test_explicit_skip_is_never_a_pass(self):
        raw = ("INSTRUMENTATION_STATUS: class=Example\nINSTRUMENTATION_STATUS: test=pass\n"
               "INSTRUMENTATION_STATUS_CODE: 0\nINSTRUMENTATION_STATUS: class=Example\n"
               "INSTRUMENTATION_STATUS: test=skip\nINSTRUMENTATION_STATUS_CODE: -4\n"
               "OK (2 tests)\nINSTRUMENTATION_CODE: -1\n")
        self.assertEqual(list(value[0] for value in runner.records(raw).values()), ["pass", "skipped"])
        with self.assertRaisesRegex(ValueError, "did not complete"):
            runner.records(raw.split("OK")[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
