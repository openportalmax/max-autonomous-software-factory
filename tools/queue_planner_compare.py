"""Compare two extracted unsigned Queue Planner simulator bundles offline."""

import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import stat


def inventory(app):
    if not app.is_dir() or app.is_symlink():
        raise ValueError("missing or linked app")
    files = {}
    for item in sorted(app.rglob("*")):
        if item.is_symlink() or item.name in {"embedded.mobileprovision", "_CodeSignature"}:
            raise ValueError("unexpected link or signing material")
        if item.is_dir():
            continue
        if not item.is_file():
            raise ValueError("unexpected app file type")
        raw = item.read_bytes()
        canonical = raw
        if item.suffix == ".plist":
            canonical = plistlib.dumps(plistlib.loads(raw), fmt=plistlib.FMT_BINARY, sort_keys=True)
        files[item.relative_to(app).as_posix()] = {
            "mode": stat.S_IMODE(item.stat().st_mode),
            "raw": hashlib.sha256(raw).hexdigest(),
            "normalized": hashlib.sha256(canonical).hexdigest(),
        }
    info = plistlib.loads((app / "Info.plist").read_bytes())
    executable = info.get("CFBundleExecutable")
    if (info.get("CFBundleIdentifier") != "org.example.queueplanner"
            or info.get("CFBundleSupportedPlatforms") != ["iPhoneSimulator"]
            or not isinstance(executable, str) or "/" in executable or executable not in files
            or not files[executable]["mode"] & 0o111 or not (app / executable).stat().st_size):
        raise ValueError("unexpected T1 simulator identity or missing executable")
    return files


def compare(first, repeat):
    if first.samefile(repeat):
        raise ValueError("two separate bundle paths required")
    a, b = inventory(first), inventory(repeat)

    def differences(key):
        return [name for name in sorted(a.keys() | b.keys())
                if name not in a or name not in b or a[name]["mode"] != b[name]["mode"]
                or a[name][key] != b[name][key]]

    return {"first": a, "repeat": b, "raw_differences": differences("raw"),
            "normalized_differences": differences("normalized"),
            "method": "Relative file paths, modes and SHA-256; normalized comparison serializes "
                      "plists as sorted binary plists. No keys removed. All other bytes exact. "
                      "Directory metadata, ownership, timestamps and archive wrappers excluded.",
            "scope": "CONTENT_ONLY; verify source, configuration and independent run provenance separately"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("repeat", type=Path)
    args = parser.parse_args()
    report = compare(args.first, args.repeat)
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report["normalized_differences"])))
