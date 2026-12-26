from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.ios_simulator_evidence import compare, inventory


def evidence(replica):
    return dict(source_commit="a" * 40, approval_reference="review-001", xcode="Xcode 16",
                simulator_sdk="18.0", simulator_sdk_build="build", macos="macOS 15",
                project="Fixture.xcodeproj", scheme="Fixture", app_sha256={"Fixture": "b" * 64},
                qualification="SYNTHETIC_SIMULATOR_BUILD_ONLY", archive_sha256=replica,
                runner=dict(WP_IOS_REPLICA=replica, GITHUB_RUN_ID="10", GITHUB_RUN_ATTEMPT="1",
                            RUNNER_ARCH="ARM64", ImageVersion="image"))


class SimulatorEvidenceTests(unittest.TestCase):
    def test_compare_matches_app_bytes_not_result_container(self):
        result = compare(evidence("first"), evidence("repeat"))
        self.assertEqual(result["app_reproducibility"], "MATCH")
        self.assertEqual(result["evidence_archive_sha256"], ["first", "repeat"])

    def test_rejects_different_app_toolchain_or_repeated_attempt(self):
        first = evidence("first")
        for field, different in (("app_sha256", {"Fixture": "c" * 64}), ("xcode", "Xcode 17"),
                                 ("source_commit", "d" * 40), ("simulator_sdk_build", "other")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare(first, evidence("repeat") | {field: different})
        second = deepcopy(first)
        with self.assertRaises(ValueError):
            compare(first, second)
        second["runner"].update(WP_IOS_REPLICA="repeat", GITHUB_RUN_ATTEMPT="2")
        with self.assertRaises(ValueError):
            compare(first, second)

    def test_inventory_rejects_missing_app_content_and_provisioning(self):
        with TemporaryDirectory() as directory:
            app = Path(directory) / "Fixture.app"
            app.mkdir()
            with self.assertRaises(ValueError):
                inventory(app)
            for name in ("Fixture", "Info.plist", "Assets.car"):
                (app / name).write_bytes(b"test")
            self.assertEqual(set(inventory(app)), {"Fixture", "Info.plist", "Assets.car"})
            (app / "embedded.mobileprovision").write_bytes(b"fixture")
            with self.assertRaises(ValueError):
                inventory(app)
