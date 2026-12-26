import plistlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.queue_planner_compare import compare


class BundleComparisonTests(unittest.TestCase):
    def test_plist_encoding_only_is_normalized(self):
        with TemporaryDirectory() as tmp:
            first, repeat = Path(tmp) / "a", Path(tmp) / "b"
            info = dict(CFBundleIdentifier="org.example.queueplanner", CFBundleExecutable="QueuePlanner",
                        CFBundleSupportedPlatforms=["iPhoneSimulator"], CFBundleVersion="1")
            for path, fmt in [(first, plistlib.FMT_XML), (repeat, plistlib.FMT_BINARY)]:
                path.mkdir()
                (path / "Info.plist").write_bytes(plistlib.dumps(info, fmt=fmt))
                (path / "QueuePlanner").write_bytes(b"test input")
                (path / "QueuePlanner").chmod(0o755)
            report = compare(first, repeat)
            self.assertEqual(report["raw_differences"], ["Info.plist"])
            self.assertEqual(report["normalized_differences"], [])
            (repeat / "Info.plist").write_bytes(plistlib.dumps(info | {"CFBundleVersion": "2"}))
            (repeat / "QueuePlanner").write_bytes(b"other")
            self.assertEqual(compare(first, repeat)["normalized_differences"], ["Info.plist", "QueuePlanner"])
            with self.assertRaises(ValueError):
                compare(first, first)
            (repeat / "Info.plist").write_bytes(plistlib.dumps(info | {"CFBundleIdentifier": "fixture"}))
            with self.assertRaises(ValueError):
                compare(first, repeat)
