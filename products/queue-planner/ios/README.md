<!-- coderabbit-ai-generated:v1 -->

# T1 Micro Queue Planner · iOS

Path B, `MAX-FACTORY-C10-SWIFTUI-RECONSTRUCTION-001`. The new source lives under `products/queue-planner/ios` and uses the simulator bundle ID `org.openportalmax.queueplanner.reconstructed`. The historical Apple candidate and APPLE-PROOF-002 records remain unrecovered. The production Python planner, U05 adapter and Factory authorization interfaces are preserved.

## Product behavior

The original [T1 Python planner](../../../src/factory/runtime/tier_micro.py) specifies integer minutes, item estimates of 1–1440 minutes, a budget of 0–1440 minutes, priorities 1–5, optional exact label matching, and greedy selection by descending priority then ascending ID. These semantics are retained. The app adds titles and completion status (completed items are excluded from planning), editable display order, and local JSON persistence. Display order is saved independently of scheduling order. Remaining minutes are unallocated minutes **after selection**; over-budget demand is calculated before selection.

Saves validate the next snapshot, retain the previous valid state, atomically replace the file and verify readback. A corrupt or missing primary with a valid backup opens read-only until the user restores; restoration retains damaged bytes. If both files are unusable, writes stay disabled. There is no historical data import. Unknown schema versions are refused.

## Build and test

From this directory, run `swift test -j 1` (Swift 5.9+) for the portable Foundation logic. It covers the original Python acceptance vectors, validation, edits and order, and save, restart and recovery paths. It does not compile SwiftUI.

On an authorized Mac, open `QueuePlanner.xcodeproj`. Select the shared `QueuePlanner` scheme and an iOS Simulator. The project defines Debug/Release, the app, unit tests, and UI tests that launch, reject an empty title, edit, reorder and verify order after termination and relaunch. The XCTest Release build enables testability while keeping optimization. Running the project directly from Xcode is a development action; manufacturing requires the applicable Factory authorization.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:eec573dd1d4f0e75a02f1a0e4b0c75c96a7ce0598a58f8e608158d859b9e6760 -->

## Factory intake and planning

`PRODUCT-MANIFEST.json` is the product descriptor. From the Factory root, prepare a planning record for the exact committed Path B sources:

```bash
PYTHONPATH=src python3 -m tools.queue_planner_intake \
    . "$FACTORY_LOCAL_RECORD_STORE" "$APPROVED_COMMIT" \
    --owner "$PRODUCT_OWNER" --rights-reference "$PRODUCT_RIGHTS_REFERENCE"
```

Use a record store outside the checkout. Supply an actual owner and rights reference. The tool reads the specified commit rather than uncommitted files, projects the Xcode sources and build metadata without scripts, and registers them as `T1-MICRO-QUEUE-PLANNER-IOS-PATH-B` via `product-intake/v1`. It reports the full Git commit and tree, a separate digest of the project inventory, the intake checkpoint, and the existing discovery result.

Factory intake has no simulator destination. The prospective `ios-app-store` entry is for planning; it confers no build, signing, submission, or release authority. The current catalog supplies no compatible device recipe. U05 is explicitly a synthetic archive adapter, so this product does not use it. Actual simulator evidence is collected separately through the hosted workflow. A governed device adapter and qualification remain separate gates.

Schema version 1 is the first native storage format. There is no authorized historical import or migration to run. A future migration must explicitly recognize its input version and preserve the old file before changing formats. The view model saves and verifies each accepted edit before publishing it to the UI, so completed operations do not wait for an app background or termination callback.

<!-- /coderabbit-ai-generated:v1 -->

## Hosted simulator evidence

[Workflow](../../../.github/workflows/queue-planner-ios.yml): manual dispatch, read-only repository access, two macOS jobs, no signing or upload to a release service. Before registering or dispatching, the authorized maintainer must enable a protected `queue-planner-ios-evidence` environment on the approved execution repository with branch restrictions and independent reviewers. <!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:f93afca5882132608516be6e738317fd52ed12330b32814bf76f0cc6bbd28cf5 -->

The workflow has a failing authorization job that prevents the macOS jobs from starting. The build script also refuses execution. A trusted MAX-GOVERNOR provider and revocation binding must be implemented and reviewed before those guards can be replaced with actual grant verification. Reviewers must verify issuer, job, product, simulator target, scope, expiry, revocation and resource authorization for each attempt. A populated reference or environment approval is not a grant. Do not store secrets as variables.

<!-- /coderabbit-ai-generated:v1 -->

| Protected variable | Expected value |
|---|---|
| `QUEUE_IOS_APPROVED_COMMIT` | Approved full source commit |
| `QUEUE_IOS_APPROVED_TREE` | Git tree from the approved commit |
| `QUEUE_IOS_APPROVED_XCODE_BUILD` | Exact build from the runner’s default `xcodebuild -version` |
| `QUEUE_IOS_SIM_RUNTIME` | Approved installed runtime ID from `xcrun simctl list runtimes` |
| `QUEUE_IOS_SIM_DEVICE` | Approved device type ID from `xcrun simctl list devicetypes` |
| `QUEUE_IOS_GOVERNOR_EXECUTION_REF` | Nonsecret reference to the verified authorization for both attempts |

Each job inspects Xcode project/target/scheme, compiles Release, verifies simulator bundle identity and Mach-O platform, installs and launches on a fresh simulator, runs tests, and packages the built app and result bundles. Record the Git commit, Git tree, Xcode/SDK versions, runtime and device, simulator logs, checksums and separate job identities. The compare job verifies archive checksums then compares relative file paths, file modes, raw SHA-256 and normalized SHA-256. It normalizes only plist serialization while retaining every value. Mach-O and all other payload bytes must still match. It excludes archived timestamps, directory metadata and wrappers. Results and logs are retained for separate review. A mismatch blocks a reproducibility claim.

Independent qualification requires review of the actual run, both protected admissions, evidence manifests, test results, and comparison. Simulator qualification does not establish signing, IPA export, device qualification, or release authority. **AUTH-4: NO-GO.**

References: [GitHub workflow syntax and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) · [Apple simulator operation](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices).
