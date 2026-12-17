import copy
import unittest
from datetime import datetime
from unittest.mock import patch

import app as kashilog


class OverdueTests(unittest.TestCase):
    def setUp(self):
        clock = patch.object(kashilog, "datetime", wraps=datetime)
        self.addCleanup(clock.stop)
        clock.start().now.return_value = datetime(2026, 12, 17, 12, 0, tzinfo=kashilog.JST)
        self.items = copy.deepcopy(kashilog.ITEMS)
        self.history = copy.deepcopy(kashilog.HISTORY)
        self.client = kashilog.app.test_client()
        with self.client.session_transaction() as session:
            session["is_admin"] = True

    def tearDown(self):
        kashilog.ITEMS[:] = self.items
        kashilog.HISTORY[:] = self.history

    def test_overdue_requires_loaned_status_and_time_after_due(self):
        due_at = datetime(2026, 12, 17, 12, 0, tzinfo=kashilog.JST)
        item = {"status": "貸し出し中", "due_at": due_at}

        self.assertFalse(kashilog.is_overdue(item, due_at))
        self.assertTrue(kashilog.is_overdue(item, due_at.replace(minute=1)))
        self.assertFalse(
            kashilog.is_overdue(
                {"status": "利用可能", "due_at": due_at},
                due_at.replace(minute=1),
            )
        )

    def test_admin_lists_overdue_loan_and_current_borrower(self):
        response = self.client.get("/admin")

        self.assertEqual(response.status_code, 200)
        self.assertIn("延滞".encode(), response.data)
        self.assertIn("山田 太郎".encode(), response.data)
        self.assertIn("2026-12-10 17:00".encode(), response.data)

    def assert_checkout_rejected(self, item_id, due_at, message):
        response = self.client.post(
            f"/status/{item_id}",
            data={"status": "貸し出し中", "borrower": "別の人", "due_at": due_at},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(message, response.get_data(as_text=True))
        self.assertEqual(kashilog.ITEMS, self.items)
        self.assertEqual(kashilog.HISTORY, self.history)

    def test_rejects_checkout_of_loaned_or_maintenance_item(self):
        for item_id in (3, 4):
            with self.subTest(item_id=item_id):
                self.assert_checkout_rejected(item_id, "2026-12-18T12:00", "貸し出せません")

    def test_rejects_past_and_current_due_time(self):
        for due_at in ("2026-12-17T11:59", "2026-12-17T12:00"):
            with self.subTest(due_at=due_at):
                self.assert_checkout_rejected(1, due_at, "現在より後")

    def test_checkout_requires_details_and_return_clears_them(self):
        item = next(item for item in kashilog.ITEMS if item["id"] == 1)

        self.client.post("/status/1", data={"status": "貸し出し中"})
        self.assertEqual(item["status"], "利用可能")

        self.client.post(
            "/status/1",
            data={
                "status": "貸し出し中",
                "borrower": "佐藤 花子",
                "due_at": "2026-12-18T15:30",
            },
        )
        self.assertEqual(item["borrower"], "佐藤 花子")
        self.assertEqual(item["due_at"], datetime(2026, 12, 18, 15, 30, tzinfo=kashilog.JST))

        self.client.post("/status/1", data={"status": "利用可能"})
        self.assertIsNone(item["borrower"])
        self.assertIsNone(item["due_at"])


if __name__ == "__main__":
    unittest.main()
