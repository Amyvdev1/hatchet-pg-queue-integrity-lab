import json, time
from model import connect, run_trial, deliver
from reconcile import reconcile
from approval import build_plan, approve, apply, AppliedStore

res = {"trials": []}
for trial, (total, batch, crash_every) in enumerate([(2000, 50, 3), (2000, 100, 5), (5000, 50, 10), (5000, 200, 2), (10000, 100, 7)]):
    db = connect(); t = run_trial(db, total, batch, crash_every, seed=5527 + trial)
    lost_truth = db.execute("SELECT COUNT(*) FROM messages WHERE status='ASSIGNED'").fetchone()[0]
    t0 = time.perf_counter(); rep = reconcile(db, now=t + 60); dt = time.perf_counter() - t0
    plan = build_plan([{"key": m, "action": "re_enqueue"} for m in rep["A_assigned_dead_engine"]], "alice", "hatchet-reenqueue", now=0)
    ap = approve(plan, "bob", now=0); store = AppliedStore()
    for _ in range(3):
        apply(plan, ap, lambda it: deliver(db, [it["key"]], t + 61, via="replay"), store, now=1)
    effects = db.execute("SELECT COUNT(*) FROM effects").fetchone()[0]
    dup = db.execute("SELECT COUNT(*) - COUNT(DISTINCT message_id) FROM effects").fetchone()[0]
    res["trials"].append({"published": total, "batch": batch, "acknowledged_never_delivered": lost_truth,
                          "reconciler_bucket_A": len(rep["A_assigned_dead_engine"]), "reconcile_ms": round(dt * 1000, 2),
                          "plan_applied_3x_effects_total": effects, "duplicate_effects": dup,
                          "all_published_executed_exactly_once": effects == total and dup == 0})
json.dump(res, open("results/measurements.json", "w"), indent=2); print(json.dumps(res, indent=2))
