"""Model of the Postgres-message-queue path described in hatchet-dev/hatchet#5527, on real SQLite.
Not Hatchet code. An engine reads a batch (READY -> ASSIGNED to itself) and then delivers it.
If the engine dies between the read and the delivery, the rows stay ASSIGNED to a dead engine
and nothing re-delivers them (as reported). `effects` is the worker-side ledger of executed work.
"""
import sqlite3, random

SCHEMA = """
CREATE TABLE messages(id TEXT PRIMARY KEY, kind TEXT, status TEXT, engine TEXT, assigned_at REAL);
CREATE TABLE engines(id TEXT PRIMARY KEY, heartbeat REAL);
CREATE TABLE effects(message_id TEXT PRIMARY KEY, executed_at REAL, via TEXT);
"""


def connect(path=":memory:"):
    db = sqlite3.connect(path); db.executescript(SCHEMA); return db


def publish(db, n, kind="task.run", prefix="m"):
    db.executemany("INSERT INTO messages VALUES(?,?, 'READY', NULL, NULL)", [(f"{prefix}{i:05d}", kind) for i in range(n)])


def heartbeat(db, engine, t):
    db.execute("INSERT INTO engines VALUES(?,?) ON CONFLICT(id) DO UPDATE SET heartbeat=excluded.heartbeat", (engine, t))


def read_batch(db, engine, t, size):
    rows = [r[0] for r in db.execute("SELECT id FROM messages WHERE status='READY' ORDER BY id LIMIT ?", (size,))]
    db.executemany("UPDATE messages SET status='ASSIGNED', engine=?, assigned_at=? WHERE id=?", [(engine, t, r) for r in rows])
    return rows


def deliver(db, ids, t, via="engine"):
    for m in ids:
        # Worker executes once; the effects PK makes a second execution visible as an IntegrityError.
        db.execute("INSERT INTO effects VALUES(?,?,?)", (m, t, via))
        db.execute("UPDATE messages SET status='DONE' WHERE id=?", (m,))


def run_trial(db, total, batch, crash_every, seed):
    """Two engines drain the queue; engine e1 crashes (stops heartbeating, never delivers) on
    its `crash_every`-th batch. Returns the time reached."""
    rng, t, crashed = random.Random(seed), 0.0, False
    publish(db, total)
    n_batches = 0
    while True:
        t += 1.0
        alive = ["e2"] if crashed else ["e1", "e2"]
        for e in alive:
            heartbeat(db, e, t)
        e = rng.choice(alive)
        ids = read_batch(db, e, t, batch)
        if not ids:
            break
        n_batches += 1
        if e == "e1" and not crashed and n_batches >= crash_every:
            crashed = True              # SIGKILL after the read, before delivery
            continue
        deliver(db, ids, t)
    return t
