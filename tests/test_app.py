import unittest
from datetime import datetime

import app as kashilog


class AvailabilityFilterTests(unittest.TestCase):
    def setUp(self):
        kashilog.RESERVATIONS.clear()
        kashilog.app.config["TESTING"] = True
        self.client = kashilog.app.test_client()

    def tearDown(self):
        kashilog.RESERVATIONS.clear()

    def test_available_only_filter_excludes_unavailable_statuses(self):
        response = self.client.get("/?available_only=1")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Sony FX3", response.data)
        self.assertNotIn(b"MacBook Pro 16", response.data)
        self.assertNotIn(b"Zoom H6", response.data)

    def test_period_filter_excludes_overlapping_reservations(self):
        kashilog.RESERVATIONS.append({
            "item_id": 1,
            "start_at": datetime.fromisoformat("2026-12-10T10:00"),
            "end_at": datetime.fromisoformat("2026-12-10T12:00"),
        })

        response = self.client.get(
            "/?start_at=2026-12-10T11:00&end_at=2026-12-10T13:00&available_only=1"
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(b"RM-01", response.data)
        self.assertIn(b"CAM-01", response.data)

    def test_reservation_rejects_overlapping_periods(self):
        form_data = {
            "start_at": "2026-12-10T10:00",
            "end_at": "2026-12-10T12:00",
        }

        first_response = self.client.post("/reserve/1", data=form_data)
        second_response = self.client.post("/reserve/1", data={
            "start_at": "2026-12-10T11:00",
            "end_at": "2026-12-10T13:00",
        })

        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(second_response.status_code, 302)
        self.assertEqual(len(kashilog.RESERVATIONS), 1)

    def test_invalid_period_returns_validation_error(self):
        response = self.client.get(
            "/?start_at=2026-12-10T13:00&end_at=2026-12-10T10:00"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("利用終了日時".encode(), response.data)


if __name__ == "__main__":
    unittest.main()
