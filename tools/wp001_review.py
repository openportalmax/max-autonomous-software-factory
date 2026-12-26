"""Read-only custody verification for the local WP001 rehearsal evidence."""

import argparse
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
import sqlite3
import stat
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from factory.runtime.acceptance import reconcile
from factory.runtime.bemax_interop import Submission
from factory.runtime.local import DELIVERY_SUPPORT
from factory.runtime.scaffolds import PROGRAMS
from factory.runtime.sim_distribution import strict_json

ROOT = "WP001-integrated/"
CLASSIFICATION = "LOCAL_REHEARSAL_SYNTHETIC_CONTROL_PLANE"
MAX_BYTES = 16 * 1024 * 1024
HEX = re.compile(r"[0-9a-f]{64}")
JOB = re.compile(r"synthetic-[a-f0-9]{32}")
ARTIFACT = PROGRAMS["queue-planner@1"].archive
JOB_FILES = {ARTIFACT, *DELIVERY_SUPPORT, "manifest.json", "acceptance.json", "audit.jsonl", "report.json"}


def digest(content):
    return sha256(content).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def archive_members(raw, pin):
    """Verify the independently supplied ZIP pin before parsing any member."""
    require(HEX.fullmatch(pin) and digest(raw) == pin, "custody ZIP digest mismatch")
    with ZipFile(BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(len(entries) <= 128 and sum(e.file_size for e in entries) <= MAX_BYTES,
                "custody ZIP exceeds review limits")
        files = {}
        for entry in entries:
            name = entry.filename
            require(name.startswith(ROOT) and not entry.is_dir() and "\\" not in name,
                    "invalid custody ZIP member")
            relative = name.removeprefix(ROOT)
            parts = PurePosixPath(relative).parts
            require(relative and relative == "/".join(parts) and not set(parts) & {".", "..", "/"}
                    and relative not in files and not stat.S_ISLNK(entry.external_attr >> 16),
                    "unsafe or duplicate custody ZIP member")
            files[relative] = archive.read(entry)
    checksums = {}
    for line in files.pop("SHA256SUMS").decode("utf-8").splitlines():
        expected, separator, name = line.partition("  ")
        require(separator and HEX.fullmatch(expected) and name not in checksums, "invalid custody manifest")
        checksums[name] = expected
    require(files.keys() == checksums.keys()
            and all(digest(body) == checksums[name] for name, body in files.items()),
            "custody manifest mismatch")
    return files


def ledger(raw, job, readback, request_pin):
    # Deserialize only the already pinned SQLite bytes, in memory with no file to update.
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(raw)
        db.execute("PRAGMA trusted_schema = OFF")
        db.execute("PRAGMA query_only = ON")
        require(db.execute("PRAGMA user_version").fetchone() == (1,), "unknown durable inbox schema")
        rows = db.execute(
            """SELECT job_id, submission, decision_id, state, report_sha256, audit_sha256
               FROM inbox_job"""
        ).fetchall()
        require(len(rows) == 1, "expected a single admitted job")
        actual_job, submission, decision, state, report_pin, audit_pin = rows[0]
        require((actual_job, decision, state, report_pin, audit_pin) ==
                (job, readback["submission_decision_id"], "completed",
                 readback["report"]["sha256"], readback["audit"]["sha256"]),
                "durable ledger binding mismatch")
        request = Submission.parse(strict_json(submission))
        require(request.fingerprint() == request_pin and request.request_id == readback["request_id"]
                and request.correlation_id == readback["correlation_id"]
                and request.scaffold == "queue-planner@1" and request.product_id == "queue-planner"
                and request.target == "local-python", "durable request binding mismatch")
        require(db.execute("SELECT job_id,state FROM inbox_event ORDER BY sequence").fetchall() ==
                [(job, state) for state in ("accepted", "running", "completed")],
                "durable transition history mismatch")


def attempt(files, prefix, source_pin):
    def read(name):
        return files[f"{prefix}/{name}"]

    admit, build, review = (strict_json(read(f"{phase}.json")) for phase in ("admit", "build", "review"))
    keys = ("job_id", "request_sha256", "source_archive_sha256", "source_file_inventory_sha256")
    job, request_pin, claimed_source, inventory = (admit[k] for k in keys)
    require(JOB.fullmatch(job) and HEX.fullmatch(request_pin) and HEX.fullmatch(inventory)
            and claimed_source == source_pin, "invalid attempt binding")
    require(all(doc["classification"] == CLASSIFICATION and all(doc[k] == admit[k] for k in keys)
                for doc in (admit, build, review)), "admit/build/review binding mismatch")

    ack, replay, readback = admit["ack"], build["replay"], build["readback"]
    require(all(x["job_id"] == job and x["accepted"] is True and x["gate_b_ext"] == "BLOCKED"
                and all(x[k] == ack[k] for k in ("request_id", "correlation_id", "submission_decision_id"))
                for x in (ack, replay, readback)), "inbox readback binding mismatch")
    require(ack["state"] == replay["state"] == "accepted" and ack["replayed"] is False
            and replay["replayed"] is True and readback["state"] == "completed"
            and readback["gate_b_sim"]["result"] == "GATE_B_SIM_BLOCKED", "unexpected execution state")
    ledger(read(".factory-inbox.sqlite3"), job, readback, request_pin)

    def observed_scope(event, action):
        scope = event["observation"]["scope"]
        return (event["action"] == action and event["outcome"] == "allow"
                and event["request"]["action"] == action and event["request"]["job_id"] == job
                and scope["job"] == job and scope["request_sha256"] == request_pin
                and scope["revision"] == "queue-planner@1"
                and event["observation"]["revocation"] == "CURRENT")

    submission = admit["governor_events"]
    starts = [event for event in build["governor_events"] if event["action"] == "start"]
    require(len(submission) == 1 and observed_scope(submission[0], "submit")
            and submission[0]["decision"] == ack["submission_decision_id"]
            and len(starts) == 1 and observed_scope(starts[0], "start")
            and starts[0]["decision"] != submission[0]["decision"],
            "missing exact-scope local authorization trace")

    payload = {name: read(f"{job}/{name}") for name in JOB_FILES}
    manifest = strict_json(payload["manifest.json"])
    acceptance = strict_json(payload["acceptance.json"])
    report = strict_json(payload["report.json"])
    require(manifest["job"] == acceptance["job"] == report["job"] == job
            and manifest["project"] == "queue-planner" and manifest["scaffold"] == "queue-planner@1"
            and manifest["target"] == "local-python" and acceptance["result"]["artifact"] == ARTIFACT
            and manifest["sha256"].keys() == {ARTIFACT, *DELIVERY_SUPPORT}
            and report["gate_b"] is False and report["operational_authorization_verified"] is False,
            "unexpected Factory evidence scope")
    for field, name in (("artifact", ARTIFACT), ("manifest", "manifest.json"),
                        ("report", "report.json"), ("audit", "audit.jsonl")):
        require(readback[field] == {"path": name, "sha256": digest(payload[name])},
                "readback digest mismatch")
    # Reuse Factory reconciliation with only these validated fixed paths, never extract the ZIP.
    with TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / "source").mkdir()
        for name, body in payload.items():
            (root / name).write_bytes(body)
        require(reconcile(root, job=job) == "COMPLETE", "Factory acceptance did not reconcile")

    artifact = digest(payload[ARTIFACT])
    expected = [(list(case.args), case.status, case.stdout) for case in PROGRAMS["queue-planner@1"].cases]
    require(review["artifact_sha256"] == artifact
            and review["local_evidence_readback"] == "COMPLETE"
            and review["independent_reviewer"] == "NOT_PERFORMED"
            and [(v["args"], v["exit_code"], v["stdout"].strip()) for v in review["executor_vectors"]] == expected,
            "recorded acceptance vectors or review scope mismatch")
    return {**{k: admit[k] for k in keys}, "artifact_sha256": artifact,
            "acceptance_sha256": digest(payload["acceptance.json"]),
            "transaction": acceptance["transaction"], "decision": ack["submission_decision_id"]}


def verify(raw, pin):
    files = archive_members(raw, pin)
    source_pin = digest(files["factory-source.tar.gz"])
    first, second = (attempt(files, name, source_pin) for name in ("primary", "reproduction"))
    distinct = ("transaction", "decision", "acceptance_sha256")
    require(all(first[k] != second[k] for k in distinct)
            and all(first[k] == second[k] for k in first.keys() - set(distinct)),
            "attempts are duplicated or not reproducible")
    return {"contract": "wp001-local-custody-review/v1", "custody_zip_sha256": pin,
            "classification": CLASSIFICATION, "local_integrity": "VERIFIED",
            "attempts": [first, second], "recorded_vectors_per_attempt": len(PROGRAMS["queue-planner@1"].cases),
            "operational_execution": "NOT_VERIFIED", "independent_acceptance": "PENDING", "auth4": "NO-GO"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_zip", type=Path)
    parser.add_argument("--sha256", required=True, help="ZIP digest obtained independently from the custodian")
    args = parser.parse_args()
    try:
        with args.evidence_zip.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "custody ZIP exceeds review limits")
        print(json.dumps(verify(raw, args.sha256), indent=2, sort_keys=True))
    except (ValueError, TypeError, OSError, KeyError, AttributeError, RuntimeError,
            BadZipFile, sqlite3.Error) as err:
        parser.exit(1, f"WP001 custody review failed: {err}\n")


if __name__ == "__main__":
    main()
