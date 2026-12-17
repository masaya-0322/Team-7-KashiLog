import unittest
from unittest.mock import patch

import app


class MonthlyLimitTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.multiple(app, RESERVATIONS=[], RESERVATION_REQUESTS=[]))
        self.client = app.app.test_client()
        with self.client.session_transaction() as session:
            session["is_admin"] = True

    def book(self, day, name="山田 太郎", direct=False, item=1):
        response = self.client.post(
            "/reserve" if direct else "/request_reserve",
            data=dict(item_id=item, user_name=name, date=day,
                      start_time="10:00", end_time="11:00"),
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_mixed_limit_and_approval(self):
        self.book("2027-01-01", direct=True)
        self.book("2027-01-02", item=2)
        self.book("2027-01-03")
        for direct in (True, False):
            html = self.book("2027-01-04", "山田　太郎", direct)
            self.assertIn("承認待ちを含めて1人3点まで", html)
        self.client.post("/request/approve/1")
        self.assertEqual(len(app.RESERVATIONS), 2)
        self.assertEqual(len(app.RESERVATION_REQUESTS), 1)
        self.assertIn("1人3点まで", self.book("2027-01-04"))

    def test_other_users_and_months(self):
        for day in range(1, 4):
            self.book(f"2027-01-0{day}")
        self.book("2027-01-04", "別の人")
        self.book("2027-02-01")
        self.book("2028-01-01")
        self.assertEqual(len(app.RESERVATION_REQUESTS), 6)

    def test_rejection_and_cancellation_release_slots(self):
        for day in range(1, 4):
            self.book(f"2027-01-0{day}")
        self.client.post("/request/reject/1")
        self.book("2027-01-04", direct=True)
        self.assertEqual(len(app.RESERVATIONS), 1)
        self.client.post("/reserve/delete/1")
        self.book("2027-01-05")
        self.assertEqual(len(app.RESERVATION_REQUESTS), 3)
        self.assertFalse(app.RESERVATIONS)

    def test_approval_rechecks_existing_reservations(self):
        for day in range(1, 4):
            self.book(f"2027-01-0{day}", direct=True)
        app.RESERVATION_REQUESTS.append(dict(app.RESERVATIONS[0], date="2027-01-04"))
        response = self.client.post("/request/approve/1", follow_redirects=True)
        self.assertIn("1人3点まで", response.get_data(as_text=True))
        self.assertEqual(len(app.RESERVATIONS), 3)
        self.assertEqual(len(app.RESERVATION_REQUESTS), 1)

    def test_invalid_date(self):
        self.book("2027-02-30")
        self.book("2027-1-01", direct=True)
        self.assertFalse(app.RESERVATION_REQUESTS or app.RESERVATIONS)
