"""Reconstruct the retained Apple trees in a disposable Git index, without checkout."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory

BASE = "f85f7f828fcd92c184ea05f6fc22e2b98e5e02a3"
BASE_TREE = "c1d7bf4e4080a4275f6dbd9b08d119bf8f41278d"
APPLE = "e9f4dd5326dad6dda8bd15ebf1cde9dc71e03f48"
PROOF = "f77d770f5822f4e1db18a283757fecfb1f2d6723"


def reconstruct(archive, patch, prefix="", *, apple=APPLE, proof=PROOF):
    """Accept regular source files only; never materialize archive paths."""
    with TemporaryDirectory() as tmp:
        def git(*args, data=None):
            return subprocess.run(
                ["git", *args], cwd=tmp, input=data, stdout=subprocess.PIPE,
                env={"PATH": "/usr/bin:/bin", "HOME": tmp, "GIT_CONFIG_NOSYSTEM": "1"},
                check=True, timeout=60,
            ).stdout.strip()

        git("init", "--quiet", "--object-format=sha1")
        entries = {}
        size = 0
        with tarfile.open(archive, "r|") as source:
            for item in source:
                if item.isdir():
                    continue
                path = PurePosixPath(item.name)
                if (not item.isfile() or path.is_absolute() or ".." in path.parts
                        or ".git" in path.parts or not path.parts):
                    raise ValueError("unexpected archive member")
                name = path.relative_to(prefix).as_posix().encode()
                size += item.size
                if name in entries or size > 512 * 1024**2 or len(entries) >= 20000:
                    raise ValueError("duplicate member or archive exceeds review limits")
                blob = git("hash-object", "-w", "--stdin", data=source.extractfile(item).read())
                mode = b"100755" if item.mode & 0o100 else b"100644"
                entries[name] = mode + b" " + blob + b"\t" + name + b"\0"
        git("update-index", "-z", "--index-info", data=b"".join(entries.values()))
        if git("write-tree").decode() != apple:
            raise ValueError("Apple candidate tree mismatch")
        git("apply", "--cached", "-", data=patch.read_bytes())
        if git("write-tree").decode() != proof:
            raise ValueError("APPLE-PROOF-002 tree mismatch")
        names = git("ls-files", "-z").decode().split("\0")
        return {"apple_tree": apple, "proof_tree": proof,
                "project_and_workflow_files": [n for n in names if n.endswith(
                    ("project.pbxproj", "contents.xcworkspacedata", ".xcscheme", ".yml", ".yaml"))]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("patch", type=Path)
    parser.add_argument("--prefix", default="", help="common archive root, if present")
    args = parser.parse_args()
    tree = subprocess.check_output(["git", "rev-parse", BASE + "^{tree}"], text=True).strip()
    if tree != BASE_TREE:
        raise ValueError("historical Factory base mismatch")
    with TemporaryDirectory() as tmp:
        archive, patch = Path(tmp) / "candidate.tar", Path(tmp) / "proof.patch"
        shutil.copyfile(args.archive, archive)
        shutil.copyfile(args.patch, patch)
        report = reconstruct(archive, patch, args.prefix)
        for key, path in (("archive", archive), ("patch", patch)):
            with path.open("rb") as stream:
                report[key + "_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    print(json.dumps(dict(report, historical_commit=BASE, historical_tree=tree,
                          qualification="SOURCE_ONLY", native_execution=False), indent=2))


if __name__ == "__main__":
    main()
