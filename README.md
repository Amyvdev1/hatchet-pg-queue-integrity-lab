# 'Acknowledged ⇒ executed' integrity lab for Hatchet's Postgres message queue

Independent engineering lab by Amy Villa. **Not affiliated with or endorsed by Hatchet.** It cites public issues and status updates by link; the reporters and maintainers did that work, and this repository does not claim to have discovered any of it. The goal is the fix side: reconciliation, safe repair and regression tests.

> **This is a model, not Hatchet's product.** The code here re-creates the failure path *as it is described in the public sources below*, plus a read-only reconciler and a guarded alternative. Nothing in this repository was run against Hatchet's code, service, API or infrastructure. Numbers below are measurements of this model, not of Hatchet.

## The problem (public sources, checked 27 Nov 2026)

| What the source describes | Source | Date (UTC) | Status on 27 Nov 2026 |
|---|---|---|---|
| #5527 Postgres message queue: messages read by an engine that crashes stay ASSIGNED and are never delivered | [link](https://github.com/hatchet-dev/hatchet/issues/5527) | 2026-11-15 | OPEN |
| #5584 SerialOperation can lose a RunOrContinue wake-up, delaying Postgres queue messages by up to 1 s | [link](https://github.com/hatchet-dev/hatchet/issues/5584) | 2026-11-20 | OPEN |
| #5327 Ordered-release gap timeout evicts durable replays that are still releasing completions | [link](https://github.com/hatchet-dev/hatchet/issues/5327) | 2026-10-26 | OPEN |
| #5601 (feature) shorter worker heartbeat timeout for faster task reassignment | [link](https://github.com/hatchet-dev/hatchet/issues/5601) | 2026-11-23 | OPEN |
| Hatchet v2 + seed launch post: customers 'collectively process over 5 billion tasks/month' | [link](https://www.linkedin.com/posts/alexander-belanger-aa3974135_introducing-hatchet-v2-and-our-57m-seed-activity-7525601531820249088-2oLq) | 2026-11-09 | Published (LinkedIn, via search index) |

On the Postgres message queue, an engine that crashes after reading a batch leaves those rows ASSIGNED to itself forever. The work was acknowledged and will never run (#5527). Related timing issues (#5584, #5327) affect the same delivery path.

## What this lab models
A SQLite model of the queue tables: engines read a batch (READY→ASSIGNED), one engine is killed after its read and before delivery, and a worker-side `effects` table (primary key on message id) records execution. The reconciler is SELECT-only.

Approach, in three parts (the same pattern as the [Inngest Run Integrity Auditor](https://github.com/Amyvdev1/inngest-run-integrity-audit)):
1. **Reproduce** the described failure deterministically (seeded, no network beyond 127.0.0.1).
2. **Reconcile** read-only: compare what was accepted or promised with what actually happened, and sort every item into named buckets.
3. **Repair safely** where it applies: a deduplicated plan pinned to a SHA-256 digest, approved by someone other than the proposer, with an expiry, and idempotent when applied again.

## Run it
Requirements: Python 3.10 or newer. Standard library only; nothing to install. No credentials, accounts or containers.

```bash
python3 -m unittest -v && python3 run_lab.py
```
Outputs land in `results/` (`test-output.txt`, `run-output.txt`, `measurements.json`). The committed copies are from the run on 27 Nov 2026.

## Measured results (this model, 27 Nov 2026)
- 10/10 tests pass (3 negative: live engine not flagged as lost, executed-but-unmarked never re-enqueued, within-lease not flagged, plus 5 approval negative tests).
- 5 trials (2,000 to 10,000 messages, batch 50 to 200): the crash left exactly one batch (50-200 messages) ASSIGNED to a dead engine; the reconciler's bucket A matched the ground truth in every trial; reconcile time under 1 ms per trial.
- Approval-bound re-enqueue applied 3 times per trial: every published message executed exactly once in all 5 trials. Note: 0 duplicate effects holds by construction (primary key on message id), so the evidence of once-only re-enqueue is that the run completes without an IntegrityError; disabling the approval store makes it raise one.

## Tests, including negative tests
10 tests in total. Negative tests (things that must **not** be flagged, or must be refused):
- `test_approval.py`: test_self_approval_refused
- `test_approval.py`: test_tampered_plan_refused
- `test_approval.py`: test_expired_approval_refused
- `test_approval.py`: test_reapply_is_noop
- `test_lab.py`: test_negative_live_engine_not_flagged_as_lost
- `test_lab.py`: test_negative_executed_but_unmarked_is_never_reenqueued
- `test_lab.py`: test_negative_within_lease_not_flagged

## NOT TESTED
- Not run against Hatchet's engine or its Postgres schema; table and column names are illustrative.
- #5584 and #5327 are not modelled.
- Not run against Hatchet's product, staging or production in any form.

## Related work
- [Inngest Run Integrity Auditor](https://github.com/Amyvdev1/inngest-run-integrity-audit): the same reconcile-and-safe-replay pattern, measured against a real self-hosted Inngest server ([case study](https://amy-villa-signal-gallery.vercel.app/projects/inngest-run-integrity-audit)).

## License
MIT. See `LICENSE`.
