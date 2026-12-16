import sys
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from api_app import create_app
from model import database


class ConcertApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": str(Path(self.temporary_directory.name) / "test.db"),
            }
        )
        self.client = self.app.test_client()
        response = self.client.post("/api/concerts", json=concert_data())
        self.assertEqual(response.status_code, 201)
        self.concert_id = response.get_json()["id"]

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_api_contains_only_concert_routes(self):
        self.assertEqual(self.client.get("/api/concerts").status_code, 200)
        self.assertEqual(self.client.get("/api/products").status_code, 404)

    def test_feed_search_pagination_likes_and_comments(self):
        created = self.client.post(
            "/api/concerts",
            json=concert_data(title="Quiet Jazz", artist="Blue Notes"),
        )
        self.assertEqual(created.status_code, 201)
        second_id = created.get_json()["id"]

        first_page = self.client.get(
            "/api/concerts/feed?page=1&pageSize=1&clientId=client-123456"
        )
        self.assertEqual(first_page.get_json()["total"], 2)
        self.assertTrue(first_page.get_json()["hasMore"])
        second_page = self.client.get(
            "/api/concerts/feed?page=2&pageSize=1&clientId=client-123456"
        )
        self.assertEqual(len(second_page.get_json()["items"]), 1)
        self.assertFalse(second_page.get_json()["hasMore"])

        feed = self.client.get(
            "/api/concerts/feed?q=blue&page=1&pageSize=1&clientId=client-123456"
        )
        self.assertEqual(feed.status_code, 200)
        self.assertEqual(feed.get_json()["total"], 1)
        self.assertEqual(feed.get_json()["items"][0]["id"], second_id)

        liked = self.client.post(
            f"/api/concerts/{second_id}/likes", json={"clientId": "client-123456"}
        )
        self.assertEqual(liked.get_json(), {"likesCount": 1, "liked": True})
        repeated_like = self.client.post(
            f"/api/concerts/{second_id}/likes", json={"clientId": "client-123456"}
        )
        self.assertEqual(repeated_like.get_json()["likesCount"], 1)
        liked_feed = self.client.get(
            "/api/concerts/feed?q=blue&clientId=client-123456"
        )
        self.assertTrue(liked_feed.get_json()["items"][0]["liked"])
        unliked = self.client.delete(
            f"/api/concerts/{second_id}/likes", json={"clientId": "client-123456"}
        )
        self.assertEqual(unliked.get_json(), {"likesCount": 0, "liked": False})

        comment = self.client.post(
            f"/api/concerts/{second_id}/comments",
            json={"displayName": "Morgan", "content": "Looking forward to this!"},
        )
        self.assertEqual(comment.status_code, 201)
        self.assertEqual(
            self.client.get(f"/api/concerts/{second_id}/comments").get_json()[0][
                "content"
            ],
            "Looking forward to this!",
        )

    def test_concert_reservation_filter(self):
        other = self.client.post("/api/concerts", json=concert_data(title="Other"))
        other_id = other.get_json()["id"]
        first = self.client.post(
            "/api/reservations", json=reservation_data(self.concert_id)
        )
        second = self.client.post(
            "/api/reservations", json=reservation_data(other_id, email="other@example.com")
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)

        response = self.client.get(f"/api/reservations?concertId={other_id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.get_json()), 1)
        self.assertEqual(response.get_json()[0]["concertId"], other_id)

    def test_stripe_checkout_uses_test_key_and_vip_price_and_confirmation(self):
        self.app.config["STRIPE_SECRET_KEY"] = "sk_test_example"
        checkout_session = {
            "id": "cs_test_example",
            "url": "https://checkout.stripe.test/session",
        }
        with patch(
            "concerts_api.stripe.checkout.Session.create",
            return_value=checkout_session,
        ) as create_session:
            response = self.client.post(
                "/api/payments/stripe/checkout",
                json=reservation_data(self.concert_id, ticketType="VIP", quantity=2),
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["amountTotal"], 8750)
        self.assertEqual(response.get_json()["checkoutUrl"], checkout_session["url"])
        create_session.assert_called_once()
        checkout_args = create_session.call_args.kwargs
        self.assertEqual(checkout_args["line_items"][0]["price_data"]["unit_amount"], 4375)
        self.assertEqual(checkout_args["line_items"][0]["quantity"], 2)
        self.assertIn("{CHECKOUT_SESSION_ID}", checkout_args["success_url"])

        pending = self.client.get("/api/reservations").get_json()[0]
        self.assertEqual(pending["paymentStatus"], "pending")
        with patch(
            "concerts_api.stripe.checkout.Session.retrieve",
            return_value={
                "id": "cs_test_example",
                "payment_status": "paid",
                "metadata": {"reservation_id": str(pending["id"])},
            },
        ):
            confirmed = self.client.post(
                "/api/payments/stripe/confirm",
                json={"sessionId": "cs_test_example"},
            )
        self.assertEqual(confirmed.status_code, 200)
        self.assertEqual(confirmed.get_json()["paymentStatus"], "paid")

    def test_stripe_checkout_requires_test_key_and_confirmed_payment(self):
        missing_key = self.client.post(
            "/api/payments/stripe/checkout",
            json=reservation_data(self.concert_id),
        )
        self.assertEqual(missing_key.status_code, 503)
        self.app.config["STRIPE_SECRET_KEY"] = "sk_live_not-allowed"
        live_key = self.client.post(
            "/api/payments/stripe/checkout",
            json=reservation_data(self.concert_id),
        )
        self.assertEqual(live_key.status_code, 503)

        self.app.config["STRIPE_SECRET_KEY"] = "sk_test_example"
        with patch(
            "concerts_api.stripe.checkout.Session.create",
            return_value={"id": "cs_test_unpaid", "url": "https://stripe.test"},
        ):
            self.client.post(
                "/api/payments/stripe/checkout",
                json=reservation_data(self.concert_id),
            )
        pending = self.client.get("/api/reservations").get_json()[0]
        with patch(
            "concerts_api.stripe.checkout.Session.retrieve",
            return_value={
                "id": "cs_test_unpaid",
                "payment_status": "unpaid",
                "metadata": {"reservation_id": str(pending["id"])},
            },
        ):
            unconfirmed = self.client.post(
                "/api/payments/stripe/confirm",
                json={"sessionId": "cs_test_unpaid"},
            )
        self.assertEqual(unconfirmed.status_code, 409)
        self.assertEqual(
            self.client.get("/api/reservations").get_json()[0]["paymentStatus"],
            "pending",
        )

    def test_stripe_webhook_marks_completed_checkout_as_paid(self):
        self.app.config["STRIPE_SECRET_KEY"] = "sk_test_example"
        with patch(
            "concerts_api.stripe.checkout.Session.create",
            return_value={"id": "cs_test_webhook", "url": "https://stripe.test"},
        ):
            self.client.post(
                "/api/payments/stripe/checkout",
                json=reservation_data(self.concert_id),
            )
        self.app.config["STRIPE_WEBHOOK_SECRET"] = "whsec_example"
        with patch(
            "concerts_api.stripe.Webhook.construct_event",
            return_value={
                "type": "checkout.session.completed",
                "data": {
                    "object": {
                        "id": "cs_test_webhook",
                        "payment_status": "paid",
                    }
                },
            },
        ):
            response = self.client.post(
                "/api/payments/stripe/webhook",
                data=b"{}",
                headers={"Stripe-Signature": "test-signature"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.client.get("/api/reservations").get_json()[0]["paymentStatus"],
            "paid",
        )

    def test_existing_database_gets_payment_and_engagement_schema(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            old_database = Path(temporary_directory) / "legacy.db"
            connection = sqlite3.connect(old_database)
            connection.executescript(
                """
                CREATE TABLE concerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    artist TEXT NOT NULL,
                    genre TEXT NOT NULL,
                    venue TEXT NOT NULL,
                    event_date TEXT NOT NULL,
                    description TEXT NOT NULL,
                    price REAL NOT NULL
                );
                CREATE TABLE reservations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    concert_id INTEGER NOT NULL,
                    first_name TEXT NOT NULL,
                    last_name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    ticket_type TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    special_requests TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            connection.execute(
                """
                INSERT INTO concerts
                    (title, artist, genre, venue, event_date, description, price)
                VALUES ('Legacy show', 'Band', 'Rock', 'Hall', '2030-01-01T20:00',
                        'Existing concert', 20)
                """
            )
            connection.commit()
            connection.close()

            database.initialize_database(str(old_database))
            connection = sqlite3.connect(old_database)
            reservation_columns = {
                row[1] for row in connection.execute("PRAGMA table_info(reservations)")
            }
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            concert_count = connection.execute(
                "SELECT COUNT(*) FROM concerts"
            ).fetchone()[0]
            connection.close()

        self.assertIn("payment_status", reservation_columns)
        self.assertIn("stripe_session_id", reservation_columns)
        self.assertIn("concert_likes", tables)
        self.assertIn("concert_comments", tables)
        self.assertEqual(concert_count, 1)

    def test_public_concert_list_details_and_admin_crud(self):
        listed = self.client.get("/api/concerts")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.get_json()), 1)

        updated = self.client.put(
            f"/api/concerts/{self.concert_id}",
            json=concert_data(title="Updated Concert"),
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["title"], "Updated Concert")
        self.assertEqual(self.client.delete(f"/api/concerts/{self.concert_id}").status_code, 204)
        self.assertEqual(self.client.get("/api/concerts").get_json(), [])

    def test_concert_validation_requires_date_time_and_price(self):
        invalid = self.client.post(
            "/api/concerts",
            json=concert_data(
                title="",
                eventDate=(datetime.now() + timedelta(days=30)).date().isoformat(),
                price=-1,
            ),
        )
        self.assertEqual(invalid.status_code, 400)
        errors = " ".join(invalid.get_json()["errors"])
        self.assertIn("Concert title", errors)
        self.assertIn("date and time", errors)
        self.assertIn("Price", errors)

    def test_reservation_requires_and_validates_all_eight_fields(self):
        invalid = self.client.post(
            "/api/reservations",
            json={
                "concertId": "missing",
                "firstName": "..",
                "lastName": "",
                "email": "not-an-email",
                "phone": "abc",
                "ticketType": "Student",
                "quantity": 0,
                "specialRequests": "x" * 301,
            },
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertGreaterEqual(len(invalid.get_json()["errors"]), 8)

    def test_fractional_or_past_concert_reservation_is_rejected(self):
        fractional = self.client.post(
            "/api/reservations",
            json=reservation_data(self.concert_id + 0.5),
        )
        self.assertEqual(fractional.status_code, 400)

        db = database.connect_database(self.app.config["DATABASE_PATH"])
        try:
            cursor = db.execute(
                """
                INSERT INTO concerts
                    (title, artist, genre, venue, event_date, description, price)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "Past concert",
                    "Old band",
                    "Jazz",
                    "Old venue",
                    (datetime.now() - timedelta(days=1)).isoformat(timespec="minutes"),
                    "A show that has already happened.",
                    10,
                ),
            )
            past_concert_id = cursor.lastrowid
            db.commit()
        finally:
            db.close()
        past = self.client.post(
            "/api/reservations", json=reservation_data(past_concert_id)
        )
        self.assertEqual(past.status_code, 400)

    def test_admin_can_create_update_and_delete_reservations(self):
        created = self.client.post(
            "/api/reservations", json=reservation_data(self.concert_id)
        )
        self.assertEqual(created.status_code, 201)
        reservation = created.get_json()
        self.assertEqual(reservation["quantity"], 2)

        updated = self.client.put(
            f"/api/reservations/{reservation['id']}",
            json=reservation_data(
                self.concert_id, firstName="Morgan", quantity=3
            ),
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["firstName"], "Morgan")
        self.assertEqual(updated.get_json()["quantity"], 3)

        self.assertEqual(
            self.client.delete(f"/api/reservations/{reservation['id']}").status_code,
            204,
        )
        self.assertEqual(self.client.get("/api/reservations").get_json(), [])

    def test_deleting_concert_cascades_reservation(self):
        reservation = self.client.post(
            "/api/reservations", json=reservation_data(self.concert_id)
        ).get_json()
        self.assertEqual(self.client.delete(f"/api/concerts/{self.concert_id}").status_code, 204)
        self.assertNotIn(
            reservation["id"],
            [item["id"] for item in self.client.get("/api/reservations").get_json()],
        )


def concert_data(**overrides):
    return {
        "title": "Test Concert",
        "artist": "The Example Band",
        "genre": "Indie",
        "venue": "Main Hall",
        "eventDate": (datetime.now() + timedelta(days=30))
        .replace(second=0, microsecond=0)
        .isoformat(timespec="minutes"),
        "description": "A test concert with live music.",
        "price": 25,
        **overrides,
    }


def reservation_data(concert_id, **overrides):
    return {
        "concertId": concert_id,
        "firstName": "Taylor",
        "lastName": "Morgan",
        "email": "taylor@example.com",
        "phone": "+1 555 123 4567",
        "ticketType": "General",
        "quantity": 2,
        "specialRequests": "Please seat us together.",
        **overrides,
    }


if __name__ == "__main__":
    unittest.main()
