"""The manufacturing entry point refuses execution until a trusted provider exists."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "products/queue-planner/ios/Scripts/build-ios.sh"


class QueuePlannerGovernanceGateTests(unittest.TestCase):
    def test_missing_and_unverified_reference_never_start_xcode(self):
        with TemporaryDirectory() as temp:
            tmp = Path(temp)
            marker = tmp / "invoked"
            fake = tmp / "xcodebuild"
            fake.write_text(f"#!/bin/sh\ntouch '{marker}'\n")
            fake.chmod(0o755)
            for grant in ("", "not-an-authenticated-grant"):
                with self.subTest(grant=grant):
                    env = dict(os.environ, PATH=str(tmp) + os.pathsep + os.defpath,
                               APPROVED_COMMIT="a" * 40, APPROVED_TREE="b" * 40,
                               APPROVED_XCODE_BUILD="test", IOS_SIM_RUNTIME="test",
                               IOS_SIM_DEVICE="test", GOVERNOR_EXECUTION_REF=grant)
                    result = subprocess.run(["bash", str(SCRIPT), str(tmp / "evidence")],
                                            capture_output=True, text=True, env=env, check=False)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("MAX-GOVERNOR authentication", result.stderr)
                    self.assertFalse(marker.exists())
                    self.assertFalse((tmp / "evidence").exists())


if __name__ == "__main__":
    unittest.main()
