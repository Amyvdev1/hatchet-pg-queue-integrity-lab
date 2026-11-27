"""Read-only reconciler: SELECTs only. Buckets:
A_assigned_dead_engine  ASSIGNED to an engine whose heartbeat is older than the lease, and no effect row.
E_executed_not_marked   An effect row exists but the message is not DONE (do NOT re-enqueue).
B_assigned_live_engine  ASSIGNED to a live engine past the lease (slow, not lost; report only).
"""


def reconcile(db, now, lease_s=30.0):
    out = {"A_assigned_dead_engine": [], "E_executed_not_marked": [], "B_assigned_live_engine": []}
    q = """SELECT m.id, m.engine, m.assigned_at, e.heartbeat, f.message_id IS NOT NULL
           FROM messages m LEFT JOIN engines e ON e.id=m.engine LEFT JOIN effects f ON f.message_id=m.id
           WHERE m.status='ASSIGNED' ORDER BY m.id"""
    for mid, eng, at, hb, executed in db.execute(q):
        if executed:
            out["E_executed_not_marked"].append(mid)
        elif hb is None or now - hb > lease_s:
            if now - at > lease_s:
                out["A_assigned_dead_engine"].append(mid)
        elif now - at > lease_s:
            out["B_assigned_live_engine"].append(mid)
    return out
