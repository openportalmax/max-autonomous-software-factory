"""Qualify restart, exclusive dispatch and evidence checks with synthetic authority."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

from factory.core.models import JobId
from factory.runtime.durable_inbox import DurableFactoryInbox
from factory.runtime.local import LocalFactory
from tools.bemax_factory_fixture import JOB, PEER, SyntheticProvider, SyntheticResolver, prepared


class DurableInboxTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.provider = SyntheticProvider(self.root)
        self.proposal = prepared()
        self.resolver = SyntheticResolver(self.provider)
        self.inbox = self.reopen()

    def reopen(self):
        return DurableFactoryInbox(self.root, self.resolver)

    def result(self):
        return self.reopen().read(PEER, JOB, self.proposal["correlation_id"], result=True)

    def test_restart_keeps_admission_and_verified_result_without_rebuild(self):
        ack = self.inbox.submit(PEER, self.proposal)
        self.assertTrue(ack["accepted"])
        resumed = self.reopen()
        self.assertTrue(resumed.submit(PEER, self.proposal)["replayed"])
        resumed.run_next()
        result = self.result()
        self.assertEqual(result["state"], "completed")
        self.assertEqual(result["gate_a"]["result"], "PASSED")
        self.assertEqual(result["gate_b_ext"], "BLOCKED")
        with patch.object(LocalFactory, "run", side_effect=AssertionError("duplicate build")) as run:
            self.reopen().run_next()
            run.assert_not_called()
        self.provider.revoked = True
        self.assertFalse(self.result()["accepted"])
        self.provider.revoked = False
        (self.root / JOB / result["artifact"]["path"]).write_bytes(b"substituted")
        self.assertEqual(self.result()["reason"], "job_evidence_unavailable")

    def test_stdio_fixture_process_restart_preserves_result(self):
        def call(*messages):
            process = subprocess.run(
                [sys.executable, "-m", "tools.bemax_factory_fixture", str(self.root)],
                env={**os.environ, "MAX_FACTORY_DURABLE_INBOX": "1"},
                input="".join(json.dumps(msg) + "\n" for msg in messages),
                capture_output=True, text=True, check=True, timeout=20,
            )
            return [json.loads(line) for line in process.stdout.splitlines()]

        submit = {"mode": "submit", "request": self.proposal}
        self.assertEqual(call(submit)[0]["state"], "accepted")
        result, ack = call({"mode": "result", "request": {
            "job_id": JOB, "correlation_id": self.proposal["correlation_id"],
        }}, submit)
        self.assertEqual(result["gate_a"]["result"], "PASSED")
        self.assertTrue(ack["replayed"])
        self.assertEqual(ack["state"], "completed")

    def test_restart_reauthorizes_before_creating_work_directory(self):
        self.assertTrue(self.inbox.submit(PEER, self.proposal)["accepted"])
        renewed = self.reopen()
        self.provider.denied = frozenset({"start"})
        renewed.run_next()
        self.assertFalse((self.root / JOB).exists())
        self.assertEqual(self.result()["reason"], "execution_not_authorized")
        self.assertEqual(self.result()["state"], "blocked")

    def test_two_hosts_claim_job_only_once(self):
        self.assertTrue(self.inbox.submit(PEER, self.proposal)["accepted"])
        barrier = Barrier(2)

        def run(host):
            barrier.wait(timeout=5)
            host.run_next()

        with ThreadPoolExecutor(max_workers=2) as pool:
            for task in list(pool.submit(run, host) for host in (self.inbox, self.reopen())):
                task.result(timeout=15)
        self.assertEqual(self.result()["state"], "completed")
        with closing(sqlite3.connect(self.inbox.database)) as db:
            states = [state for (state,) in db.execute(
                "SELECT state FROM inbox_event WHERE job_id=? ORDER BY sequence", (JOB,))]
        self.assertEqual(states, ["accepted", "running", "completed"])

    def test_interrupted_running_job_is_not_retried_or_treated_as_complete(self):
        self.inbox.submit(PEER, self.proposal)
        # SystemExit bypasses ordinary worker failure handling, as a dead process would.
        with patch.object(LocalFactory, "run", side_effect=SystemExit(1)):
            with self.assertRaises(SystemExit):
                self.inbox.run_next()
        restarted = self.reopen()
        with patch.object(LocalFactory, "run") as run:
            restarted.run_next()
            run.assert_not_called()
        self.assertEqual(self.result()["state"], "running")
        self.assertNotIn("artifact", self.result())
        self.assertTrue(restarted.submit(PEER, self.proposal)["replayed"])

    def test_request_collision_survives_restart_even_with_different_authorized_job(self):
        self.assertTrue(self.inbox.submit(PEER, self.proposal)["accepted"])
        another = JobId("synthetic-" + "b" * 32)
        self.resolver.binding = replace(self.resolver.binding, job_id=another)
        self.provider.job = another
        self.assertEqual(self.reopen().submit(PEER, self.proposal)["reason"], "submission_conflict")

    def test_completion_requires_job_evidence_even_without_simulation(self):
        self.inbox.submit(PEER, self.proposal)
        execute = LocalFactory.run

        def missing_artifact(factory, *args, **kwargs):
            root = execute(factory, *args, **kwargs)
            (root / "queue-planner.pyz").unlink()
            return root

        with patch.object(LocalFactory, "run", missing_artifact):
            self.inbox.run_next()
        self.assertEqual(self.result()["state"], "failed")
        self.assertNotIn("artifact", self.result())
