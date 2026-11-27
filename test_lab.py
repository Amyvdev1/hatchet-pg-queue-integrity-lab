import unittest
from model import connect, publish, read_batch, deliver, heartbeat, run_trial
from reconcile import reconcile


class Hatchet5527(unittest.TestCase):
    def test_crash_after_read_loses_batch_and_reconciler_finds_it(self):
        db = connect(); publish(db, 10); heartbeat(db, "e1", 0); ids = read_batch(db, "e1", 0, 4)
        rep = reconcile(db, now=100)
        self.assertEqual(rep["A_assigned_dead_engine"], ids)

    def test_negative_live_engine_not_flagged_as_lost(self):
        db = connect(); publish(db, 5); heartbeat(db, "e1", 0); read_batch(db, "e1", 0, 5); heartbeat(db, "e1", 95)
        rep = reconcile(db, now=100)
        self.assertEqual(rep["A_assigned_dead_engine"], []); self.assertEqual(len(rep["B_assigned_live_engine"]), 5)

    def test_negative_executed_but_unmarked_is_never_reenqueued(self):
        db = connect(); publish(db, 1); heartbeat(db, "e1", 0); ids = read_batch(db, "e1", 0, 1)
        db.execute("INSERT INTO effects VALUES(?,?,?)", (ids[0], 1, "engine"))
        rep = reconcile(db, now=100)
        self.assertEqual(rep["A_assigned_dead_engine"], []); self.assertEqual(rep["E_executed_not_marked"], ids)

    def test_negative_within_lease_not_flagged(self):
        db = connect(); publish(db, 3); heartbeat(db, "e1", 0); read_batch(db, "e1", 0, 3)
        self.assertEqual(reconcile(db, now=10)["A_assigned_dead_engine"], [])

    def test_trial_loses_exactly_one_batch(self):
        db = connect(); run_trial(db, 500, 25, 2, seed=1)
        lost = db.execute("SELECT COUNT(*) FROM messages WHERE status='ASSIGNED'").fetchone()[0]
        self.assertEqual(lost, 25)


if __name__ == "__main__":
    unittest.main()
