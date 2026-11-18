from __future__ import annotations

import importlib.util
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


SOURCE_ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "lua_runtime_verify_repository",
    SOURCE_ROOT / "tools/verify_repository.py",
)
assert SPEC is not None and SPEC.loader is not None
verifier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verifier)


def write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


def write_json(path: Path, value: object) -> None:
    write_text(path, json.dumps(value, indent=2) + "\n")


def protocol_lock(status: str = "not-staged", revision: object = None) -> dict[str, object]:
    return {
        "schemaVersion": 1,
        "status": status,
        "sourceRepository": "AutoJs6",
        "sourceRevision": revision,
        "artifacts": [
            {
                "file": file_name,
                "sourceModule": source_module,
                "sha256": None,
            }
            for file_name, source_module in verifier.PROTOCOL_MODULES.items()
        ],
    }


def stage_protocol(root: Path, lock: dict[str, object]) -> None:
    protocol_root = root / "protocol"
    for index, entry in enumerate(lock["artifacts"]):
        artifact = protocol_root / entry["file"]
        artifact.parent.mkdir(parents=True, exist_ok=True)
        artifact.write_bytes(f"artifact-{index}".encode("ascii"))
        entry["sha256"] = verifier.sha256(artifact)
    write_json(protocol_root / "protocol-artifacts.lock.json", lock)


def vendor_lock(status: str = "not-vendored") -> dict[str, object]:
    return {
        "schemaVersion": 1,
        "status": status,
        "runtimeSlot": "lua54",
        "name": "PUC Lua",
        "version": "5.4.8",
        "archive": "lua-5.4.8.tar.gz",
        "sourceUrl": "https://www.lua.org/ftp/lua-5.4.8.tar.gz",
        "sha256": verifier.LUA_SHA256,
        "sourceDirectory": "lua-5.4.8",
        "sourceTreeRoot": "lua-5.4.8/src",
        "sourceFileCount": None,
        "sourceTreeSha256": None,
        "vendoredAt": None,
    }


def stage_vendor(root: Path, lock: dict[str, object], files: dict[str, bytes]) -> None:
    source_root = root / "app/src/main/cpp/vendor/lua-5.4.8/src"
    for relative, content in files.items():
        path = source_root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    count, digest = verifier.source_tree_fingerprint(source_root)
    lock["status"] = "vendored"
    lock["sourceFileCount"] = count
    lock["sourceTreeSha256"] = digest
    lock["vendoredAt"] = "2026-08-10T00:00:00+00:00"
    write_json(root / "app/src/main/cpp/vendor/vendor-lock.json", lock)


BUILD_MODE_FIXTURE_FILES = (
    "verification.properties",
    "gradle.properties",
    "app/build.gradle.kts",
    ".github/workflows/ci.yml",
    "tools/verify_local.ps1",
    "tools/build_runnable_provider.ps1",
    "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/LuaRuntimeService.kt",
)


def write_build_modes_fixture(root: Path) -> None:
    for relative in BUILD_MODE_FIXTURE_FILES:
        source = SOURCE_ROOT / relative
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


class VerificationPropertiesTest(unittest.TestCase):
    def test_jvm_count_is_positive_unique_and_the_only_verification_property(self) -> None:
        invalid = (
            "JVM_TEST_COUNT=0\n",
            "JVM_TEST_COUNT=2\nJVM_TEST_COUNT=3\n",
            "JVM_TEST_COUNT=2\nUNREVIEWED_GATE=true\n",
            "JVM_TEST_COUNT=two\n",
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copy2(SOURCE_ROOT / "verification.properties", root / "verification.properties")
            with mock.patch.object(verifier, "ROOT", root):
                self.assertGreater(verifier.expected_jvm_test_count(), 0)
        for value in invalid:
            with self.subTest(value=value), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_text(root / "verification.properties", value)
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.expected_jvm_test_count()


class LocalizationWorkflowTest(unittest.TestCase):
    LANGUAGE_CODES = (
        "zh-Hans",
        "zh-Hant-HK",
        "zh-Hant-TW",
        "en",
        "fr",
        "es",
        "ja",
        "ko",
        "ru",
        "ar",
    )
    FILES = (
        "version.properties",
        "README.md",
        "ROADMAP.md",
        "ROADMAP-R4.md",
        "ROADMAP-R5.md",
        "app/src/main/res/values/strings.xml",
        "app/src/main/res/values/strings_donottranslate.xml",
        "app/src/main/res/values-zh/strings.xml",
        "app/src/main/res/values-zh-rHK/strings.xml",
        "app/src/main/res/values-zh-rTW/strings.xml",
        "app/src/main/res/values-en/strings.xml",
        "app/src/main/res/values-fr/strings.xml",
        "app/src/main/res/values-es/strings.xml",
        "app/src/main/res/values-ja/strings.xml",
        "app/src/main/res/values-ko/strings.xml",
        "app/src/main/res/values-ru/strings.xml",
        "app/src/main/res/values-ar/strings.xml",
        "app/src/main/res/raw/plugin_instruction.md",
    )
    DIRECTORIES = (
        ".python",
        ".readme",
        ".changelog",
        "app/src/main/assets/doc",
        # Plugin Center instruction outputs; the res/raw directory also holds unrelated keep rules.
        *(
            f"app/src/main/res/raw-{qualifier}"
            for qualifier in ("zh", "zh-rHK", "zh-rTW", "en", "fr", "es", "ja", "ko", "ru", "ar")
        ),
    )

    def copy_workflow(self, root: Path) -> None:
        for relative in self.FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)
        for relative in self.DIRECTORIES:
            shutil.copytree(SOURCE_ROOT / relative, root / relative)

    def test_current_family_outputs_are_exactly_generated_in_ten_languages(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_workflow(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_localization_workflow()

    def test_generator_recreates_missing_and_drifted_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_workflow(root)
            write_text(root / "README.md", "drift\n")
            (root / "app/src/main/assets/doc/CHANGELOG-ar.md").unlink()
            completed = subprocess.run(
                [
                    sys.executable,
                    str(root / ".python/generate_markdown.py"),
                    "--root",
                    str(root),
                ],
                cwd=root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
                check=False,
            )
            self.assertEqual(0, completed.returncode, completed.stderr)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_localization_workflow()

    def test_output_source_shape_resource_and_legacy_drift_fail_closed(self) -> None:
        mutations = (
            (
                "generated README drift",
                lambda root: write_text(
                    root / "README.md",
                    (root / "README.md").read_text("utf-8") + "unreviewed drift\n",
                ),
            ),
            (
                "missing language source",
                lambda root: (root / ".readme/lang_ar.json").unlink(),
            ),
            (
                "unexpected localized output",
                lambda root: write_text(root / ".readme/README-de.md", "# Placeholder\n"),
            ),
            (
                "translation marker",
                lambda root: write_text(
                    root / ".readme/lang_ja.json",
                    (root / ".readme/lang_ja.json").read_text("utf-8").replace(
                        '"日本語"',
                        '"日本語 TODO_TRANSLATION"',
                        1,
                    ),
                ),
            ),
            (
                "fullwidth punctuation",
                lambda root: write_text(
                    root / ".readme/lang_zh-Hans.json",
                    (root / ".readme/lang_zh-Hans.json").read_text("utf-8").replace(
                        '"当前"',
                        '"当前。"',
                        1,
                    ),
                ),
            ),
            (
                "README key mismatch",
                lambda root: write_text(
                    root / ".readme/lang_fr.json",
                    (root / ".readme/lang_fr.json").read_text("utf-8").replace(
                        '"h3_links":',
                        '"h3_unreviewed_links":',
                        1,
                    ),
                ),
            ),
            (
                "changelog shape mismatch",
                lambda root: write_text(
                    root / ".changelog/lang_es.json",
                    (root / ".changelog/lang_es.json").read_text("utf-8").replace(
                        '"dependency": [',
                        '"unreviewed_dependency": [',
                        1,
                    ),
                ),
            ),
            (
                "duplicate common key",
                lambda root: write_text(
                    root / ".readme/common.json",
                    (root / ".readme/common.json").read_text("utf-8").replace(
                        '"repo_url":',
                        '"repo_url": "duplicate",\n  "repo_url":',
                        1,
                    ),
                ),
            ),
            (
                "Android string inventory drift",
                lambda root: write_text(
                    root / "app/src/main/res/values-ko/strings.xml",
                    (root / "app/src/main/res/values-ko/strings.xml").read_text("utf-8").replace(
                        'name="plugin_instruction"',
                        'name="unreviewed_instruction"',
                        1,
                    ),
                ),
            ),
            (
                "legacy localization path",
                lambda root: write_text(root / "localization/locales.json", "{}\n"),
            ),
            (
                "R5 mixed back into R4",
                lambda root: write_text(
                    root / "ROADMAP-R4.md",
                    (root / "ROADMAP-R4.md").read_text("utf-8")
                    + "\n## R5-A - mixed content\n",
                ),
            ),
            (
                "obsolete Traditional Chinese slot task",
                lambda root: write_text(
                    root / "ROADMAP-R5.md",
                    (root / "ROADMAP-R5.md").read_text("utf-8")
                    + "\n- [ ] **繁体中文槽位真实翻译扩展**\n",
                ),
            ),
        )
        for label, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_workflow(root)
                mutate(root)
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_localization_workflow()


class R4DesignRecordTest(unittest.TestCase):
    FILES = (
        "docs/pcall-boundary-decision.md",
        "docs/result-model-v2.md",
        "docs/safe-standard-library-subset.md",
        "docs/module-snapshot-v2.md",
        "docs/console-levels-decision.md",
        "docs/storage-kv-v1.md",
        "protocol/protocol-artifacts.lock.json",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/LuaProviderMetadata.kt",
        "docs/ui-toast-v1.md",
        "docs/execution-statistics-v1.md",
        "app/src/test/java/io/github/supermonster003/autojs6/plugin/lua/runtime/"
        "LuaExecutionStatisticsProtocolBoundaryTest.kt",
    )

    def copy_records(self, root: Path) -> None:
        for relative in self.FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)

    def test_current_r4_decisions_and_v2_designs_are_complete(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_records(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_r4_design_records()

    def test_decision_or_compatibility_evidence_removal_is_rejected(self) -> None:
        mutations = (
            (
                "pcall status",
                self.FILES[0],
                lambda text: text.replace("R5 RE-EVALUATED — REJECTED AGAIN", "UNDECIDED", 1),
            ),
            (
                "pcall nested catch gate",
                self.FILES[0],
                lambda text: text.replace(
                    "repeated catches cannot defer termination",
                    "termination remains untested",
                    1,
                ),
            ),
            (
                "pcall device receipt",
                self.FILES[0],
                lambda text: text.replace(
                    "nestedCatchDispatches=0 xpcallHandlerDispatches=0",
                    "protectedCallDispatches=unknown",
                    1,
                ),
            ),
            (
                "result capability negotiation",
                self.FILES[1],
                lambda text: text.replace("result.model.v2", "unreviewed.result"),
            ),
            (
                "host coordination",
                self.FILES[1],
                lambda text: text.replace("## Host-side changes required", "## Deferred host work", 1),
            ),
            (
                "frozen protocol identity",
                self.FILES[6],
                lambda text: text.replace(
                    "3b7378758c5a4f68e8680a78cf2c541c23628489",
                    "1111111111111111111111111111111111111111",
                    1,
                ),
            ),
            (
                "safe random seed boundary",
                self.FILES[2],
                lambda text: text.replace(
                    "rejection of zero-argument `math.randomseed()`",
                    "zero-argument seeding remains exposed",
                    1,
                ),
            ),
            (
                "module V2 fallback boundary",
                self.FILES[3],
                lambda text: text.replace(
                    "must never retry a denied, missing, malformed, or failed V2 lookup",
                    "may retry a V2 lookup as V1",
                    1,
                ),
            ),
            (
                "module V2 aggregate quota",
                self.FILES[3],
                lambda text: text.replace("at most 512 KiB of verified source bytes", "unbounded source bytes", 1),
            ),
            (
                "console stream inventory",
                self.FILES[4],
                lambda text: text.replace("exactly `STDOUT` and `STDERR`", "additional local streams", 1),
            ),
            (
                "storage principal isolation",
                self.FILES[5],
                lambda text: text.replace(
                    "raw path, URI, and digest never cross Binder",
                    "raw path and selectable namespace cross Binder",
                    1,
                ),
            ),
            (
                "storage mutation retry",
                self.FILES[5],
                lambda text: text.replace(
                    "Each explicit Lua call produces at most one JNI call",
                    "A failed mutation may produce another JNI call",
                    1,
                ),
            ),
            (
                "storage transport feasibility",
                self.FILES[5],
                lambda text: text.replace(
                    "`252 * 1024 + 730 = 258,778` bytes",
                    "an unproved maximum request size",
                    1,
                ),
            ),
            (
                "toast dispatch retry",
                self.FILES[8],
                lambda text: text.replace(
                    "Neither layer contains a retry loop",
                    "Both layers may retry",
                    1,
                ),
            ),
            (
                "toast Host boundary",
                self.FILES[8],
                lambda text: text.replace(
                    "Host-owned `AndroidLuaToastSink`",
                    "Provider-owned unreviewed UI fallback",
                    1,
                ),
            ),
            (
                "execution statistics protocol status",
                self.FILES[9],
                lambda text: text.replace("需宿主协议演进", "PROVIDER-LOCAL EXTENSION", 1),
            ),
            (
                "execution statistics field inventory",
                self.FILES[9],
                lambda text: text.replace("instructionHookInvocations", "unboundedHookEvents"),
            ),
            (
                "execution statistics JVM boundary",
                self.FILES[10],
                lambda text: text.replace(
                    "frozenProtocolRequiresHostEvolutionForExecutionStatistics",
                    "statisticsCarrierAssumedWithoutEvidence",
                    1,
                ),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_records(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_r4_design_records()


class StrictJsonParsingTest(unittest.TestCase):
    def test_duplicate_keys_are_rejected_at_every_lock_depth(self) -> None:
        cases = (
            (
                "protocol top-level",
                "protocol/protocol-artifacts.lock.json",
                json.dumps(protocol_lock(), indent=2).replace(
                    '"schemaVersion": 1,',
                    '"schemaVersion": 1,\n  "schemaVersion": 1,',
                    1,
                ),
                verifier.verify_protocol,
            ),
            (
                "protocol artifact entry",
                "protocol/protocol-artifacts.lock.json",
                json.dumps(protocol_lock(), indent=2).replace(
                    '"file": "common-plugin-api.aar",',
                    '"file": "common-plugin-api.aar",\n      "file": "common-plugin-api.aar",',
                    1,
                ),
                verifier.verify_protocol,
            ),
            (
                "vendor top-level",
                "app/src/main/cpp/vendor/vendor-lock.json",
                json.dumps(vendor_lock(), indent=2).replace(
                    '"schemaVersion": 1,',
                    '"schemaVersion": 1,\n  "schemaVersion": 1,',
                    1,
                ),
                verifier.verify_vendor,
            ),
        )
        for label, relative, payload, verify in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_text(root / relative, payload + "\n")
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaisesRegex(RuntimeError, "Duplicate JSON key"):
                        verify()


class ProtocolLockTest(unittest.TestCase):
    def test_unstaged_lock_is_valid_but_not_ready(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_json(root / "protocol/protocol-artifacts.lock.json", protocol_lock())
            with mock.patch.object(verifier, "ROOT", root):
                self.assertFalse(verifier.verify_protocol())

    def test_staged_lock_binds_exact_revision_inventory_and_digests(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock = protocol_lock("staged", "a" * 40)
            stage_protocol(root, lock)
            with mock.patch.object(verifier, "ROOT", root):
                self.assertTrue(verifier.verify_protocol())

    def test_schema_repository_and_revision_drift_fail_closed(self) -> None:
        mutations = {
            "boolean schema": lambda lock: lock.__setitem__("schemaVersion", True),
            "repository case": lambda lock: lock.__setitem__("sourceRepository", "autojs6"),
            "short revision": lambda lock: lock.__setitem__("sourceRevision", "a" * 39),
            "uppercase revision": lambda lock: lock.__setitem__("sourceRevision", "A" * 40),
            "null object revision": lambda lock: lock.__setitem__("sourceRevision", "0" * 40),
            "unversioned extra field": lambda lock: lock.__setitem__("unexpected", True),
        }
        for label, mutate in mutations.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                lock = protocol_lock("staged", "a" * 40)
                mutate(lock)
                stage_protocol(root, lock)
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_protocol()

    def test_unlisted_aar_is_rejected_in_both_states(self) -> None:
        for status in ("not-staged", "staged"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                lock = protocol_lock(status, "a" * 40 if status == "staged" else None)
                if status == "staged":
                    stage_protocol(root, lock)
                else:
                    write_json(root / "protocol/protocol-artifacts.lock.json", lock)
                (root / "protocol/rogue.aar").write_bytes(b"rogue")
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_protocol()


class VendorProvenanceTest(unittest.TestCase):
    def test_unvendored_lock_is_valid_but_not_ready(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_json(root / "app/src/main/cpp/vendor/vendor-lock.json", vendor_lock())
            with mock.patch.object(verifier, "ROOT", root):
                self.assertFalse(verifier.verify_vendor())

    def test_archive_to_tree_identity_drift_fails_closed(self) -> None:
        mutations = {
            "boolean schema": lambda lock: lock.__setitem__("schemaVersion", True),
            "archive": lambda lock: lock.__setitem__("archive", "lua.tar.gz"),
            "source URL": lambda lock: lock.__setitem__("sourceUrl", "http://example.invalid/lua.tar.gz"),
            "archive digest": lambda lock: lock.__setitem__("sha256", "0" * 64),
            "source directory": lambda lock: lock.__setitem__("sourceDirectory", "lua-current"),
            "tree root": lambda lock: lock.__setitem__("sourceTreeRoot", "../outside"),
            "unversioned extra field": lambda lock: lock.__setitem__("unexpected", True),
            "premature timestamp": lambda lock: lock.__setitem__("vendoredAt", "2026-08-10T00:00:00Z"),
        }
        for label, mutate in mutations.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                lock = vendor_lock()
                mutate(lock)
                write_json(root / "app/src/main/cpp/vendor/vendor-lock.json", lock)
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_vendor()

    def test_source_tree_fingerprint_uses_the_same_order_on_every_platform(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            files = [("lapi.c", b"api"), ("lua.h", b"header"), ("Makefile", b"build")]
            for name, content in reversed(files):
                (root / name).write_bytes(content)
            expected = hashlib.sha256()
            for name, content in files:
                expected.update(name.encode("utf-8") + b"\0")
                expected.update(hashlib.sha256(content).hexdigest().encode("ascii") + b"\n")
            self.assertEqual((3, expected.hexdigest()), verifier.source_tree_fingerprint(root))

    def test_vendored_tree_count_digest_and_timestamp_are_bound(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock = vendor_lock()
            stage_vendor(root, lock, {"lapi.c": b"api", "lua.h": b"header"})
            with mock.patch.object(verifier, "ROOT", root):
                self.assertTrue(verifier.verify_vendor())
                (root / "app/src/main/cpp/vendor/lua-5.4.8/src/lapi.c").write_bytes(b"changed")
                with self.assertRaises(RuntimeError):
                    verifier.verify_vendor()

    def test_boolean_file_count_is_not_a_json_integer(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock = vendor_lock()
            stage_vendor(root, lock, {"lapi.c": b"api"})
            lock["sourceFileCount"] = True
            write_json(root / "app/src/main/cpp/vendor/vendor-lock.json", lock)
            with mock.patch.object(verifier, "ROOT", root):
                with self.assertRaises(RuntimeError):
                    verifier.verify_vendor()


class BuildModesTest(unittest.TestCase):
    def test_explicit_runtime_variants_are_admitted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_build_modes_fixture(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_build_modes()

    def test_legacy_build_switch_is_rejected_from_every_active_surface(self) -> None:
        for relative in BUILD_MODE_FIXTURE_FILES[1:]:
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_build_modes_fixture(root)
                path = root / relative
                write_text(path, path.read_text("utf-8") + "\nautojs.lua.native.enabled=true\n")
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaisesRegex(RuntimeError, "Legacy Lua build switch"):
                        verifier.verify_build_modes()

    def test_variant_topology_or_ci_task_drift_is_rejected(self) -> None:
        mutations = (
            ("app/build.gradle.kts", 'create("nativeTest")', 'create("nativeProbe")'),
            ("app/build.gradle.kts", 'applicationIdSuffix = ".fault_test"', ""),
            (
                "app/build.gradle.kts",
                'beforeVariants(selector().withBuildType("release"))',
                'beforeVariants(selector().withBuildType("debug"))',
            ),
            (
                "app/build.gradle.kts",
                "logger.lifecycle(",
                'check(android.signingConfigs.findByName("release") != null)\n            logger.lifecycle(',
            ),
            (".github/workflows/ci.yml", ":app:testProviderDebugUnitTest", ":app:testDebugUnitTest"),
            (".github/workflows/ci.yml", ":app:assembleProviderDebug", ":app:assembleDebug"),
        )
        for relative, old, new in mutations:
            with self.subTest(relative=relative, old=old), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_build_modes_fixture(root)
                path = root / relative
                original = path.read_text("utf-8")
                self.assertIn(old, original)
                write_text(path, original.replace(old, new, 1))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_build_modes()

    def test_ci_cannot_downgrade_readiness_or_bypass_the_wrapper(self) -> None:
        mutations = (
            lambda text: text.replace("--require-build-ready ", "", 1),
            lambda text: text.replace("if ./gradlew \\", "if gradle \\", 1),
        )
        for mutate in mutations:
            with self.subTest(mutate=mutate), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_build_modes_fixture(root)
                ci_path = root / ".github/workflows/ci.yml"
                write_text(ci_path, mutate(ci_path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_build_modes()


class CiResilienceTest(unittest.TestCase):
    def test_current_sdk_cache_and_two_retry_loop_are_admitted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / ".github/workflows/ci.yml"
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / ".github/workflows/ci.yml", destination)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_ci_resilience()

    def test_cache_or_bounded_retry_removal_is_rejected(self) -> None:
        mutations = (
            lambda text: text.replace("actions/cache@v6", "actions/cache@removed", 1),
            lambda text: text.replace("for attempt in 1 2 3; do", "for attempt in 1; do", 1),
            lambda text: text.replace("gradle/actions/setup-gradle@v6", "gradle/actions/setup-gradle@removed", 1),
            lambda text: text.replace("for build_attempt in 1 2 3; do", "for build_attempt in 1; do", 1),
        )
        for mutate in mutations:
            with self.subTest(mutate=mutate), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                destination = root / ".github/workflows/ci.yml"
                destination.parent.mkdir(parents=True, exist_ok=True)
                source = (SOURCE_ROOT / ".github/workflows/ci.yml").read_text("utf-8")
                write_text(destination, mutate(source))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_ci_resilience()


class InputWorkflowTest(unittest.TestCase):
    INPUT_FILES = (
        "verification.properties",
        ".gitattributes",
        ".gitignore",
        "build.gradle.kts",
        "app/build.gradle.kts",
        "tools/stage_protocol_artifacts.ps1",
        "tools/stage_lua_source.ps1",
        "tools/verify_debug_artifacts.ps1",
        "tools/build_runnable_provider.ps1",
        "tools/verify_release_candidate_artifacts.ps1",
        "tools/verify_local.ps1",
        "tools/verify_lua_archive.ps1",
        "docs/release-candidate-rc2.md",
        "docs/release-candidate-rc2-emulator-smoke.md",
        "docs/release-candidate-rc2-api-matrix.md",
        "ROADMAP-R4.md",
        "README.md",
        ".readme/README-en.md",
    )

    def copy_inputs(self, root: Path) -> None:
        for relative in self.INPUT_FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)

    def test_current_input_workflows_are_pinned(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_inputs(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_input_workflows()

    def test_missing_git_exception_or_archive_lock_comparison_is_rejected(self) -> None:
        mutations = (
            (
                "legacy Android Kotlin plugin",
                "app/build.gradle.kts",
                lambda text: text.replace(
                    'id("com.android.application")',
                    'id("com.android.application")\n    id("org.jetbrains.kotlin.android")',
                    1,
                ),
            ),
            (
                "missing upstream Lua whitespace exception",
                ".gitattributes",
                lambda text: text.replace(
                    "app/src/main/cpp/vendor/lua-5.4.8/src/** -whitespace\n",
                    "",
                ),
            ),
            (
                "missing native build output ignore",
                ".gitignore",
                lambda text: text.replace(".cxx/\n", ""),
            ),
            ("missing AAR exception", ".gitignore", lambda text: text.replace("!protocol/*.aar\n", "")),
            ("late JAR ignore", ".gitignore", lambda text: text + "*.jar\n"),
            (
                "archive no longer compared with lock",
                "tools/stage_lua_source.ps1",
                lambda text: text.replace(
                    "$archiveSha256 -ne $expectedArchiveSha256 -or $archiveSha256 -ne $lock.sha256",
                    "$archiveSha256 -ne $expectedArchiveSha256",
                ),
            ),
            (
                "Lua vendor timestamp exceeds verifier precision",
                "tools/stage_lua_source.ps1",
                lambda text: text.replace(
                    "yyyy-MM-dd'T'HH:mm:ss.ffffff'Z'",
                    "yyyy-MM-dd'T'HH:mm:ss.fffffff'Z'",
                ),
            ),
            (
                "protocol build cache admitted",
                "tools/stage_protocol_artifacts.ps1",
                lambda text: text.replace("--no-build-cache", "--build-cache"),
            ),
            (
                "protocol build uses caller working directory",
                "tools/stage_protocol_artifacts.ps1",
                lambda text: text.replace(
                    '"--project-dir=$checkout"',
                    '"--project-dir=$repositoryRoot"',
                ),
            ),
            (
                "debug artifact gate weakens ZIP alignment",
                "tools/verify_debug_artifacts.ps1",
                lambda text: text.replace("zipalign -c -P 16 4", "zipalign -c -P 4 4"),
            ),
            (
                "debug artifact gate admits AndroidTest BuildConfig",
                "tools/verify_debug_artifacts.ps1",
                lambda text: text.replace(
                    "app/build/generated/source/buildConfig/provider/debug/",
                    "app/build/generated/source/buildConfig/",
                    1,
                ),
            ),
            (
                "debug artifact gate loses generated DEBUG identity",
                "tools/verify_debug_artifacts.ps1",
                lambda text: text.replace(
                    'DEBUG = Boolean.parseBoolean("true");',
                    "DEBUG = true;",
                    1,
                ),
            ),
            (
                "release artifact gate expects the wrong generated DEBUG shape",
                "tools/verify_release_candidate_artifacts.ps1",
                lambda text: text.replace(
                    "DEBUG = false;",
                    'DEBUG = Boolean.parseBoolean("false");',
                    1,
                ),
            ),
            (
                "debug artifact gate bypasses the JVM count source",
                "tools/verify_debug_artifacts.ps1",
                lambda text: text.replace(
                    "$expectedTests = [int]$verificationProperties.JVM_TEST_COUNT",
                    "$expectedTests = 30",
                    1,
                ),
            ),
            (
                "release artifact gate bypasses the JVM count source",
                "tools/verify_release_candidate_artifacts.ps1",
                lambda text: text.replace(
                    "$expectedTests = [int]$verificationProperties.JVM_TEST_COUNT",
                    "$expectedTests = 30",
                    1,
                ),
            ),
            (
                "invalid JVM count source",
                "verification.properties",
                lambda text: "JVM_TEST_COUNT=0\n",
            ),
            (
                "release artifact gate drops signer certificate derivation",
                "tools/verify_release_candidate_artifacts.ps1",
                lambda text: text.replace(
                    "keytoolCommand.Source -exportcert -rfc",
                    "keytoolCommand.Source -list -rfc",
                    1,
                ),
            ),
            (
                "local gate can reach the network",
                "tools/verify_local.ps1",
                lambda text: text.replace("'--offline'", "'--refresh-dependencies'", 1),
            ),
            (
                "runnable provider no longer compares the Host signer",
                "tools/build_runnable_provider.ps1",
                lambda text: text.replace(
                    "$hostSigner = Read-CertificateSha256 $resolvedHostApk",
                    "$hostSigner = $pluginSigner",
                    1,
                ),
            ),
            (
                "runnable provider no longer checks the Host version",
                "tools/build_runnable_provider.ps1",
                lambda text: text.replace(
                    "if ($hostVersionCode -lt $requiredHostVersionCode)",
                    "if ($false)",
                    1,
                ),
            ),
            (
                "runnable provider can reach the network",
                "tools/build_runnable_provider.ps1",
                lambda text: text.replace('"--offline"', '"--refresh-dependencies"', 1),
            ),
            (
                "runnable provider can reuse stale outputs",
                "tools/build_runnable_provider.ps1",
                lambda text: text.replace('        ":app:clean"\n', "", 1),
            ),
            (
                "runnable provider drops the strict artifact gate",
                "tools/build_runnable_provider.ps1",
                lambda text: text.replace(
                    '    & (Join-Path $root "tools/verify_release_candidate_artifacts.ps1") `',
                    "    Write-Host 'artifact gate skipped'",
                    1,
                ),
            ),
            (
                "runnable provider receipt drops revision binding",
                "tools/build_runnable_provider.ps1",
                lambda text: text.replace("revision=$sourceRevision", "revision=unknown", 1),
            ),
            (
                "signed candidate completion is unchecked",
                "ROADMAP-R4.md",
                lambda text: text.replace(
                    "- [x] **rc.2 候选重建**",
                    "- [ ] **rc.2 候选重建**",
                    1,
                ),
            ),
            (
                "signed candidate receipt digest drifts",
                "docs/release-candidate-rc2.md",
                lambda text: text.replace(
                    "93f72bc7d38a975b939e97e9e8a47873fc43a1419290cda07f0b803d27c85dfd",
                    "0" * 64,
                ),
            ),
            (
                "emulator smoke Provider digest drifts",
                "docs/release-candidate-rc2-emulator-smoke.md",
                lambda text: text.replace(
                    "c92fbea3c878d7b2ba1c28bdca168201b98c28c6bf62a953f63e2c9771f45a12",
                    "0" * 64,
                ),
            ),
            (
                "API matrix target run ID drifts",
                "docs/release-candidate-rc2-api-matrix.md",
                lambda text: text.replace("rc2api36-20260825052833", "rc2api36-unverified"),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_inputs(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_input_workflows()

        for relative in (
            "protocol/.gitignore",
            "gradle/.gitignore",
            "gradle/wrapper/.gitignore",
        ):
            with self.subTest(label=f"nested ignore: {relative}"), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_inputs(root)
                write_text(root / relative, "*.aar\n*.jar\n")
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaisesRegex(RuntimeError, "Nested Git-ignore"):
                        verifier.verify_input_workflows()


class RepositoryCheckpointTest(unittest.TestCase):
    def test_repository_stays_valid_and_reports_readiness(self) -> None:
        with mock.patch.object(verifier, "ROOT", SOURCE_ROOT):
            protocol_ready = verifier.verify_protocol()
            vendor_ready = verifier.verify_vendor()
            verifier.verify_manifest()
            verifier.verify_build_modes()
            verifier.verify_ci_resilience()
            verifier.verify_localization_workflow()
            verifier.verify_input_workflows()
            verifier.verify_r4_design_records()
            verifier.verify_native_boundary()
            verifier.verify_watchdog_boundary()
            verifier.verify_crash_diagnostic_boundary()
            verifier.verify_descriptor_boundary()
            verifier.verify_native_android_test_boundary()
            verifier.verify_fault_harness_boundary()
            with mock.patch.object(
                sys,
                "argv",
                ["verify_repository.py", "--require-build-ready"],
            ):
                if protocol_ready and vendor_ready:
                    verifier.main()
                else:
                    with self.assertRaisesRegex(RuntimeError, "not ready"):
                        verifier.main()


class NativeBoundaryTest(unittest.TestCase):
    FILES = (
        "ROADMAP-R4.md",
        "README.md",
        ".readme/README-en.md",
        "app/proguard-rules.pro",
        "app/src/main/cpp/CMakeLists.txt",
        "app/src/main/cpp/cmake/lua54-sources.cmake",
        "app/src/main/cpp/lua_runtime_jni.cpp",
        "app/src/main/cpp/vendor/lua-5.4.8/src/lstate.c",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/LuaProviderMetadata.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/NativeLuaRuntime.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/LuaRuntimeService.kt",
        "app/src/test/java/io/github/supermonster003/autojs6/plugin/lua/runtime/NativeLuaRuntimeBoundaryTest.kt",
        "docs/coroutine-control-boundary.md",
        "docs/native-execution-core.md",
        "docs/ui-toast-v1.md",
    )

    def copy_boundary(self, root: Path) -> None:
        for relative in self.FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)

    def test_current_controlled_print_and_warn_boundary_is_admitted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_boundary(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_native_boundary()

    def test_unbounded_or_missing_global_output_bridge_is_rejected(self) -> None:
        mutations = (
            lambda text: text.replace(
                'lua_setglobal(state, "print");',
                'lua_setglobal(state, "unreviewed_print");',
                1,
            ),
            lambda text: text.replace(
                'lua_pushcfunction(state, autojs_console_error);\n    lua_setglobal(state, "warn");',
                'lua_pushcfunction(state, autojs_console_print);\n    lua_setglobal(state, "warn");',
                1,
            ),
            lambda text: text.replace(
                "return emit_autojs_console(state, kStdoutStreamWireCode);",
                "return 0;",
                1,
            ),
            lambda text: text.replace(
                'lua_pushcfunction(state, autojs_console_log);\n    lua_setfield(state, -2, "info");',
                'lua_pushcfunction(state, autojs_console_error);\n    lua_setfield(state, -2, "info");',
                1,
            ),
            lambda text: text.replace("lua_gettop(state) != 0", "false", 1),
            lambda text: text.replace(
                "argument_count < 1 || argument_count > 2",
                "argument_count > 2",
                1,
            ),
        )
        for mutate in mutations:
            with self.subTest(mutate=mutate), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_boundary(root)
                native = root / "app/src/main/cpp/lua_runtime_jni.cpp"
                write_text(native, mutate(native.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_native_boundary()

    def test_unreviewed_capability_registration_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_boundary(root)
            metadata = (
                root
                / "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/LuaProviderMetadata.kt"
            )
            write_text(
                metadata,
                metadata.read_text("utf-8").replace(
                    "NativeLuaHostCapabilityBridge.MODULE_SNAPSHOT_CAPABILITY,",
                    "NativeLuaHostCapabilityBridge.MODULE_SNAPSHOT_CAPABILITY,\n"
                    "                NativeLuaHostCapabilityBridge.UNREVIEWED_CAPABILITY,",
                    1,
                ),
            )
            with mock.patch.object(verifier, "ROOT", root):
                with self.assertRaisesRegex(RuntimeError, "fixed-shape bridge"):
                    verifier.verify_native_boundary()

    def test_toast_shape_quota_or_acknowledgement_drift_is_rejected(self) -> None:
        mutations = (
            (
                "native byte limit",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace(
                    "constexpr size_t kMaxToastTextBytes = 1024;",
                    "constexpr size_t kMaxToastTextBytes = 2048;",
                    1,
                ),
            ),
            (
                "native call quota",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace(
                    "constexpr uint32_t kMaxToastCallsPerExecution = 4U;",
                    "constexpr uint32_t kMaxToastCallsPerExecution = 8U;",
                    1,
                ),
            ),
            (
                "pre-dispatch quota charge",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace("++control->toast_dispatches;", "", 1),
            ),
            (
                "single native dispatch",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace("CallVoidMethod(", "CallObjectMethod(", 1),
            ),
            (
                "Lua table shape",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace(
                    'lua_setfield(state, -2, "ui");',
                    'lua_setfield(state, -2, "unreviewedUi");',
                    1,
                ),
            ),
            (
                "Kotlin byte limit",
                "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/NativeLuaRuntime.kt",
                lambda text: text.replace("const val MAX_TOAST_TEXT_BYTES = 1024", "const val MAX_TOAST_TEXT_BYTES = 2048", 1),
            ),
            (
                "closed acknowledgement",
                "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/NativeLuaRuntime.kt",
                lambda text: text.replace("require(accepted.value)", "checkNotNull(accepted)", 1),
            ),
            (
                "JVM grant and denial evidence",
                "app/src/test/java/io/github/supermonster003/autojs6/plugin/lua/runtime/NativeLuaRuntimeBoundaryTest.kt",
                lambda text: text.replace(
                    "toastCapabilityGrantDenialAndClosedShapesStayDeterministic",
                    "toastBoundaryUnreviewed",
                    1,
                ),
            ),
            (
                "recorded toast artifact identity",
                "docs/ui-toast-v1.md",
                lambda text: text.replace(
                    "ab62c4bb40f77259f7d5f9eaad5ca213a72186ef8dea0897bd491ca4774aab5a",
                    "0" * 64,
                ),
            ),
            (
                "recorded Host boundary",
                "docs/ui-toast-v1.md",
                lambda text: text.replace(
                    "4a9718d63923834c9a99fd70e0cd58c898e138f6",
                    "0" * 40,
                ),
            ),
            (
                "Roadmap toast completion",
                "ROADMAP-R4.md",
                lambda text: text.replace(
                    "- [x] **`toast` 能力 (`ui.toast.v1`)**",
                    "- [ ] **`toast` 能力 (`ui.toast.v1`)**",
                    1,
                ),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_boundary(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_native_boundary()

    def test_storage_shape_quota_registry_or_retry_drift_is_rejected(self) -> None:
        mutations = (
            (
                "native key limit",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace(
                    "constexpr size_t kMaxStorageKeyBytes = 64;",
                    "constexpr size_t kMaxStorageKeyBytes = 128;",
                    1,
                ),
            ),
            (
                "native operation quota",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace(
                    "constexpr uint32_t kMaxStorageOperationsPerExecution = 64U;",
                    "constexpr uint32_t kMaxStorageOperationsPerExecution = 128U;",
                    1,
                ),
            ),
            (
                "single native get dispatch",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace(
                    "control->storage_get_method,",
                    "control->device_info_method,",
                    1,
                ),
            ),
            (
                "Lua storage table shape",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace(
                    'lua_setfield(state, -2, "storage");',
                    'lua_setfield(state, -2, "unreviewedStorage");',
                    1,
                ),
            ),
            (
                "canonical value limit",
                "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/NativeLuaRuntime.kt",
                lambda text: text.replace(
                    "const val MAX_ENCODED_VALUE_BYTES = 252 * 1024",
                    "const val MAX_ENCODED_VALUE_BYTES = 320 * 1024",
                    1,
                ),
            ),
            (
                "Kotlin fixed get",
                "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/NativeLuaRuntime.kt",
                lambda text: text.replace(
                    "fun storageGet(keyUtf8: ByteArray): ByteArray?",
                    "fun unreviewedStorageGet(keyUtf8: ByteArray): ByteArray?",
                    1,
                ),
            ),
            (
                "R8 storage descriptor",
                "app/proguard-rules.pro",
                lambda text: text.replace("byte[] storageGet(byte[]);", "byte[] renamedStorage(byte[]);", 1),
            ),
            (
                "capability registry",
                "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/LuaProviderMetadata.kt",
                lambda text: text.replace(
                    "        NativeLuaHostCapabilityBridge.STORAGE_KV_CAPABILITY,\n",
                    "",
                    1,
                ),
            ),
            (
                "JVM fixed shapes",
                "app/src/test/java/io/github/supermonster003/autojs6/plugin/lua/runtime/NativeLuaRuntimeBoundaryTest.kt",
                lambda text: text.replace(
                    "storageCapabilityUsesOnlyFixedShapesAndCanonicalValues",
                    "storageFixedShapesUnreviewed",
                    1,
                ),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_boundary(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_native_boundary()

    def test_coroutine_control_or_inventory_drift_is_rejected(self) -> None:
        mutations = (
            (
                "missing coroutine source",
                "app/src/main/cpp/cmake/lua54-sources.cmake",
                lambda text: text.replace("    src/lcorolib.c\n", "", 1),
            ),
            (
                "unrestricted linit source",
                "app/src/main/cpp/cmake/lua54-sources.cmake",
                lambda text: text.replace("    src/lcorolib.c\n", "    src/lcorolib.c\n    src/linit.c\n", 1),
            ),
            (
                "coroutine library not opened",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace(
                    "        {LUA_COLIBNAME, luaopen_coroutine},\n",
                    "",
                    1,
                ),
            ),
            (
                "allocator breach not sticky",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace("budget->limit_exceeded = true;", "return nullptr;", 1),
            ),
            (
                "sticky OOM result bypass",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace("if (budget.limit_exceeded) {", "if (false) {", 1),
            ),
            (
                "child hook inheritance",
                "app/src/main/cpp/vendor/lua-5.4.8/src/lstate.c",
                lambda text: text.replace("L1->hook = L->hook;", "L1->hook = NULL;", 1),
            ),
            (
                "allocator teardown proof",
                "docs/coroutine-control-boundary.md",
                lambda text: text.replace("accounting_failed == false", "accounting is unknown", 1),
            ),
            (
                "recorded artifact identity",
                "docs/coroutine-control-boundary.md",
                lambda text: text.replace(
                    "244345a1eb0512ca8cb018012614713d43eef3aab500d0086a4d1978199ccaac",
                    "0" * 64,
                ),
            ),
            (
                "Roadmap completion",
                "ROADMAP-R4.md",
                lambda text: text.replace("- [x] **协程库受控引入**", "- [ ] **协程库受控引入**", 1),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_boundary(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_native_boundary()


class DescriptorBoundaryTest(unittest.TestCase):
    FILES = (
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/execution/LuaExecutionSessionController.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/BinderLuaHostCapabilityInvoker.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/LuaFileDescriptorLedger.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/LuaRuntimeExecutionManager.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/LuaRuntimeService.kt",
        "app/src/test/java/io/github/supermonster003/autojs6/plugin/lua/runtime/execution/LuaExecutionSessionControllerTest.kt",
        "app/src/test/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/LuaFileDescriptorLedgerTest.kt",
        "app/src/androidTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/BinderLuaHostCapabilityInvokerInstrumentationTest.kt",
        "app/src/faultTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/debug/LuaRuntimeFaultService.kt",
    )

    def copy_boundary(self, root: Path) -> None:
        for relative in self.FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)

    def test_current_descriptor_ledger_and_tiny_deadline_boundary_are_admitted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_boundary(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_descriptor_boundary()

    def test_descriptor_release_or_timeout_terminal_removal_is_rejected(self) -> None:
        mutations = (
            (
                "incoming source release",
                self.FILES[4],
                lambda text: text.replace("incomingOwnership?.close()", "Unit", 1),
            ),
            (
                "duplicated source release",
                self.FILES[3],
                lambda text: text.replace("ownership.close()", "Unit", 1),
            ),
            (
                "host payload release",
                self.FILES[1],
                lambda text: text.replace("ownerships[index]?.close()", "Unit", 1),
            ),
            (
                "tiny deadline terminal",
                self.FILES[0],
                lambda text: text.replace(
                    "timeout?.let { failure -> deliver { it.onFailed(failure) } }",
                    "Unit",
                    1,
                ),
            ),
            (
                "fault harness incoming source release",
                self.FILES[8],
                lambda text: text.replace("incomingOwnership?.close()", "Unit", 1),
            ),
            (
                "host capability retry",
                self.FILES[1],
                lambda text: text.replace(
                    "val deadlineNanos = deadlineAfter(timeoutMillis)",
                    "broker.invoke(\n"
                    "            LuaRuntimeCodec.encodeHostRequest(request),\n"
                    "            emptyArray<ParcelFileDescriptor>(),\n"
                    "            callback,\n"
                    "        )\n\n"
                    "        val deadlineNanos = deadlineAfter(timeoutMillis)",
                    1,
                ),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_boundary(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_descriptor_boundary()


class NativeAndroidBoundaryTest(unittest.TestCase):
    FILES = (
        "app/build.gradle.kts",
        "app/src/androidTestNativeTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/NativeLuaRuntimeInstrumentationTest.kt",
    )

    def test_native_test_identity_service_absence_or_binding_drift_is_rejected(self) -> None:
        mutations = (
            (
                "native-test identity",
                lambda text: text.replace(
                    'context.packageName.endsWith(".native_test")',
                    'context.packageName.endsWith(".fault_test")',
                    1,
                ),
            ),
            (
                "physical service absence",
                lambda text: text.replace(
                    "PackageManager.NameNotFoundException::class.java",
                    "IllegalStateException::class.java",
                    1,
                ),
            ),
            (
                "production bind",
                lambda text: text + "\n// bindService( production provider )\n",
            ),
        )
        for label, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for relative in self.FILES:
                    destination = root / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(SOURCE_ROOT / relative, destination)
                test_path = root / self.FILES[1]
                write_text(test_path, mutate(test_path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_native_android_test_boundary()

    def test_pcall_coroutine_deadline_cancel_yield_or_oom_evidence_drift_is_rejected(self) -> None:
        mutations = (
            (
                "pcall visibility",
                lambda text: text.replace(
                    "pcallAndXpcallRemainAbsentInMainAndCoroutines",
                    "pcallVisibilityUnverified",
                    1,
                ),
            ),
            (
                "nested pcall dispatch",
                lambda text: text.replace(
                    "rejectedNestedPcallCannotCatchOrDispatch",
                    "nestedPcallDispatchUnverified",
                    1,
                ),
            ),
            (
                "xpcall handler",
                lambda text: text.replace(
                    "rejectedXpcallCannotRunMessageHandler",
                    "xpcallHandlerUnverified",
                    1,
                ),
            ),
            (
                "deadline",
                lambda text: text.replace(
                    "coroutineInfiniteLoopHonoursInheritedDeadlineHook",
                    "coroutineDeadlineUnverified",
                    1,
                ),
            ),
            (
                "cancel resume",
                lambda text: text.replace(
                    "local resumed = coroutine.resume(worker)",
                    "local resumed = true",
                ),
            ),
            (
                "yield accounting",
                lambda text: text.replace(
                    "coroutine.yield(index, #retained[index])",
                    "return index",
                    1,
                ),
            ),
            (
                "caught OOM",
                lambda text: text.replace(
                    "if resumed then return 1 end",
                    "error('OOM outcome unverified')",
                    1,
                ),
            ),
        )
        for label, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for relative in self.FILES:
                    destination = root / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(SOURCE_ROOT / relative, destination)
                test_path = root / self.FILES[1]
                write_text(test_path, mutate(test_path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_native_android_test_boundary()

    def test_toast_smoke_or_quota_evidence_drift_is_rejected(self) -> None:
        mutations = (
            (
                "successful fixed-shape smoke",
                lambda text: text.replace(
                    "nativeRunnerMapsTheFixedToastCapabilityWithoutAResultOrRetry",
                    "nativeRunnerToastSmokeRemoved",
                    1,
                ),
            ),
            (
                "four-call quota",
                lambda text: text.replace(
                    "for index = 1, 4 do toast('accepted-' .. index) end",
                    "for index = 1, 5 do toast('accepted-' .. index) end",
                    1,
                ),
            ),
            (
                "fifth call caught by coroutine",
                lambda text: text.replace(
                    "local child = coroutine.create(function() toast('fifth') end)",
                    "local child = coroutine.create(function() return true end)",
                    1,
                ),
            ),
            (
                "oversized text",
                lambda text: text.replace("string.rep('x', 1025)", "string.rep('x', 1024)", 1),
            ),
            (
                "malformed UTF-8",
                lambda text: text.replace(
                    "require('autojs').ui.toast(string.char(0xc3, 0x28))",
                    "require('autojs').ui.toast('valid')",
                    1,
                ),
            ),
            (
                "overlong UTF-8",
                lambda text: text.replace("string.char(0xc0, 0x80)", "'valid'", 1),
            ),
            (
                "surrogate UTF-8",
                lambda text: text.replace("string.char(0xed, 0xa0, 0x80)", "'valid'", 1),
            ),
            (
                "out-of-range UTF-8",
                lambda text: text.replace(
                    "string.char(0xf4, 0x90, 0x80, 0x80)",
                    "'valid'",
                    1,
                ),
            ),
            (
                "truncated UTF-8",
                lambda text: text.replace("string.char(0xf0, 0x90)", "'valid'", 1),
            ),
        )
        for label, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for relative in self.FILES:
                    destination = root / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(SOURCE_ROOT / relative, destination)
                test_path = root / self.FILES[1]
                write_text(test_path, mutate(test_path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_native_android_test_boundary()

    def test_storage_shape_value_quota_or_denial_evidence_drift_is_rejected(self) -> None:
        mutations = (
            (
                "fixed-shape round trip",
                lambda text: text.replace(
                    "nativeRunnerRoundTripsTheFixedStorageCapabilityWithoutRetry",
                    "nativeRunnerStorageRoundTripRemoved",
                    1,
                ),
            ),
            (
                "storage table",
                lambda text: text.replace(
                    "assert(type(storage) == 'table')",
                    "assert(storage == nil)",
                    1,
                ),
            ),
            (
                "invalid key",
                lambda text: text.replace(
                    "require('autojs').storage.get('bad/key')",
                    "require('autojs').storage.get('valid_key')",
                    1,
                ),
            ),
            (
                "cyclic value",
                lambda text: text.replace("value.self = value", "value.self = true", 1),
            ),
            (
                "operation quota",
                lambda text: text.replace(
                    "for index = 1, 65 do storage.get('key') end",
                    "for index = 1, 64 do storage.get('key') end",
                    1,
                ),
            ),
            (
                "mutation quota",
                lambda text: text.replace(
                    "for index = 1, 33 do storage.remove('key') end",
                    "for index = 1, 32 do storage.remove('key') end",
                    1,
                ),
            ),
        )
        for label, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for relative in self.FILES:
                    destination = root / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(SOURCE_ROOT / relative, destination)
                test_path = root / self.FILES[1]
                write_text(test_path, mutate(test_path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_native_android_test_boundary()


class FaultHarnessBoundaryTest(unittest.TestCase):
    FILES = (
        ".readme/README-en.md",
        "app/build.gradle.kts",
        "app/src/main/AndroidManifest.xml",
        "app/src/faultTest/AndroidManifest.xml",
        "app/src/main/cpp/CMakeLists.txt",
        "app/src/main/cpp/lua_runtime_jni.cpp",
        "app/src/faultTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/debug/NativeLuaFaults.kt",
        "app/src/faultTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/debug/LuaRuntimeFaultService.kt",
        "app/src/faultTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/debug/LuaRuntimeFaultPeerService.kt",
        "app/src/androidTestFaultTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/LuaRuntimeFaultRecoveryInstrumentationTest.kt",
        "tools/verify_fault_harness_artifacts.ps1",
    )

    def copy_boundary(self, root: Path) -> None:
        for relative in self.FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)

    def test_current_fault_variant_is_isolated_and_uses_production_sessions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_boundary(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_fault_harness_boundary()

    def test_export_or_production_route_bypass_is_rejected(self) -> None:
        mutations = (
            (
                "exported service",
                "app/src/faultTest/AndroidManifest.xml",
                lambda text: text.replace('android:exported="false"', 'android:exported="true"'),
            ),
            (
                "manager bypass",
                "app/src/faultTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/debug/LuaRuntimeFaultService.kt",
                lambda text: text.replace("executionManager.create(", "bypass.create(", 1),
            ),
            (
                "peer process isolation",
                "app/src/faultTest/AndroidManifest.xml",
                lambda text: text.replace(
                    'android:process=":lua_fault_peer"',
                    'android:process=":lua_runtime"',
                    1,
                ),
            ),
            (
                "peer kill control",
                "app/src/faultTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/debug/LuaRuntimeFaultPeerService.kt",
                lambda text: text.replace(
                    "mainHandler.post { Process.killProcess(Process.myPid()) }",
                    "Unit",
                    1,
                ),
            ),
            (
                "blocked pipe evidence",
                "app/src/androidTestFaultTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/"
                "LuaRuntimeFaultRecoveryInstrumentationTest.kt",
                lambda text: text.replace("ParcelFileDescriptor.createPipe()", "emptyArray()", 1),
            ),
            (
                "release peer exclusion",
                "tools/verify_fault_harness_artifacts.ps1",
                lambda text: text.replace(
                    ".Contains('LuaRuntimeFault')",
                    ".Contains('LuaRuntimeFaultService')",
                    1,
                ),
            ),
            (
                "release BuildConfig identity",
                "tools/verify_fault_harness_artifacts.ps1",
                lambda text: text.replace("DEBUG = false;", "DEBUG = true;", 1),
            ),
            (
                "release audit intermediate",
                "app/build.gradle.kts",
                lambda text: text.replace(
                    '"packageProviderReleaseUniversalApk",',
                    '"packageProviderReleaseResources",',
                    1,
                ),
            ),
            (
                "unguarded native entry",
                "app/src/main/cpp/lua_runtime_jni.cpp",
                lambda text: text.replace(
                    "#if defined(AUTOJS_LUA_DEBUG_FAULT_HARNESS)\nextern \"C\" JNIEXPORT void JNICALL",
                    "extern \"C\" JNIEXPORT void JNICALL",
                    1,
                ),
            ),
            (
                "missing published release checklist",
                ".readme/README-en.md",
                lambda text: text.replace(
                    "RELEASE_VARIANT_FAULT_HARNESS_EXCLUSION_PASS",
                    "UNVERIFIED_FAULT_HARNESS",
                    1,
                ),
            ),
            (
                "stale fault intermediates",
                ".readme/README-en.md",
                lambda text: text.replace(
                    "    ':app:externalNativeBuildProviderRelease'\n"
                    "    '--rerun-tasks'\n",
                    "    ':app:externalNativeBuildProviderRelease'\n",
                    1,
                ),
            ),
            (
                "unclean fault intermediates",
                ".readme/README-en.md",
                lambda text: text.replace(
                    "$faultArgs = @(\n    ':app:clean'\n",
                    "$faultArgs = @(\n",
                    1,
                ),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_boundary(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_fault_harness_boundary()


class PublicReleaseMaterialsTest(unittest.TestCase):
    FILES = (
        "protocol/protocol-artifacts.lock.json",
        "app/build.gradle.kts",
        "tools/verify_release_candidate_artifacts.ps1",
        "THIRD_PARTY_NOTICES.md",
        "ROADMAP-R4.md",
        "README.md",
        ".readme/README-en.md",
        "docs/public-release-policy.md",
        "docs/release-v0.1.0-rc.2-draft.md",
        "third_party/apache-2.0/LICENSE.txt",
        "third_party/lua-5.4/LICENSE.txt",
        "third_party/android-ndk-r28c/NOTICE.toolchain.txt",
    )

    def copy_boundary(self, root: Path) -> None:
        for relative in self.FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)
        shutil.copytree(
            SOURCE_ROOT / "third_party/autojs6-protocol-source",
            root / "third_party/autojs6-protocol-source",
        )

    def test_current_public_materials_bind_notices_source_release_draft_and_tag_policy(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_boundary(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_public_release_materials()

    def test_license_source_native_inventory_or_publication_guard_drift_is_rejected(self) -> None:
        mutations = (
            (
                "corresponding source content",
                "third_party/autojs6-protocol-source/plugin-api/common-plugin-api/consumer-rules.pro",
                lambda text: text + "# untracked modification\n",
            ),
            (
                "corresponding source revision",
                "third_party/autojs6-protocol-source/SOURCE_PROVENANCE.json",
                lambda text: text.replace(
                    "3b7378758c5a4f68e8680a78cf2c541c23628489",
                    "0" * 40,
                    1,
                ),
            ),
            (
                "transitive annotations notice",
                "THIRD_PARTY_NOTICES.md",
                lambda text: text.replace("## JetBrains Annotations 13.0", "## Omitted annotations", 1),
            ),
            (
                "exact NDK notice",
                "third_party/android-ndk-r28c/NOTICE.toolchain.txt",
                lambda text: text.replace("The LLVM Project", "An unknown project", 1),
            ),
            (
                "static LLVM runtime selection",
                "app/build.gradle.kts",
                lambda text: text.replace('"-DANDROID_STL=c++_static",', "", 1),
            ),
            (
                "unexpected native library exclusion",
                "tools/verify_release_candidate_artifacts.ps1",
                lambda text: text.replace(
                    "$allNativeEntries.Count -ne $nativeEntries.Count",
                    "$false",
                    1,
                ),
            ),
            (
                "release draft universal digest",
                "docs/release-v0.1.0-rc.2-draft.md",
                lambda text: text.replace(
                    "93f72bc7d38a975b939e97e9e8a47873fc43a1419290cda07f0b803d27c85dfd",
                    "0" * 64,
                    1,
                ),
            ),
            (
                "do-not-publish guard",
                "docs/release-v0.1.0-rc.2-draft.md",
                lambda text: text.replace("DRAFT — DO NOT PUBLISH", "READY TO PUBLISH", 1),
            ),
            (
                "immutable tag policy",
                "docs/public-release-policy.md",
                lambda text: text.replace("Tags are annotated and immutable", "Tags may move", 1),
            ),
            (
                "published license summary",
                "README.md",
                lambda text: text.replace("Android NDK LLVM", "native", 1),
            ),
            (
                "Roadmap material completion",
                "ROADMAP-R4.md",
                lambda text: text.replace(
                    "- [x] **公开发布物料**",
                    "- [ ] **公开发布物料**",
                    1,
                ),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_boundary(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_public_release_materials()


class ProductionSoakBoundaryTest(unittest.TestCase):
    FILES = (
        "ROADMAP-R4.md",
        "docs/production-soak-plan.md",
        "docs/production-soak-round-1.md",
        "docs/production-soak-round-2.md",
        "tools/run_production_soak.ps1",
    )

    def copy_boundary(self, root: Path) -> None:
        for relative in self.FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)

    def test_current_soak_boundary_is_consecutive_exact_and_emulator_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_boundary(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_production_soak_boundary()

    def test_duration_workload_fd_artifact_or_honesty_drift_is_rejected(self) -> None:
        mutations = (
            (
                "seven-day duration",
                "tools/run_production_soak.ps1",
                lambda text: text.replace("$RequiredDays = 7", "$RequiredDays = 1", 1),
            ),
            (
                "daily workload",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "$ProductionIterations = 250",
                    "$ProductionIterations = 10",
                    1,
                ),
            ),
            (
                "emulator serial guard",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "[ValidatePattern('^emulator-[0-9]+$')]",
                    "[ValidateNotNullOrEmpty()]",
                    1,
                ),
            ),
            (
                "qemu property guard",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "getprop', 'ro.kernel.qemu'",
                    "getprop', 'ro.product.model'",
                    1,
                ),
            ),
            (
                "root FD observation",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "Invoke-Captured $script:Adb @('-s', $Serial, 'root')",
                    "Invoke-Captured $script:Adb @('-s', $Serial, 'version')",
                    1,
                ),
            ),
            (
                "exact Provider artifact",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "c92fbea3c878d7b2ba1c28bdca168201b98c28c6bf62a953f63e2c9771f45a12",
                    "0" * 64,
                    1,
                ),
            ),
            (
                "PowerShell version comparison",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "if ($VersionCode -gt 0 -and $Identity.versionCode -ne $VersionCode)",
                    "if ($VersionCode.Value -gt 0 -and $Identity.versionCode -ne $VersionCode.Value)",
                    1,
                ),
            ),
            (
                "PowerShell FD comparison",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "[int] $Expected = -1",
                    "[Nullable[int]] $Expected",
                    1,
                ).replace(
                    "$current -eq $Expected",
                    "$current -eq $Expected.Value",
                    1,
                ),
            ),
            (
                "portable state overwrite",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "[IO.File]::Move($temporary, $Path, $true)",
                    "[IO.File]::Replace($temporary, $Path, $null)",
                    1,
                ),
            ),
            (
                "failure log retention",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    '"$dayLabel-failure-logcat-all.txt"',
                    '"$dayLabel-discarded.txt"',
                    1,
                ),
            ),
            (
                "same PID across days",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "$runtimePid -ne $productionState.runtimePid",
                    "$false",
                    1,
                ),
            ),
            (
                "exact final FD recovery",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "Wait-StableFdCount $runtimePid $baselineFd",
                    "Wait-StableFdCount $runtimePid $null",
                    1,
                ),
            ),
            (
                "watchdog log rejection",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "event=lua_runtime_fail_stop",
                    "event=ignored",
                    1,
                ),
            ),
            (
                "qualification separation",
                "tools/run_production_soak.ps1",
                lambda text: text.replace(
                    "qualification cannot create or advance production state",
                    "qualification may advance state",
                    1,
                ),
            ),
            (
                "premature Roadmap completion",
                "ROADMAP-R4.md",
                lambda text: text.replace(
                    "- **生产 soak 计划 — 已裁撤 (2026-08-26)**",
                    "- [x] **生产 soak 计划**",
                    1,
                ),
            ),
            (
                "premature round pass",
                "docs/production-soak-round-1.md",
                lambda text: text.replace(
                    "ROUND 1 INVALID — EXTERNAL HOST PACKAGE REPLACEMENT",
                    "ROUND 1 COMPLETE",
                    1,
                ),
            ),
            (
                "round-two premature pass",
                "docs/production-soak-round-2.md",
                lambda text: text.replace(
                    "ROUND 2 CLOSED AFTER DAY 2/7 — PRODUCTION SOAK DESCOPED (2026-08-26)",
                    "ROUND 2 COMPLETE",
                    1,
                ),
            ),
            (
                "round-two day-one receipt",
                "docs/production-soak-round-2.md",
                lambda text: text.replace(
                    "6b7ce09b221c3165428adff234cede20b7bb61b5aad215a3e491c180ebe3d4d8",
                    "0" * 64,
                    1,
                ),
            ),
            (
                "round-two day-two receipt",
                "docs/production-soak-round-2.md",
                lambda text: text.replace(
                    "9b89cb129ddb2e619b98954042e8fb18fc942867563cc25278c7819ad1ccbc61",
                    "0" * 64,
                    1,
                ),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_boundary(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_production_soak_boundary()


class HostLifecycleBoundaryTest(unittest.TestCase):
    FILES = (
        "settings.gradle.kts",
        "ROADMAP-R4.md",
        "app/build.gradle.kts",
        "app/src/main/AndroidManifest.xml",
        "host-lifecycle-test/build.gradle.kts",
        "host-lifecycle-test/src/main/AndroidManifest.xml",
        "host-lifecycle-test/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/host/"
        "lifecycle/test/LuaHostLifecycleInstrumentation.kt",
        "docs/host-lifecycle-matrix.md",
        "docs/release-upgrade-matrix.md",
        "tools/verify_host_lifecycle_matrix.ps1",
        "tools/verify_release_upgrade_matrix.ps1",
    )

    def copy_boundary(self, root: Path) -> None:
        for relative in self.FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)

    def test_current_host_lifecycle_matrix_targets_real_host_and_emulators_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_boundary(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_host_lifecycle_boundary()

    def test_target_package_emulator_guard_pid_or_watchdog_proof_drift_is_rejected(self) -> None:
        mutations = (
            (
                "module inclusion",
                "settings.gradle.kts",
                lambda text: text.replace('include(":host-lifecycle-test")', "", 1),
            ),
            (
                "real Host target",
                "host-lifecycle-test/src/main/AndroidManifest.xml",
                lambda text: text.replace(
                    'android:targetPackage="org.autojs.autojs6"',
                    'android:targetPackage="synthetic.host"',
                    1,
                ),
            ),
            (
                "stale watchdog window",
                "host-lifecycle-test/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/host/"
                "lifecycle/test/LuaHostLifecycleInstrumentation.kt",
                lambda text: text.replace(
                    "const val STALE_WATCHDOG_PROOF_MILLIS = 7_000L",
                    "const val STALE_WATCHDOG_PROOF_MILLIS = 1_000L",
                    1,
                ),
            ),
            (
                "same Binder survival",
                "host-lifecycle-test/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/host/"
                "lifecycle/test/LuaHostLifecycleInstrumentation.kt",
                lambda text: text.replace(
                    "providerBinder.isBinderAlive && providerBinder.pingBinder()",
                    "true",
                    1,
                ),
            ),
            (
                "real Host official Provider smoke",
                "host-lifecycle-test/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/host/"
                "lifecycle/test/LuaHostLifecycleInstrumentation.kt",
                lambda text: text.replace("MODE_SMOKE -> smoke(runId)", "MODE_SMOKE -> Unit", 1),
            ),
            (
                "older Host deterministic rejection",
                "host-lifecycle-test/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/host/"
                "lifecycle/test/LuaHostLifecycleInstrumentation.kt",
                lambda text: text.replace(
                    "MODE_INCOMPATIBLE -> incompatible(runId)",
                    "MODE_INCOMPATIBLE -> Unit",
                    1,
                ),
            ),
            (
                "older Host rejection enters dispatch",
                "host-lifecycle-test/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/host/"
                "lifecycle/test/LuaHostLifecycleInstrumentation.kt",
                lambda text: text.replace(
                    "private fun incompatible(runId: String) {\n        val context = targetContext",
                    "private fun incompatible(runId: String) {\n"
                    "        val context = targetContext\n"
                    "        executeHostLua(context, Any(), \"forbidden\", \"return 7\")",
                    1,
                ),
            ),
            (
                "API 26 reflection call enters minSdk smoke",
                "host-lifecycle-test/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/host/"
                "lifecycle/test/LuaHostLifecycleInstrumentation.kt",
                lambda text: text.replace("method.parameterTypes.size", "method.parameterCount", 1),
            ),
            (
                "emulator serial guard",
                "tools/verify_host_lifecycle_matrix.ps1",
                lambda text: text.replace(
                    "$Serial -notmatch '^emulator-[0-9]+$'",
                    "$false",
                    1,
                ),
            ),
            (
                "qemu property guard",
                "tools/verify_host_lifecycle_matrix.ps1",
                lambda text: text.replace("$isQemu -ne '1'", "$false", 1),
            ),
            (
                "release matrix emulator guard",
                "tools/verify_release_upgrade_matrix.ps1",
                lambda text: text.replace(
                    "$Serial -notmatch '^emulator-[0-9]+$'",
                    "$false",
                    1,
                ),
            ),
            (
                "release matrix deterministic error code",
                "tools/verify_release_upgrade_matrix.ps1",
                lambda text: text.replace(
                    "$ExpectedRejection = 'HOST_VERSION_UNSUPPORTED'",
                    "$ExpectedRejection = 'UNSPECIFIED'",
                    1,
                ),
            ),
            (
                "release matrix API 36 appId support",
                "tools/verify_release_upgrade_matrix.ps1",
                lambda text: text.replace("(?:userId|appId)=", "userId=", 1),
            ),
            (
                "release matrix failure restores rc2",
                "tools/verify_release_upgrade_matrix.ps1",
                lambda text: text.replace(
                    "& $script:Adb -s $Serial install -r $rc2Provider 2>&1 | Out-Null",
                    "Write-Host 'rc2 restore skipped'",
                    1,
                ),
            ),
            (
                "release upgrade Roadmap evidence",
                "ROADMAP-R4.md",
                lambda text: text.replace(
                    "- [x] **升级/回滚路径证据**",
                    "- [ ] **升级/回滚路径证据**",
                    1,
                ),
            ),
            (
                "runtime PID continuity",
                "tools/verify_host_lifecycle_matrix.ps1",
                lambda text: text.replace(
                    "$afterPid -ne $ExpectedRuntimePid",
                    "$false",
                    1,
                ),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_boundary(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_host_lifecycle_boundary()


class WatchdogBoundaryTest(unittest.TestCase):
    WATCHDOG_FILES = (
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/execution/LuaExecutionWatchdog.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/execution/LuaWatchdogEventLogging.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/execution/LuaExecutionSessionController.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/LuaRuntimeExecutionManager.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/LuaRuntimeProcessWatchdog.kt",
        "app/src/test/java/io/github/supermonster003/autojs6/plugin/lua/runtime/execution/LuaExecutionWatchdogTest.kt",
        "docs/watchdog-event-logging.md",
        "ROADMAP-R4.md",
    )

    def copy_watchdog_boundary(self, root: Path) -> None:
        for relative in self.WATCHDOG_FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)

    def test_current_watchdog_boundary_is_token_bound_and_fail_stop(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_watchdog_boundary(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_watchdog_boundary()

    def test_stale_token_or_structured_logger_removal_is_rejected(self) -> None:
        mutations = (
            (
                "stale token",
                self.WATCHDOG_FILES[0],
                lambda text: text.replace("execution.token !== token", "false"),
            ),
            (
                "logger call",
                self.WATCHDOG_FILES[0],
                lambda text: text.replace("eventLogger.logFailStop(reason)", "Unit", 1),
            ),
            (
                "reason tag",
                self.WATCHDOG_FILES[1],
                lambda text: text.replace("stop_cleanup_expired", "deadline_cleanup_expired", 1),
            ),
            (
                "Android adapter",
                self.WATCHDOG_FILES[4],
                lambda text: text.replace(
                    "Log.e(LuaWatchdogLogContract.LOGCAT_TAG, LuaWatchdogLogContract.message(reason))",
                    "Unit",
                    1,
                ),
            ),
            (
                "production injection",
                self.WATCHDOG_FILES[3],
                lambda text: text.replace(
                    "eventLogger = AndroidLuaWatchdogEventLogger",
                    "eventLogger = LuaWatchdogEventLogger.NONE",
                    1,
                ),
            ),
            (
                "Roadmap completion",
                self.WATCHDOG_FILES[7],
                lambda text: text.replace(
                    "- [x] **watchdog 事件可追溯**",
                    "- [ ] **watchdog 事件可追溯**",
                    1,
                ),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_watchdog_boundary(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_watchdog_boundary()


class CrashDiagnosticBoundaryTest(unittest.TestCase):
    FILES = (
        "app/src/main/cpp/lua_runtime_jni.cpp",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/LuaProviderMetadata.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/NativeLuaRuntime.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/diagnostic/LuaCrashDiagnostic.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/diagnostic/LuaRuntimeCrashDiagnostics.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/execution/LuaExecutionSessionController.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/execution/LuaExecutionWatchdog.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/LuaRuntimeExecutionManager.kt",
        "app/src/main/java/io/github/supermonster003/autojs6/plugin/lua/runtime/service/LuaRuntimeService.kt",
        "app/src/faultTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/debug/LuaRuntimeFaultService.kt",
        "app/src/test/java/io/github/supermonster003/autojs6/plugin/lua/runtime/diagnostic/LuaCrashDiagnosticTest.kt",
        "app/src/test/java/io/github/supermonster003/autojs6/plugin/lua/runtime/execution/LuaExecutionSessionControllerTest.kt",
        "app/src/androidTestFaultTest/java/io/github/supermonster003/autojs6/plugin/lua/runtime/LuaRuntimeFaultRecoveryInstrumentationTest.kt",
        "docs/crash-diagnostic-v1.md",
        "ROADMAP-R4.md",
    )

    def copy_boundary(self, root: Path) -> None:
        for relative in self.FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)

    def test_current_private_atomic_diagnostic_lifecycle_is_admitted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_boundary(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_crash_diagnostic_boundary()

    def test_content_retention_or_lifecycle_bypass_is_rejected(self) -> None:
        mutations = (
            (
                "source retention",
                self.FILES[3],
                lambda text: text.replace(
                    "private val directory = File(root, DIRECTORY_NAME)",
                    "private val sourceUtf8 = ByteArray(0)\n"
                    "    private val directory = File(root, DIRECTORY_NAME)",
                    1,
                ),
            ),
            (
                "non-atomic finish",
                self.FILES[3],
                lambda text: text.replace("atomicFile.finishWrite(output)", "output.close()", 1),
            ),
            (
                "full digest retention",
                self.FILES[4],
                lambda text: text.replace(
                    "copyOf(LuaCrashDiagnostic.SOURCE_HASH_PREFIX_BYTES)",
                    "copyOf(32)",
                    1,
                ),
            ),
            (
                "unconditional runtime marker",
                self.FILES[4],
                lambda text: text.replace(
                    "if (present && LAST_ABNORMAL_TERMINATION_FLAG !in capabilities)",
                    "if (LAST_ABNORMAL_TERMINATION_FLAG !in capabilities)",
                    1,
                ),
            ),
            (
                "runner not bracketed",
                self.FILES[5],
                lambda text: text.replace(
                    "crashDiagnostics.nativeExecutionStarted()",
                    "Unit",
                    1,
                ),
            ),
            (
                "watchdog not observed",
                self.FILES[7],
                lambda text: text.replace(
                    "terminationObserver = LuaRuntimeCrashDiagnostics",
                    "terminationObserver = LuaProcessTerminationObserver.NONE",
                    1,
                ),
            ),
            (
                "missing recovery assertion",
                self.FILES[12],
                lambda text: text.replace(
                    "assertPersistedCrashDiagnostic(",
                    "skipPersistedCrashDiagnostic(",
                ),
            ),
            (
                "missing device completion evidence",
                self.FILES[14],
                lambda text: text.replace(
                    "- [x] **崩溃诊断落盘**",
                    "- [ ] **崩溃诊断落盘**",
                    1,
                ),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_boundary(root)
                path = root / relative
                write_text(path, mutate(path.read_text("utf-8")))
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_crash_diagnostic_boundary()


class WrapperInputTest(unittest.TestCase):
    WRAPPER_FILES = (
        "gradlew",
        "gradlew.bat",
        "gradle/wrapper/gradle-wrapper.jar",
        "gradle/wrapper/gradle-wrapper.properties",
    )

    def copy_wrapper(self, root: Path) -> None:
        for relative in self.WRAPPER_FILES:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE_ROOT / relative, destination)

    def test_wrapper_scripts_properties_and_jar_are_pinned(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_wrapper(root)
            with mock.patch.object(verifier, "ROOT", root):
                verifier.verify_wrapper()

    def test_wrapper_property_or_jar_drift_is_rejected(self) -> None:
        mutations = (
            (
                "distribution checksum",
                "gradle/wrapper/gradle-wrapper.properties",
                lambda path: path.write_text(
                    path.read_text("utf-8").replace(
                        verifier.GRADLE_DISTRIBUTION_SHA256,
                        "0" * 64,
                    ),
                    encoding="utf-8",
                ),
            ),
            (
                "wrapper jar",
                "gradle/wrapper/gradle-wrapper.jar",
                lambda path: path.write_bytes(path.read_bytes() + b"drift"),
            ),
        )
        for label, relative, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.copy_wrapper(root)
                mutate(root / relative)
                with mock.patch.object(verifier, "ROOT", root):
                    with self.assertRaises(RuntimeError):
                        verifier.verify_wrapper()


if __name__ == "__main__":
    unittest.main()
