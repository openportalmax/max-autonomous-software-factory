#!/bin/bash
# Build and exercise the checked-in Release simulator scheme on an approved Mac.
set -euo pipefail
# A reference string and CI environment approval cannot authenticate a grant.
# Replace this guard only when the trusted provider and revocation binding
# are implemented, reviewed and checked immediately before execution.
echo "BLOCKED: MAX-GOVERNOR authentication and revocation verification are not configured." >&2
exit 1

cd "$(dirname "$0")/.."
[[ $# == 1 && "$1" == /* && ! -e "$1" ]] || { echo "Provide a fresh absolute evidence directory" >&2; exit 2; }
out="$1"
for key in APPROVED_COMMIT APPROVED_TREE APPROVED_XCODE_BUILD IOS_SIM_RUNTIME IOS_SIM_DEVICE GOVERNOR_EXECUTION_REF; do
    [[ -n "${!key:-}" ]] || { echo "Missing $key" >&2; exit 2; }
done
command -v xcodebuild >/dev/null
[[ "$(git rev-parse HEAD)" == "$APPROVED_COMMIT" &&
   "$(git rev-parse HEAD^{tree})" == "$APPROVED_TREE" &&
   -z "$(git status --porcelain)" ]] || { echo "The clean checkout must match the approved commit and tree" >&2; exit 2; }
xcode="$(xcodebuild -version)"
[[ "${xcode##*$'\n'}" == "Build version $APPROVED_XCODE_BUILD" ]] || { echo "Xcode build pin mismatch" >&2; exit 2; }
mkdir "$out"
work="$(mktemp -d)"
device=""
cleanup() {
    if [[ -n "$device" ]]; then
        xcrun simctl shutdown "$device" >/dev/null 2>&1 || :
        xcrun simctl delete "$device" >/dev/null 2>&1 || :
    fi
    rm -rf "$work"
}
trap cleanup EXIT
export APPROVED_COMMIT APPROVED_TREE APPROVED_XCODE_BUILD IOS_SIM_RUNTIME IOS_SIM_DEVICE GOVERNOR_EXECUTION_REF
export XCODE_REPORT="$xcode"
export IOS_SDK="$(xcrun --sdk iphonesimulator --show-sdk-version)"
export IOS_SDK_BUILD="$(xcrun --sdk iphonesimulator --show-sdk-build-version)"
export MACOS_REPORT="$(sw_vers)"
export ARCH_REPORT="$(uname -m)"
python3 - "$out/environment.json" <<'PY'
import json, os, sys
required = ("APPROVED_COMMIT", "APPROVED_TREE", "XCODE_REPORT", "IOS_SDK", "IOS_SDK_BUILD",
            "MACOS_REPORT", "ARCH_REPORT", "IOS_SIM_RUNTIME", "IOS_SIM_DEVICE")
context = ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "QUEUE_REPLICA", "ImageVersion", "RUNNER_NAME",
           "GOVERNOR_EXECUTION_REF")
with open(sys.argv[1], "w") as f:
    json.dump({"configuration": "Release", "target": "iOS Simulator", "enable_testability": True,
               "inputs": {k: os.environ[k] for k in required},
               "context": {k: os.getenv(k) for k in context}}, f, indent=2)
PY
xcodebuild -list -json -project QueuePlanner.xcodeproj > "$out/project.json" 2> "$out/project.log"
python3 - "$out/project.json" <<'PY'
import json, sys
with open(sys.argv[1]) as src:
    project = json.load(src)["project"]
assert set(project["targets"]) == {"QueuePlanner", "QueuePlannerTests", "QueuePlannerUITests"}
assert "QueuePlanner" in project["schemes"] and "Release" in project["configurations"]
PY
xcrun simctl list runtimes -j > "$out/simulator-runtimes.json"
device="$(xcrun simctl create "QueuePlanner-${QUEUE_REPLICA:-local}" "$IOS_SIM_DEVICE" "$IOS_SIM_RUNTIME"     2> "$out/simulator-create.log")"
printf '%s\n' "$device" > "$out/device-id.txt"
xcrun simctl boot "$device" > "$out/simulator-boot.log" 2>&1
xcrun simctl bootstatus "$device" -b >> "$out/simulator-boot.log" 2>&1
args=(-project QueuePlanner.xcodeproj -scheme QueuePlanner -configuration Release -sdk iphonesimulator
      -destination "id=$device" -derivedDataPath "$work/derived" -jobs 2
      CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO ENABLE_TESTABILITY=YES)
xcodebuild "${args[@]}" -showBuildSettings -json > "$out/build-settings.json" 2> "$out/build-settings.log"
xcodebuild "${args[@]}" -resultBundlePath "$out/Build.xcresult" build > "$out/build.log" 2>&1
app="$work/derived/Build/Products/Release-iphonesimulator/QueuePlanner.app"
python3 Scripts/evidence.py inventory "$app" > "$out/app-inventory.json"
xcrun vtool -show-build "$app/QueuePlanner" > "$out/mach-o.txt"
grep -Eq 'platform[[:space:]]+IOSSIMULATOR' "$out/mach-o.txt"
ditto "$app" "$out/QueuePlanner.app"
xcrun simctl install "$device" "$app" > "$out/simulator-install.log" 2>&1
xcrun simctl launch "$device" org.openportalmax.queueplanner.reconstructed > "$out/simulator-launch.log" 2>&1
xcrun simctl terminate "$device" org.openportalmax.queueplanner.reconstructed
xcodebuild "${args[@]}" -parallel-testing-enabled NO -resultBundlePath "$out/Test.xcresult" test     > "$out/test.log" 2>&1
# Archive preserves executable bits and empty directories through Actions storage.
COPYFILE_DISABLE=1 tar -C "$out" -czf "$out/NativeProducts.tar.gz" QueuePlanner.app Build.xcresult Test.xcresult
(cd "$out" && shasum -a 256 NativeProducts.tar.gz app-inventory.json environment.json     project.json build-settings.json mach-o.txt build.log test.log simulator-*.log     simulator-runtimes.json device-id.txt > SHA256SUMS)
