"""Inventory and compare two unsigned Release iOS Simulator builds."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import stat
import sys
import tarfile
from tempfile import TemporaryDirectory


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def inventory(app):
    if app.is_symlink() or not app.is_dir():
        raise ValueError("app directory required")
    files = {}
    for path in sorted(app.rglob("*")):
        if path.is_symlink() or path.name in {"_CodeSignature", "embedded.mobileprovision"}:
            raise ValueError(f"linked or signed artifact: {path.name}")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("regular files required")
        raw = digest(path)
        normalized = raw
        if path.suffix == ".plist":
            value = plistlib.loads(path.read_bytes())
            normalized = hashlib.sha256(plistlib.dumps(value, fmt=plistlib.FMT_BINARY, sort_keys=True)).hexdigest()
        files[str(path.relative_to(app))] = {"raw": raw, "normalized": normalized,
                                              "mode": stat.S_IMODE(path.stat().st_mode)}
    info = plistlib.loads((app / "Info.plist").read_bytes())
    if (info.get("CFBundleIdentifier") != "org.openportalmax.queueplanner.reconstructed"
            or info.get("CFBundleExecutable") != "QueuePlanner"
            or info.get("CFBundleSupportedPlatforms") != ["iPhoneSimulator"]
            or not files.get("QueuePlanner", {}).get("mode", 0) & 0o111):
        raise ValueError("unexpected simulator app identity")
    return files


def read_attempt(path):
    checked = set()
    for line in (path / "SHA256SUMS").read_text().splitlines():
        hashed, name = line.split("  ", 1)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name) or name in checked:
            raise ValueError("invalid checksum manifest")
        if digest(path / name) != hashed:
            raise ValueError(f"checksum mismatch: {name}")
        checked.add(name)
    for required in ("NativeProducts.tar.gz", "environment.json", "app-inventory.json",
                     "build.log", "test.log", "simulator-install.log", "simulator-launch.log", "mach-o.txt"):
        if required not in checked:
            raise ValueError(f"missing evidence: {required}")
    with TemporaryDirectory() as tmp, tarfile.open(path / "NativeProducts.tar.gz", "r:gz") as archive:
        seen = set()
        for member in archive:
            parts = Path(member.name).parts
            if (not parts or ".." in parts or parts in seen
                    or parts[0] not in {"QueuePlanner.app", "Build.xcresult", "Test.xcresult"}):
                raise ValueError("unexpected archive member")
            seen.add(parts)
            if not (member.isfile() or member.isdir()):
                raise ValueError("unexpected linked or special archive member")
            safe = tarfile.data_filter(member, tmp)
            archive.extract(safe.replace(mode=member.mode & 0o777), tmp, filter="fully_trusted")
        for name in ("Build.xcresult", "Test.xcresult"):
            if not (Path(tmp) / name / "Info.plist").is_file():
                raise ValueError(f"missing result bundle: {name}")
        files = inventory(Path(tmp) / "QueuePlanner.app")
        if files != json.loads((path / "app-inventory.json").read_text()):
            raise ValueError("app inventory does not match archived files")
    return json.loads((path / "environment.json").read_text()), files


def compare(first, repeat):
    if first.samefile(repeat):
        raise ValueError("separate attempt directories required")
    a, af = read_attempt(first)
    b, bf = read_attempt(repeat)
    for key in ("configuration", "target", "enable_testability", "inputs"):
        if a[key] != b[key]:
            raise ValueError(f"build input differs: {key}")
    if (a["configuration"] != "Release" or a["target"] != "iOS Simulator" or
            a["context"]["QUEUE_REPLICA"] != "first" or b["context"]["QUEUE_REPLICA"] != "repeat"):
        raise ValueError("expected two distinct Release simulator replicas")
    for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "ImageVersion"):
        if not a["context"][key] or a["context"][key] != b["context"][key]:
            raise ValueError(f"run or runner image mismatch: {key}")

    def differences(field):
        return [name for name in sorted(af.keys() | bf.keys())
                if name not in af or name not in bf or af[name]["mode"] != bf[name]["mode"]
                or af[name][field] != bf[name][field]]

    return {"inputs": a["inputs"], "attempts": [a["context"], b["context"]],
            "raw_differences": differences("raw"),
            "normalized_differences": differences("normalized"),
            "method": "File names, archived modes and SHA-256. Normalize plist encodings only, "
                      "by sorting keys and serializing to binary without dropping any values. "
                      "Exact bytes for all other files, including Mach-O. Excludes file timestamps, "
                      "directory metadata, archive wrappers, logs and result bundle contents."}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="op", required=True)
    sub.add_parser("inventory").add_argument("app", type=Path)
    pair = sub.add_parser("compare")
    pair.add_argument("first", type=Path)
    pair.add_argument("repeat", type=Path)
    args = cli.parse_args()
    result = inventory(args.app) if args.op == "inventory" else compare(args.first, args.repeat)
    print(json.dumps(result, indent=2))
    sys.exit(int(args.op == "compare" and bool(result["normalized_differences"])))
