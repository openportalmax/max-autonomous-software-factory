"""Build evidence for the reviewed U05 Swift fixture on an approved hosted Mac."""

import argparse
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile

from factory.runtime.ios_archive import prepare
from factory.runtime.ios_project import PROJECT, SOURCES, project
from factory.runtime.local import digest


def commands(root, env):
    def run(*args, **kwargs):
        return subprocess.run(args, cwd=root, env=env, stdin=subprocess.DEVNULL,
                              check=True, text=True, timeout=300, **kwargs)
    return run


def inventory(app):
    if not app.is_dir() or app.is_symlink():
        raise ValueError("missing simulator app")
    files = {}
    for item in sorted(app.rglob("*")):
        if item.is_symlink() or item.name in {"embedded.mobileprovision", "_CodeSignature"}:
            raise ValueError("unexpected simulator signing material or link")
        if not item.is_dir():
            if not item.is_file():
                raise ValueError("unexpected app file type")
            files[item.relative_to(app).as_posix()] = digest(item)
    if not {"Fixture", "Info.plist", "Assets.car"} <= files.keys():
        raise ValueError("incomplete simulator app")
    return files


def build(root, output, pin, xcode_build, approval):
    if sys.platform != "darwin" or not all((pin, xcode_build, approval)):
        raise ValueError("approved hosted macOS runner and source/Xcode pins required")
    env = {"PATH": "/usr/bin:/bin", "HOME": str(output), "CFFIXED_USER_HOME": str(output),
           "TMPDIR": str(output), "LC_ALL": "C",
           "DEVELOPER_DIR": "/Applications/Xcode.app/Contents/Developer"}
    run = commands(root, env)

    def observe(*args):
        return run(*args, capture_output=True).stdout.strip()

    if not re.fullmatch(r"[a-f0-9]{40}", pin) or observe("/usr/bin/git", "rev-parse", "HEAD") != pin:
        raise ValueError("source commit pin mismatch")
    if observe("/usr/bin/git", "status", "--porcelain"):
        raise ValueError("requires a clean source checkout")
    output.mkdir(mode=0o700)
    xcode = observe("/usr/bin/xcodebuild", "-version")
    if not re.fullmatch(r"[A-Za-z0-9]+", xcode_build) or xcode.splitlines()[-1:] != [f"Build version {xcode_build}"]:
        raise ValueError("Xcode build pin mismatch")
    sdk = observe("/usr/bin/xcrun", "--sdk", "iphonesimulator", "--show-sdk-version")
    sdk_build = observe("/usr/bin/xcrun", "--sdk", "iphonesimulator", "--show-sdk-build-version")
    # Import the existing U05 fixture icon only; use the existing source/project and prepare adapter.
    from test_ios_production import CONFIG, icon
    fixture = output / "fixture"
    fixture.mkdir()
    prepare(fixture, {PROJECT: project("Fixture.swift"), "Fixture.swift": SOURCES["Fixture.swift"],
                      "icon.png": icon()}, "Fixture.swift", CONFIG)
    run = commands(fixture, env)
    listed = run("/usr/bin/xcodebuild", "-project", "Fixture.xcodeproj", "-list", "-json",
                 capture_output=True).stdout
    (output / "xcode-project.json").write_text(listed)
    if "Fixture" not in json.loads(listed)["project"]["schemes"]:
        raise ValueError("expected Fixture scheme unavailable")
    derived = output / "derived"
    result = output / "Fixture.xcresult"
    with (output / "xcodebuild.log").open("w") as log:
        run("/usr/bin/xcodebuild", "-project", "Fixture.xcodeproj", "-scheme", "Fixture",
            "-configuration", "Release", "-destination", "generic/platform=iOS Simulator",
            "-sdk", "iphonesimulator", "-derivedDataPath", str(derived), "-resultBundlePath", str(result),
            "-disableAutomaticPackageResolution", "-skipPackageUpdates", "-jobs", "2",
            "CODE_SIGNING_ALLOWED=NO", "CODE_SIGNING_REQUIRED=NO", "CODE_SIGN_IDENTITY=",
            f"PRODUCT_BUNDLE_IDENTIFIER={CONFIG['bundle']}", "build", stdout=log, stderr=subprocess.STDOUT)
    app = derived / "Build/Products/Release-iphonesimulator/Fixture.app"
    files = inventory(app)
    plist = plistlib.loads((app / "Info.plist").read_bytes())
    mach = run("/usr/bin/xcrun", "vtool", "-show-build", str(app / "Fixture"), capture_output=True).stdout
    if (plist.get("CFBundleSupportedPlatforms") != ["iPhoneSimulator"]
            or plist.get("CFBundleIdentifier") != CONFIG["bundle"]
            or set(re.findall(r"^\s*platform\s+(\S+)\s*$", mach, re.M)) != {"IOSSIMULATOR"}
            or not result.is_dir() or result.is_symlink() or not any(result.iterdir())):
        raise ValueError("simulator binary identity or result bundle missing")
    (output / "mach-o.txt").write_text(mach)
    archived = output / "simulator-evidence.tar.gz"
    with tarfile.open(archived, "x:gz") as package:
        package.add(app, arcname="Fixture.app")
        package.add(result, arcname=result.name)
    (output / "evidence.json").write_text(json.dumps({
        "source_commit": pin, "approval_reference": approval, "xcode": xcode,
        "simulator_sdk": sdk, "simulator_sdk_build": sdk_build,
        "macos": run("/usr/bin/sw_vers", capture_output=True).stdout.strip(),
        "runner": {key: os.getenv(key) for key in ("RUNNER_NAME", "RUNNER_OS", "RUNNER_ARCH",
                                                    "ImageOS", "ImageVersion", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT",
                                                    "WP_IOS_REPLICA")},
        "project": "Fixture.xcodeproj", "scheme": "Fixture", "app_sha256": files,
        "archive_sha256": digest(archived), "qualification": "SYNTHETIC_SIMULATOR_BUILD_ONLY",
    }, indent=2) + "\n")
    shutil.rmtree(derived)


def compare(first, second):
    keys = ("source_commit", "approval_reference", "xcode", "simulator_sdk", "simulator_sdk_build",
            "macos", "project", "scheme", "app_sha256", "qualification")
    if (any(first[k] != second[k] for k in keys)
            or first["qualification"] != "SYNTHETIC_SIMULATOR_BUILD_ONLY"
            or not first["app_sha256"]
            or {first["runner"]["WP_IOS_REPLICA"], second["runner"]["WP_IOS_REPLICA"]} != {"first", "repeat"}
            or any(not first["runner"][k] or first["runner"][k] != second["runner"][k]
                   for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "RUNNER_ARCH", "ImageVersion"))):
        raise ValueError("app bytes or pinned build inputs differ; inspect both manifests")
    return {"app_reproducibility": "MATCH", **{k: first[k] for k in keys},
            "evidence_archive_sha256": [first["archive_sha256"], second["archive_sha256"]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build").add_argument("output", type=Path)
    comp = sub.add_parser("compare")
    comp.add_argument("first", type=Path)
    comp.add_argument("second", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        build(Path.cwd(), args.output.resolve(), os.getenv("WP_IOS_SOURCE_COMMIT"),
              os.getenv("WP_IOS_XCODE_BUILD"), os.getenv("WP_IOS_APPROVAL_REF"))
    else:
        print(json.dumps(compare(json.loads(args.first.read_text()), json.loads(args.second.read_text())), indent=2))


if __name__ == "__main__":
    main()
