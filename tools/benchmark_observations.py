"""Linux local measurements, supplemental to the existing benchmark pilot."""

import argparse
import ast
from datetime import datetime, timezone
from hashlib import sha256
import json
from math import ceil
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from time import perf_counter_ns

from factory.runtime.local import build_archive, digest
from factory.runtime.scaffolds import PROGRAMS
from tools import benchmark_parity

ROOT = Path(__file__).resolve().parents[1]
TIME = "/usr/bin/time"


def now():
    return datetime.now(timezone.utc).isoformat()


def complexity(source):
    """Count explicit branches at each function's lexical scope, including boolean joins."""
    tree = ast.parse(source)
    functions = {}
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            imports.add("." * node.level + (node.module or ""))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            count = 0
            pending = list(node.body)
            while pending:
                item = pending.pop()
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                    continue
                if isinstance(item, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp,
                                     ast.ExceptHandler, ast.match_case)):
                    count += 1
                elif isinstance(item, ast.BoolOp):
                    count += len(item.values) - 1
                elif isinstance(item, ast.comprehension):
                    count += 1 + len(item.ifs)
                pending.extend(ast.iter_child_nodes(item))
            functions[f"{node.name}:{node.lineno}"] = count
    return {"source_sha256": sha256(source).hexdigest(), "decisions": functions,
            "direct_imports": sorted(imports), "fan_out": len(imports)}


def sample(command, work):
    usage = work / "usage"
    argv = [TIME, "-f", "%U %S %M", "-o", str(usage), *command]
    start = perf_counter_ns()
    result = subprocess.run(argv, cwd=work, env={"LC_ALL": "C"}, capture_output=True,
                            check=True, timeout=30)
    elapsed = perf_counter_ns() - start
    user, system, rss = usage.read_text().split()
    return {"elapsed_ns": elapsed, "user_s": float(user), "system_s": float(system),
            "max_rss_kib": int(rss), "cpu_core_equivalents": (float(user) + float(system)) * 1e9 / elapsed,
            "stdout_sha256": sha256(result.stdout).hexdigest()}


def measure(command, work, samples, artifact):
    start = now()
    observations = []
    for _ in range(samples):
        observation = sample(command, work)
        observation["artifact_sha256"] = digest(artifact)
        observations.append(observation)
    end = now()
    durations = sorted(row["elapsed_ns"] for row in observations)
    return {"command": command, "start": start, "end": end, "samples": observations,
            "nearest_rank_p95_ns": durations[ceil(.95 * samples) - 1],
            "operations_per_second": samples * 1e9 / sum(durations)}


def run(output, samples):
    if samples < 1:
        raise ValueError("positive sample count required")
    output.mkdir(parents=True, exist_ok=False)
    program = PROGRAMS["scene-sim@1"]
    config = benchmark_parity.REGISTER
    script = Path(__file__).resolve()
    report = {
        "profile": "benchmark-observations/v1", "policy": "UNAPPROVED_LOCAL_MEASUREMENTS",
        "register_sha256": digest(config), "analyzer_sha256": digest(script),
        "python": sys.version, "platform": platform.platform(), "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "time": subprocess.check_output([TIME, "--version"], text=True).splitlines()[0],
        "time_sha256": digest(Path(TIME)), "python_sha256": digest(Path(sys.executable)),
        "complexity": {
            "factory_runtime": complexity((ROOT / "src/factory/runtime/local.py").read_bytes()),
            "scene_program": complexity(program.source.encode()),
        },
        "samples_per_workload": samples, "concurrency": 1,
    }
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        source = work / "source"
        source.mkdir()
        (source / "__main__.py").write_text(program.source, encoding="utf-8")
        (source / "about.txt").write_text(program.asset, encoding="utf-8")
        artifact = work / program.archive
        build_archive(source, artifact)
        expected = digest(artifact)
        build = [sys.executable, "-I", "-c",
                 f"import sys; sys.path.insert(0, {str(ROOT / 'src')!r}); "
                 "from factory.runtime.local import build_archive; from pathlib import Path; "
                 f"build_archive(Path('source'), Path({program.archive!r}))"]
        report["factory_build"] = measure(build, work, samples, artifact)
        if any(row["artifact_sha256"] != expected for row in report["factory_build"]["samples"]):
            raise ValueError("non-reproducible build")
        simulate = [sys.executable, "-I", program.archive, "simulate", "120"]
        report["scene_cli"] = measure(simulate, work, samples, artifact)
        if len({row["stdout_sha256"] for row in report["scene_cli"]["samples"]}) != 1:
            raise ValueError("non-deterministic simulation")
    (output / "observations.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--samples", type=int, default=20)
    args = parser.parse_args()
    run(args.output, args.samples)
