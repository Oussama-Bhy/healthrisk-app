"""Pure tests (no Django, no database) of the history rules used at booking time."""
import unittest
from datetime import date, timedelta

from .history import history_counts

TODAY = date(2026, 12, 8)


def appt(pk, offset, status):
    return {"id": pk, "date": TODAY + timedelta(days=offset), "status": status}


class HistoryCountsTests(unittest.TestCase):
    def test_empty_history(self):
        self.assertEqual(history_counts([], TODAY), {"prev_appts": 0, "prev_noshows": 0, "pending_other": 0})

    def test_counts_past_outcomes_only(self):
        rows = [appt(1, -30, "attended"), appt(2, -20, "missed"), appt(3, -10, "attended")]
        self.assertEqual(history_counts(rows, TODAY), {"prev_appts": 3, "prev_noshows": 1, "pending_other": 0})

    def test_past_appointment_without_outcome_counts_for_nothing(self):
        # the secretary never recorded what happened: we do not know, so it is neither a visit nor an absence
        self.assertEqual(history_counts([appt(1, -5, "booked"), appt(2, -4, "confirmed")], TODAY),
                         {"prev_appts": 0, "prev_noshows": 0, "pending_other": 0})

    def test_cancelled_appointments_are_ignored(self):
        rows = [appt(1, -5, "cancelled"), appt(2, 5, "cancelled")]
        self.assertEqual(history_counts(rows, TODAY), {"prev_appts": 0, "prev_noshows": 0, "pending_other": 0})

    def test_pending_are_open_appointments_to_come(self):
        rows = [appt(1, 0, "booked"), appt(2, 7, "confirmed"), appt(3, 3, "cancelled"), appt(4, -2, "attended")]
        self.assertEqual(history_counts(rows, TODAY), {"prev_appts": 1, "prev_noshows": 0, "pending_other": 2})

    def test_an_outcome_recorded_for_today_is_not_history_yet(self):
        # same rule as the training data: only appointments whose day has ALREADY PASSED are history
        self.assertEqual(history_counts([appt(1, 0, "missed")], TODAY), {"prev_appts": 0, "prev_noshows": 0, "pending_other": 0})

    def test_exclude_id_leaves_out_the_appointment_being_scored(self):
        rows = [appt(1, 4, "booked"), appt(2, 6, "booked")]
        self.assertEqual(history_counts(rows, TODAY, exclude_id=1)["pending_other"], 1)

    def test_noshows_never_exceed_appointments(self):
        rows = [appt(i, -i, "missed") for i in range(1, 6)] + [appt(9, -9, "attended")]
        counts = history_counts(rows, TODAY)
        self.assertLessEqual(counts["prev_noshows"], counts["prev_appts"])


if __name__ == "__main__":
    unittest.main()
