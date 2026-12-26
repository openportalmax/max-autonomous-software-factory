"""Submit a pinned Queue Planner iOS source export to Factory planning only."""

import argparse
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from factory.runtime.execution_plan import discover
from factory.runtime.product_intake import register
from factory.runtime.sim_distribution import strict_json
from factory.runtime.source_snapshot import MAX_FILE, MAX_FILES, MAX_TOTAL

ROOT = "products/queue-planner/ios/"
PROJECT = "QueuePlanner.xcodeproj"
SCHEME = PROJECT + "/xcshareddata/xcschemes/QueuePlanner.xcscheme"
PRODUCT = "T1-MICRO-QUEUE-PLANNER"
SOURCE = "MAX-FACTORY-C10-SWIFTUI-RECONSTRUCTION-001"
INTAKE_ID = PRODUCT + "-IOS-PATH-B"
STANDALONE = ("PRODUCT-MANIFEST.json", "Package.swift")
SOURCE_DIRS = ("Config/", "QueuePlanner/", "QueuePlannerTests/", "QueuePlannerUITests/", PROJECT + "/")
REQUIRED = {
    "PRODUCT-MANIFEST.json", PROJECT + "/project.pbxproj", SCHEME,
    "Config/Shared.xcconfig", "Config/Debug.xcconfig", "Config/Release.xcconfig",
    "QueuePlanner/App/QueuePlannerApp.swift", "QueuePlanner/Resources/PrivacyInfo.xcprivacy",
}


def plan(repo: Path, store: Path, commit: str, owner: str, rights_reference: str):
    """Pin the full commit and inventory its native project without importing tools."""
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("a full Git commit SHA is required")
    if store.resolve().is_relative_to(repo.resolve()) or repo.resolve().is_relative_to(store.resolve()):
        raise ValueError("record store must be separate from the checkout")
    if rights_reference == "fixture-only":
        raise ValueError("a product rights reference is required; this is not the U05 fixture")

    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", "-C", str(repo), *args], timeout=30)

    if git("cat-file", "-t", commit).strip() != b"commit":
        raise ValueError("source revision is not a commit")
    tree = git("rev-parse", commit + "^{tree}").decode().strip()
    listing = git("ls-tree", "-rz", commit, "--", *(ROOT + path for path in (*SOURCE_DIRS, *STANDALONE)))
    if listing.count(b"\0") > MAX_FILES:
        raise ValueError("project exceeds intake file count")
    files = {}
    total = 0
    for entry in listing.split(b"\0")[:-1]:
        metadata, filename = entry.split(b"\t", 1)
        mode, kind, oid = metadata.decode().split()
        name = filename.decode().removeprefix(ROOT)
        if mode != "100644" or kind != "blob":
            raise ValueError(f"expected non-executable source file: {name}")
        size = int(git("cat-file", "-s", oid))
        total += size
        if size > MAX_FILE or total > MAX_TOTAL:
            raise ValueError("project exceeds intake byte limits")
        files[name] = git("cat-file", "blob", oid)
    if REQUIRED - files.keys():
        raise ValueError("incomplete committed Queue Planner project")
    manifest = strict_json(files["PRODUCT-MANIFEST.json"])
    expected = {
        "schema_version": "1.0", "product_id": PRODUCT, "source_identity": SOURCE,
        "platform": "ios", "xcode_project": PROJECT, "scheme": "QueuePlanner",
        "configuration": "Release", "target": "ios-simulator",
    }
    if (not isinstance(manifest, dict) or any(manifest.get(k) != v for k, v in expected.items())
            or manifest.get("release_authorized") is not False):
        raise ValueError("unexpected Queue Planner product descriptor or release policy")
    version = re.findall(rb"(?m)^MARKETING_VERSION = ([0-9.]+)$", files["Config/Shared.xcconfig"])
    if len(version) != 1:
        raise ValueError("missing or ambiguous Xcode marketing version")

    request = {
        "contract": "product-intake/v1", "product_id": INTAKE_ID, "project_id": SOURCE,
        "product_name": "T1 Micro Queue Planner (iOS Path B)", "product_type": "micro-app",
        "product_version": version[0].decode(), "source_revision": commit,
        "owner": owner, "rights_reference": rights_reference, "tier": "micro",
        "repository": "openportalmax/max-games-app-factory",
        # U01 has no simulator target. This is a prospective device planning
        # entry, never a dispatch, signing, listing or submission request.
        "targets": ["ios-app-store"], "platforms": ["iOS"], "engine": ["ios"],
        "runtime": ["SwiftUI and Foundation"], "storage": ["local JSON with previous snapshot"],
        "build_requirements": ["Xcode; simulator first; device work requires a separately qualified adapter"],
        "scope": ["planning only; signing, device export and external distribution excluded"],
    }
    with TemporaryDirectory() as temp:
        export = Path(temp) / "source.zip"
        with ZipFile(export, "w") as archive:
            for name, raw in sorted(files.items()):
                archive.writestr(name, raw)
        intake = register(store, export, request)
        discovery = discover(store, INTAKE_ID, intake["audit_sha256"], export)
    return {
        "status": "PLANNING_ONLY",
        "parent_product": PRODUCT,
        "source_identity": SOURCE, "source_commit": commit, "source_tree": tree,
        "project_inventory_sha256": intake["plan"]["intake"]["source_sha256"],
        "intake_checkpoint": intake["audit_sha256"], "production_plan_sha256": intake["plan_sha256"],
        "execution_plan": discovery,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repo", type=Path)
    cli.add_argument("store", type=Path)
    cli.add_argument("commit", help="approved full source commit (not a branch or tree)")
    cli.add_argument("--owner", required=True)
    cli.add_argument("--rights-reference", required=True)
    args = cli.parse_args()
    try:
        result = plan(args.repo, args.store, args.commit, args.owner, args.rights_reference)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        cli.exit(1, str(exc) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
