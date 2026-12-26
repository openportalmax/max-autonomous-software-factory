"""Bounded read-only custody verification; no Queue Planner build needed."""

from io import BytesIO
import os
from pathlib import Path
import unittest
from warnings import catch_warnings, simplefilter
from zipfile import ZipFile

from tools.wp001_review import ROOT, archive_members, digest, verify


def bundle(entries, manifest=None):
    if manifest is None:
        manifest = "".join(f"{digest(data)}  {name}\n" for name, data in entries).encode()
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        for name, data in entries:
            archive.writestr(ROOT + name, data)
        archive.writestr(ROOT + "SHA256SUMS", manifest)
    return stream.getvalue()


class CustodyArchiveTests(unittest.TestCase):
    def test_wrong_custody_pin_is_denied_before_parsing(self):
        with self.assertRaisesRegex(ValueError, "ZIP digest mismatch"):
            archive_members(b"not a ZIP", "0" * 64)

    def test_internal_custody_manifest_must_match_all_members(self):
        files = [("artifact.pyz", b"retained bytes"), ("audit.json", b"{}")]
        raw = bundle(files)
        self.assertEqual(archive_members(raw, digest(raw)), dict(files))
        for manifest in (b"", f"{digest(b'other')}  artifact.pyz\n".encode()):
            with self.subTest(manifest=manifest):
                raw = bundle(files, manifest)
                with self.assertRaisesRegex(ValueError, "manifest mismatch"):
                    archive_members(raw, digest(raw))

    def test_traversal_and_duplicate_member_names_are_denied(self):
        for files in ([("../artifact.pyz", b"bytes")], [("a.json", b"{}"), ("a.json", b"{}")]):
            with self.subTest(files=files), catch_warnings():
                simplefilter("ignore", UserWarning)
                raw = bundle(files)
                with self.assertRaisesRegex(ValueError, "unsafe or duplicate"):
                    archive_members(raw, digest(raw))

    @unittest.skipUnless(os.getenv("WP001_CUSTODY_ZIP") and os.getenv("WP001_CUSTODY_PIN"),
                         "requires original WP001 custody ZIP and independent pin")
    def test_original_handoff_and_retained_evidence_substitution(self):
        pin = os.environ["WP001_CUSTODY_PIN"]
        raw = Path(os.environ["WP001_CUSTODY_ZIP"]).read_bytes()
        reviewed = verify(raw, pin)
        self.assertEqual((reviewed["local_integrity"], reviewed["operational_execution"],
                          reviewed["independent_acceptance"], reviewed["auth4"]),
                         ("VERIFIED", "NOT_VERIFIED", "PENDING", "NO-GO"))
        files = archive_members(raw, pin)
        for prefix, edit, message in (
            ("reproduction/review.json",
             lambda content: content.replace(b'NOT_PERFORMED', b'COMPLETE'),
             "review scope mismatch"),
            ("primary/.factory-inbox.sqlite3",
             lambda _: files["reproduction/.factory-inbox.sqlite3"],
             "durable ledger binding mismatch"),
        ):
            with self.subTest(prefix=prefix):
                tampered = bundle([(name, edit(content) if name == prefix else content)
                                   for name, content in files.items()])
                with self.assertRaisesRegex(ValueError, message):
                    verify(tampered, digest(tampered))
        duplicated = bundle([(name, files["primary/" + name.split("/", 1)[1]]
                              if name.startswith("reproduction/") else content)
                             for name, content in files.items()])
        with self.assertRaisesRegex(ValueError, "attempts are duplicated"):
            verify(duplicated, digest(duplicated))
