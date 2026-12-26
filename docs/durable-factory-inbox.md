<!-- coderabbit-ai-generated:v1 -->

# Governed local Factory inbox

The existing `FactoryInbox` remains an in-memory host for v1 callers. `DurableFactoryInbox` implements the same submit, run_next and read methods with durable local storage. Start with a private, trusted operator-owned POSIX job root on a local filesystem. Do not use a job root writable by untrusted workers or use this SQLite file across hosts. This is an internal synthetic runner and library, not a service or distributed scheduler.

## API and storage

- Constructor: `DurableFactoryInbox(root, resolver, run_sim=None, *, inspection=None, cached_archive=None)`. Use the existing `Submission`, `GrantResolver`, provider decision and evidence contracts. The resolver and stdio test peer are host-supplied. This adapter does not provision an issuer or make an untrusted peer authenticated.
- Schema migration v1 runs in one SQLite write transaction using `PRAGMA user_version`. The owner-only .factory-inbox.sqlite3 file stores requests with unique peer/request, peer/correlation and peer/idempotency keys, plus ordered state events. Submission and each state transition commit with the event. Local application code appends events; an operator who can modify the SQLite file is trusted. There is no external append-only storage claim.
- Identical authorized replay returns the existing job and status; the same identity keys cannot schedule a different job. Workers claim the oldest accepted job in an immediate transaction. Independent local jobs can be claimed by separate processes sharing the same private job root and scope resolver.
- Dispatch reacquires a current start decision. Existing stage authorization, ICV lease and release fences remain in force. Before recording completed, the durable host reconciles the verified delivery and report. A read requires current matching status/result authority and revalidates exposed evidence. Neither the database nor the synthetic Gate A enables release.
- A process failure after claim leaves a running record and possibly partial artifacts; the host will not reset or run it again. Never clear the queue or remove artifact directories to force replay. Review the journal, runtime report and manifest, confirm the previous worker has stopped, and retain the interrupted attempt. This adapter has no automated reassign/reset operation. Retrying needs a separately authorized new job with new request, correlation and idempotency keys.

## Run and verify the existing synthetic stdio fixture with durable state

From the source checkout with Python 3.11+ and Git:

~~~bash
root=$(mktemp -d)
export MAX_FACTORY_DURABLE_INBOX=1 PYTHONPATH=src
python3 -m tools.bemax_factory_fixture "$root"
~~~

The stdio method shapes are unchanged: one JSON request per line, `{"mode":"submit","request":...}` or `{"mode":"result","request":{"job_id":...,"correlation_id":...}}`. The synthetic host accepts the exact prepared request; use `tools.bemax_factory_fixture.prepared()` for it. End stdin and wait for the host to exit. Reopen against the same private root for readback. In durable mode an identical, reauthorized submission can wake a still accepted job after restart; a completed or interrupted job will not launch again. For a reproducible demonstration without manual JSON, run:

~~~bash
PYTHONPATH=src:tests python3 -m unittest -v test_durable_inbox
~~~

## Operations

Monitor `accepted`, `running` and terminal job counts and inspect the ordered `inbox_event` rows with read-only SQLite access in the trusted environment. Stop the local host and wait for workers before taking a consistent offline backup of the whole private root. Record file hashes. Restore the database and job directories together to the original logical root; existing evidence binds a job to its resource path. A backup never restores permission; recheck the current resolver and grant at dispatch and read. Do not mix in-memory and durable hosts for one job root.

Existing dependency ordering inside LocalFactory is unchanged. Cross-job dependencies, authenticated remote worker leases, MAITE discovery, distributed retry/reassignment, autonomous rollout, product or destination acceptance and live monitoring integration require separate implementation and verified connections.
