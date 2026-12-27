"""Generate an offline parity pilot using the established local five-tier qualifier."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools import five_tier_qualification as five_tier

REGISTER = Path(__file__).resolve().parents[1] / "config" / "benchmark-parity.json"
SCHEMA = "max-benchmark-parity-register/v1"
PROFILE = "MAX-BENCHMARK-PARITY-WP001-R1/local-fixture"
FIELDS = {"id", "area", "owner", "infrastructure", "product", "criterion", "source",
          "evidence", "remediation"}


def load_register(path):
    raw = path.read_bytes()
    register = json.loads(raw)
    if (register.get("schema"), register.get("profile"), register.get("policy_state")) != (
        SCHEMA, PROFILE, "PROPOSED_INTERNAL"
    ):
        raise ValueError("unsupported benchmark register profile")
    rows = register["benchmarks"]
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or set(row) != FIELDS
        or not all(isinstance(value, str) and value.strip() for value in row.values())
        for row in rows
    ):
        raise ValueError("incomplete benchmark register")
    ids = [row["id"] for row in rows]
    if sorted(ids) != [f"BP-{index:02d}" for index in range(1, 10)]:
        raise ValueError("missing, unknown or duplicate benchmark ID")
    return register, sha256(raw).hexdigest()


def fixture_assessments(qualification):
    """Consume fresh results from qualify(), which verifies manifests and job custody."""
    tiers = qualification["tiers"]
    if (len(tiers) != len(five_tier.PRODUCTS)
            or {row["scaffold"] for row in tiers} != five_tier.PRODUCTS.keys()):
        raise ValueError("incomplete or duplicate five-tier run")
    rows = []
    for tier in sorted(tiers, key=lambda row: row["scaffold"]):
        requirements = tier["requirements"]
        if (tier["target"] != "local-python" or tier["gate_a"] is not True
                or tier["gate_b"] is not False or tier["job_id"] == tier["rebuild_job_id"]):
            raise ValueError("unexpected fixture scope")
        manifests = requirements["Reliability"]["evidence"]
        if len(manifests) != 2:
            raise ValueError("two fixture manifest references required")
        matched = all(requirements[name]["result"] == "PASS" for name in ("Reliability", "Packaging"))
        rows.append({
            "scaffold": tier["scaffold"],
            "product": tier["product"],
            "target": tier["target"],
            "jobs": [tier["job_id"], tier["rebuild_job_id"]],
            "manifests": manifests,
            "product_result": "FIXTURE_CRITERION_MET" if matched else "FIXTURE_CRITERION_NOT_MET",
            "local_process_elapsed_ns": tier["process_elapsed_ns"],
        })
    return rows


def run(output, *, register_path=REGISTER):
    register, register_digest = load_register(register_path)
    output.mkdir(parents=True, exist_ok=False)
    qualification = five_tier.qualify(output / "five-tier")
    pairs = fixture_assessments(qualification)
    passed = sum(pair["product_result"] == "FIXTURE_CRITERION_MET" for pair in pairs)
    reference = output / "five-tier" / "qualification.json"
    report = {
        "schema": "max-benchmark-parity-report/v1",
        "profile": register["profile"],
        "register_sha256": register_digest,
        "policy_state": register["policy_state"],
        "scope": "Synthetic local Python manufacturing only; infrastructure and products share the same job-pair evidence.",
        "observed_at": qualification["tiers"][0]["observed_at"],
        "environment": qualification["tiers"][0]["environment"],
        "qualification_evidence": {
            "path": reference.relative_to(output).as_posix(),
            "sha256": sha256(reference.read_bytes()).hexdigest(),
        },
        "results": [{
            "id": row["id"],
            "infrastructure_result": (
                "FIXTURE_CRITERION_MET" if passed == len(pairs) else "FIXTURE_CRITERION_NOT_MET"
            ) if row["id"] == "BP-01" else "UNVERIFIED",
            "product_result": (
                "FIXTURE_CRITERION_MET" if passed == len(pairs) else "FIXTURE_CRITERION_NOT_MET"
            ) if row["id"] == "BP-01" else "UNVERIFIED",
            "remediation": row["remediation"],
        } for row in register["benchmarks"]],
        "fixture_evidence_root": "five-tier",
        "fixture_pairs": pairs,
        "pair_count": {"matched": passed, "required": len(pairs)},
        "local_controls": qualification["failure_controls"],
        "parity_status": "NOT_ESTABLISHED",
        "independent_assessment": "NOT_PERFORMED",
    }
    (output / "benchmark-parity.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for the report and its evidence")
    args = parser.parse_args()
    report = run(args.output)
    print(f"{args.output / 'benchmark-parity.json'}: {report['parity_status']}")


if __name__ == "__main__":
    main()
