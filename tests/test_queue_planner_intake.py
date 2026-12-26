"""Path B source through the existing intake and discovery boundaries."""

import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.queue_planner_intake import ROOT, SOURCE_DIRS, STANDALONE, plan

REPO = Path(__file__).resolve().parents[1]


class QueuePlannerIntakeTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = Path(scratch.name) / "repo"
        self.store = Path(scratch.name) / "records"
        self.product = self.repo / ROOT
        self.product.mkdir(parents=True)
        for directory in SOURCE_DIRS:
            shutil.copytree(REPO / ROOT / directory, self.product / directory)
        for filename in STANDALONE:
            shutil.copyfile(REPO / ROOT / filename, self.product / filename)
        scripts = self.product / "Scripts"
        scripts.mkdir()
        (scripts / "not-source.sh").write_text("#!/bin/sh\nexit 9\n")
        self.git("init", "-q")
        self.git("config", "user.name", "Local Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.first = self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True).strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "Synthetic intake test")
        return self.git("rev-parse", "HEAD")

    def test_committed_source_is_planned_only_and_retains_native_metadata(self):
        manifest = self.product / "PRODUCT-MANIFEST.json"
        manifest.write_text(manifest.read_text().replace('"release_authorized": false', '"release_authorized": true'))
        result = plan(self.repo, self.store, self.first, "fixture-owner", "test-rights-record")
        body = result["execution_plan"]["plan"]
        self.assertEqual(body["product"]["source_revision"], self.first)
        self.assertEqual(result["source_tree"], self.git("rev-parse", self.first + "^{tree}"))
        self.assertEqual(body["engine"]["selected"]["family"], "ios")
        self.assertIsNone(body["destinations"]["ios-app-store"]["recipe"])
        self.assertIs(body["execution_authorized"], False)
        self.assertTrue(all(task["dispatchable"] is False for task in body["tasks"]))
        from factory.runtime.product_intake import reconcile
        record = reconcile(self.store, body["product"]["product_id"], result["intake_checkpoint"])
        self.assertIs(record["plan"]["destinations"]["ios-app-store"]["distribution_authorized"], False)
        paths = [row["path"] for row in record["plan"]["intake"]["snapshot"]["files"]]
        self.assertIn("QueuePlanner/Resources/PrivacyInfo.xcprivacy", paths)
        self.assertIn("QueuePlanner.xcodeproj/xcshareddata/xcschemes/QueuePlanner.xcscheme", paths)
        self.assertFalse(any(path.startswith("Scripts/") for path in paths))

    def test_refuses_committed_release_flag_and_synthetic_rights(self):
        with self.assertRaisesRegex(ValueError, "not the U05 fixture"):
            plan(self.repo, self.store, self.first, "fixture-owner", "fixture-only")
        manifest = self.product / "PRODUCT-MANIFEST.json"
        manifest.write_text(manifest.read_text().replace('"release_authorized": false', '"release_authorized": true'))
        with self.assertRaisesRegex(ValueError, "release policy"):
            plan(self.repo, self.store, self.commit(), "fixture-owner", "test-rights-record")
        self.assertFalse(self.store.exists())

    def test_rejects_executable_input_behind_new_native_extension(self):
        path = self.product / "QueuePlanner/Resources/executable.xcprivacy"
        path.write_text("#!/bin/sh\nexit 9\n")
        with self.assertRaisesRegex(ValueError, "unexpected executable"):
            plan(self.repo, self.store, self.commit(), "fixture-owner", "test-rights-record")
        self.assertFalse(self.store.exists())
