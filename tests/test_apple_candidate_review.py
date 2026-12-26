import subprocess
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.apple_candidate_review import reconstruct


class CandidateReviewTests(unittest.TestCase):
    def test_reconstruct_and_reject_source_or_proof_substitution(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root).strip()

            git("init", "--quiet", "--object-format=sha1")
            source = root / "source"
            source.write_text("original\n")
            source.chmod(0o755)
            git("add", "source")
            apple = git("write-tree").decode()
            archive = root / "candidate.tar"
            with tarfile.open(archive, "w") as tar:
                tar.add(source, "snapshot/source")
            (root / "proof").write_text("additional\n")
            git("add", "proof")
            proof = git("write-tree").decode()
            patch = root / "proof.patch"
            patch.write_bytes(git("diff", "--cached", apple) + b"\n")
            args = archive, patch, "snapshot"
            self.assertEqual(reconstruct(*args, apple=apple, proof=proof)["proof_tree"], proof)
            with self.assertRaisesRegex(ValueError, "candidate tree mismatch"):
                reconstruct(*args, apple=proof, proof=proof)
            with self.assertRaisesRegex(ValueError, "PROOF-002 tree mismatch"):
                reconstruct(*args, apple=apple, proof=apple)

    def test_reject_link_without_extraction(self):
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "candidate.tar"
            with tarfile.open(archive, "w") as tar:
                item = tarfile.TarInfo("link")
                item.type = tarfile.SYMTYPE
                item.linkname = "../other"
                tar.addfile(item)
            with self.assertRaisesRegex(ValueError, "unexpected archive member"):
                reconstruct(archive, Path(tmp) / "absent")
