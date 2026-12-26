"""Opt-in local SQLite backing for the existing governed Factory inbox."""

from contextlib import closing, contextmanager
from dataclasses import asdict, replace
import json
import os
import sqlite3
import stat

from factory.runtime.bemax_interop import FactoryInbox, JobRecord, Submission, _now

_SCHEMA = (
    """CREATE TABLE inbox_job (
        sequence INTEGER PRIMARY KEY,
        job_id TEXT NOT NULL UNIQUE,
        peer TEXT NOT NULL,
        request_id TEXT NOT NULL,
        correlation_id TEXT NOT NULL,
        idempotency_key TEXT NOT NULL,
        submission TEXT NOT NULL,
        accepted_at TEXT NOT NULL,
        decision_id TEXT NOT NULL,
        state TEXT NOT NULL CHECK (state IN ('accepted','running','blocked','failed','completed')),
        completed_at TEXT,
        reason TEXT,
        report_sha256 TEXT,
        audit_sha256 TEXT,
        sim TEXT,
        UNIQUE(peer, request_id),
        UNIQUE(peer, correlation_id),
        UNIQUE(peer, idempotency_key)
    )""",
    """CREATE INDEX inbox_ready ON inbox_job(state, sequence)""",
    """CREATE TABLE inbox_event (
        sequence INTEGER PRIMARY KEY,
        job_id TEXT NOT NULL REFERENCES inbox_job(job_id),
        state TEXT NOT NULL,
        observed_at TEXT NOT NULL,
        reason TEXT
    )""",
)


class DurableFactoryInbox(FactoryInbox):
    """Share a crash-safe queue across trusted local processes using one job root.

    The job root and database are operator-controlled. No database row grants
    authority: submit, dispatch, stage execution and readback use live checks.
    Running jobs never become dispatchable again, even after a process dies.
    """

    def __init__(self, root, resolver, run_sim=None, *, inspection=None, cached_archive=None):
        super().__init__(root, resolver, run_sim, inspection=inspection, cached_archive=cached_archive)
        self.database = self.root / ".factory-inbox.sqlite3"
        # Require a private file even when the process umask would allow group/world access.
        fd = os.open(self.database, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            mode = os.fstat(fd).st_mode
            if not stat.S_ISREG(mode) or mode & 0o077:
                raise ValueError("inbox database must not be group/world accessible")
        finally:
            os.close(fd)
        with self._write() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                for statement in _SCHEMA:
                    db.execute(statement)
                db.execute("PRAGMA user_version = 1")
            elif version != 1:
                raise ValueError("unsupported inbox schema version")

    def _connect(self):
        db = sqlite3.connect(self.database, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    @contextmanager
    def _write(self):
        with closing(self._connect()) as db, db:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def _record(row):
        fields = dict(row)
        for name in ("sequence", "peer", "request_id", "correlation_id", "idempotency_key"):
            del fields[name]
        fields["request"] = Submission.parse(json.loads(fields.pop("submission")))
        fields["sim"] = json.loads(fields["sim"]) if fields["sim"] is not None else None
        return JobRecord(**fields)

    @staticmethod
    def _event(db, job_id, state, timestamp, reason=None):
        db.execute("INSERT INTO inbox_event(job_id,state,observed_at,reason) VALUES (?,?,?,?)",
                   (job_id, state, timestamp, reason))

    def _admit(self, job):
        r = job.request
        with self._write() as db:
            row = db.execute("SELECT * FROM inbox_job WHERE job_id = ?", (job.job_id,)).fetchone()
            if row is not None:
                stored = self._record(row)
                return (stored, True) if stored.request == r else (None, False)
            if (self.root / job.job_id).exists():
                return None, False
            result = db.execute(
                """INSERT INTO inbox_job(job_id,peer,request_id,correlation_id,idempotency_key,
                                         submission,accepted_at,decision_id,state)
                   VALUES (?,?,?,?,?,?,?,?,'accepted') ON CONFLICT DO NOTHING""",
                (job.job_id, r.bemax_id, r.request_id, r.correlation_id, r.idempotency_key,
                 json.dumps(asdict(r)), job.accepted_at, job.decision_id),
            )
            if result.rowcount == 0:
                return None, False
            self._event(db, job.job_id, "accepted", job.accepted_at)
            return job, False

    def _claim(self):
        with self._write() as db:
            row = db.execute(
                "SELECT * FROM inbox_job WHERE state = 'accepted' ORDER BY sequence LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            job = self._record(row)
            db.execute("UPDATE inbox_job SET state = 'running' WHERE job_id = ?", (job.job_id,))
            self._event(db, job.job_id, "running", _now())
            job.state = "running"
            return job

    def _finish(self, job):
        if job.state == "completed":
            try:
                self._evidence(job, True)
            except (KeyError, OSError, TypeError, ValueError):
                job = replace(job, state="failed", reason="job_evidence_unavailable", sim=None)
        with self._write() as db:
            result = db.execute(
                """UPDATE inbox_job SET state=?,completed_at=?,reason=?,report_sha256=?,audit_sha256=?,sim=?
                   WHERE job_id=? AND state='running'""",
                (job.state, job.completed_at, job.reason, job.report_sha256, job.audit_sha256,
                 json.dumps(job.sim) if job.sim is not None else None, job.job_id),
            )
            if result.rowcount != 1:
                raise ValueError("inbox job is no longer running")
            self._event(db, job.job_id, job.state, job.completed_at, job.reason)

    def _lookup(self, job_id):
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM inbox_job WHERE job_id = ?", (job_id,)).fetchone()
            return None if row is None else self._record(row)
