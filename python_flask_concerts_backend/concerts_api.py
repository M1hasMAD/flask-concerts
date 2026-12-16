import math
import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from flask import Blueprint, current_app, jsonify, request
import stripe

from model import concert_repository

concerts_api = Blueprint("concerts_api", __name__)
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
PHONE_PATTERN = re.compile(r"\+?[0-9][0-9\s().-]{6,19}")
CONCERT_FIELDS = {
    "title": (120, "Concert title"),
    "artist": (120, "Artist"),
    "genre": (60, "Genre"),
    "venue": (120, "Venue"),
    "description": (1000, "Description"),
}
RESERVATION_TEXT_FIELDS = {
    "firstName": ("first_name", 80, "First name"),
    "lastName": ("last_name", 80, "Last name"),
    "email": ("email", 160, "Email"),
    "phone": ("phone", 30, "Phone"),
}


@concerts_api.get("/concerts")
def list_concerts():
    return jsonify(
        [
            concert_to_json(row)
            for row in concert_repository.get_concerts(
                database_path(),
                upcoming_only=request.args.get("includePast", "").lower() != "true",
            )
        ]
    )


@concerts_api.get("/concerts/feed")
def concert_feed():
    try:
        page = int(request.args.get("page", "1"))
        page_size = int(request.args.get("pageSize", "6"))
    except ValueError:
        return jsonify(error="Page and page size must be whole numbers."), 400
    if page < 1 or not 1 <= page_size <= 50:
        return jsonify(error="Page must be positive and page size must be 1–50."), 400

    client_id = request.args.get("clientId", "")
    if client_id and not valid_client_id(client_id):
        return jsonify(error="Client ID is invalid."), 400
    search = request.args.get("q", "").strip()[:100]
    rows, total = concert_repository.get_concert_feed(
        search, client_id, page, page_size, database_path()
    )
    return jsonify(
        items=[concert_to_json(row, include_engagement=True) for row in rows],
        page=page,
        pageSize=page_size,
        total=total,
        hasMore=page * page_size < total,
    )


@concerts_api.get("/concerts/<int:concert_id>")
def get_concert(concert_id):
    concert = concert_repository.get_concert(concert_id, database_path())
    if concert is None:
        return jsonify(error="Concert not found."), 404
    return jsonify(concert_to_json(concert))


@concerts_api.get("/concerts/<int:concert_id>/comments")
def list_comments(concert_id):
    if concert_repository.get_concert(concert_id, database_path()) is None:
        return jsonify(error="Concert not found."), 404
    return jsonify(
        [comment_to_json(comment) for comment in
         concert_repository.get_concert_comments(concert_id, database_path())]
    )


@concerts_api.post("/concerts/<int:concert_id>/comments")
def create_comment(concert_id):
    if concert_repository.get_concert(concert_id, database_path()) is None:
        return jsonify(error="Concert not found."), 404
    payload = json_payload()
    display_name = payload.get("displayName")
    content = payload.get("content")
    errors = []
    if not isinstance(display_name, str) or not display_name.strip():
        errors.append("Name is required.")
    elif len(display_name.strip()) > 80:
        errors.append("Name must be 80 characters or fewer.")
    if not isinstance(content, str) or not content.strip():
        errors.append("Comment is required.")
    elif len(content.strip()) > 500:
        errors.append("Comment must be 500 characters or fewer.")
    if errors:
        return jsonify(errors=errors), 400
    comment = concert_repository.save_concert_comment(
        concert_id,
        display_name.strip(),
        content.strip(),
        database_path(),
    )
    return jsonify(comment_to_json(comment)), 201


@concerts_api.post("/concerts/<int:concert_id>/likes")
def like_concert(concert_id):
    return set_like(concert_id, True)


@concerts_api.delete("/concerts/<int:concert_id>/likes")
def unlike_concert(concert_id):
    return set_like(concert_id, False)


@concerts_api.post("/concerts")
def create_concert():
    concert, errors = validate_concert(json_payload())
    if errors:
        return jsonify(errors=errors), 400
    concert_id = concert_repository.save_concert(concert, database_path=database_path())
    return jsonify(concert_to_json(concert_repository.get_concert(
        concert_id, database_path()
    ))), 201


@concerts_api.put("/concerts/<int:concert_id>")
def update_concert(concert_id):
    concert, errors = validate_concert(json_payload())
    if errors:
        return jsonify(errors=errors), 400
    updated_id = concert_repository.save_concert(
        concert, concert_id=concert_id, database_path=database_path()
    )
    if updated_id is None:
        return jsonify(error="Concert not found."), 404
    return jsonify(concert_to_json(concert_repository.get_concert(
        concert_id, database_path()
    )))


@concerts_api.delete("/concerts/<int:concert_id>")
def remove_concert(concert_id):
    if not concert_repository.delete_concert(concert_id, database_path()):
        return jsonify(error="Concert not found."), 404
    return "", 204


@concerts_api.get("/reservations")
def list_reservations():
    raw_concert_id = request.args.get("concertId")
    concert_id = None
    if raw_concert_id is not None:
        try:
            concert_id = int(raw_concert_id)
        except ValueError:
            return jsonify(error="Concert ID must be a whole number."), 400
        if concert_id < 1:
            return jsonify(error="Concert ID must be positive."), 400
        if concert_repository.get_concert(concert_id, database_path()) is None:
            return jsonify(error="Concert not found."), 404
    return jsonify(
        [
            reservation_to_json(row)
            for row in concert_repository.get_reservations(
                database_path(), concert_id=concert_id
            )
        ]
    )


@concerts_api.post("/reservations")
def create_reservation():
    reservation, errors = validate_reservation(json_payload())
    if errors:
        return jsonify(errors=errors), 400
    reservation_id = concert_repository.save_reservation(
        reservation, database_path=database_path()
    )
    row = next(
        item
        for item in concert_repository.get_reservations(database_path())
        if item["id"] == reservation_id
    )
    return jsonify(reservation_to_json(row)), 201


@concerts_api.post("/payments/stripe/checkout")
def create_stripe_checkout():
    secret_key = current_app.config["STRIPE_SECRET_KEY"]
    if not isinstance(secret_key, str) or not secret_key.startswith("sk_test_"):
        return jsonify(error="A Stripe test-mode secret key (sk_test_...) is required."), 503

    reservation, errors = validate_reservation(json_payload())
    if errors:
        return jsonify(errors=errors), 400
    concert = concert_repository.get_concert(
        reservation["concert_id"], database_path()
    )
    unit_price = Decimal(str(concert["price"]))
    if reservation["ticket_type"] == "VIP":
        unit_price *= Decimal("1.75")
    unit_amount = int(
        (unit_price * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    )
    if unit_amount < 50:
        return jsonify(error="The ticket price must be at least $0.50 for Stripe."), 400

    reservation_id = concert_repository.save_reservation(
        reservation, database_path=database_path(), payment_status="pending"
    )
    base_url = current_app.config["FRONTEND_BASE_URL"].rstrip("/")
    try:
        session = stripe.checkout.Session.create(
            api_key=secret_key,
            mode="payment",
            payment_method_types=["card"],
            customer_email=reservation["email"],
            client_reference_id=str(reservation_id),
            metadata={"reservation_id": str(reservation_id)},
            line_items=[
                {
                    "price_data": {
                        "currency": "usd",
                        "product_data": {
                            "name": f"{concert['title']} - {reservation['ticket_type']} ticket"
                        },
                        "unit_amount": unit_amount,
                    },
                    "quantity": reservation["quantity"],
                }
            ],
            success_url=(
                f"{base_url}/payment/success"
                "?session_id={CHECKOUT_SESSION_ID}"
            ),
            cancel_url=f"{base_url}/payment/cancel",
        )
    except stripe.StripeError:
        concert_repository.delete_reservation(reservation_id, database_path())
        current_app.logger.exception("Stripe Checkout session creation failed")
        return jsonify(error="Could not start Stripe Checkout. Please try again."), 502

    checkout_url = stripe_value(session, "url")
    session_id = stripe_value(session, "id")
    if not checkout_url or not session_id:
        concert_repository.delete_reservation(reservation_id, database_path())
        current_app.logger.error("Stripe Checkout returned no session ID or URL")
        return jsonify(error="Stripe did not return a usable checkout session."), 502

    concert_repository.set_reservation_stripe_session(
        reservation_id, session_id, database_path()
    )
    return jsonify(
        checkoutUrl=checkout_url,
        amountTotal=unit_amount * reservation["quantity"],
        currency="usd",
    ), 201


@concerts_api.post("/payments/stripe/confirm")
def confirm_stripe_payment():
    secret_key = current_app.config["STRIPE_SECRET_KEY"]
    if not isinstance(secret_key, str) or not secret_key.startswith("sk_test_"):
        return jsonify(error="A Stripe test-mode secret key (sk_test_...) is required."), 503
    session_id = json_payload().get("sessionId")
    if not isinstance(session_id, str) or not session_id.strip():
        return jsonify(error="A Stripe session ID is required."), 400

    try:
        session = stripe.checkout.Session.retrieve(
            session_id.strip(), api_key=secret_key
        )
    except stripe.StripeError:
        current_app.logger.exception("Stripe Checkout session retrieval failed")
        return jsonify(error="Could not verify the payment with Stripe."), 502
    reservation = concert_repository.get_reservation_by_stripe_session(
        session_id.strip(), database_path()
    )
    metadata = stripe_value(session, "metadata", {})
    if reservation is None or str(stripe_value(metadata, "reservation_id", "")) != str(
        reservation["id"]
    ):
        return jsonify(error="Reservation for this payment was not found."), 404
    if stripe_value(session, "payment_status") != "paid":
        return jsonify(error="Stripe has not confirmed this payment yet."), 409

    concert_repository.set_payment_status_by_session(
        session_id.strip(), "paid", database_path()
    )
    reservation = concert_repository.get_reservation_by_stripe_session(
        session_id.strip(), database_path()
    )
    return jsonify(reservation_to_json(reservation))


@concerts_api.post("/payments/stripe/webhook")
def stripe_webhook():
    webhook_secret = current_app.config["STRIPE_WEBHOOK_SECRET"]
    if not webhook_secret:
        return jsonify(error="Stripe webhook signing secret is not configured."), 503
    signature = request.headers.get("Stripe-Signature", "")
    try:
        event = stripe.Webhook.construct_event(
            request.get_data(), signature, webhook_secret
        )
    except (ValueError, stripe.SignatureVerificationError):
        return jsonify(error="Invalid Stripe webhook signature or payload."), 400

    event_type = stripe_value(event, "type")
    session = stripe_value(stripe_value(event, "data", {}), "object", {})
    session_id = stripe_value(session, "id")
    metadata = stripe_value(session, "metadata", {})
    raw_reservation_id = stripe_value(metadata, "reservation_id")
    try:
        reservation_id = int(raw_reservation_id)
    except (TypeError, ValueError):
        reservation_id = None
    if event_type in {"checkout.session.completed", "checkout.session.async_payment_succeeded"}:
        if event_type.endswith("async_payment_succeeded") or stripe_value(
            session, "payment_status"
        ) == "paid":
            concert_repository.set_payment_status_by_session(
                session_id, "paid", database_path(), reservation_id
            )
    elif event_type in {
        "checkout.session.async_payment_failed",
        "checkout.session.expired",
    } and session_id:
        concert_repository.set_payment_status_by_session(
            session_id, "failed", database_path(), reservation_id
        )
    return jsonify(received=True)


@concerts_api.put("/reservations/<int:reservation_id>")
def update_reservation(reservation_id):
    reservation, errors = validate_reservation(json_payload(), allow_past=True)
    if errors:
        return jsonify(errors=errors), 400
    updated_id = concert_repository.save_reservation(
        reservation,
        reservation_id=reservation_id,
        database_path=database_path(),
    )
    if updated_id is None:
        return jsonify(error="Reservation not found."), 404
    row = next(
        item
        for item in concert_repository.get_reservations(database_path())
        if item["id"] == reservation_id
    )
    return jsonify(reservation_to_json(row))


@concerts_api.delete("/reservations/<int:reservation_id>")
def remove_reservation(reservation_id):
    if not concert_repository.delete_reservation(reservation_id, database_path()):
        return jsonify(error="Reservation not found."), 404
    return "", 204


def database_path():
    return current_app.config["DATABASE_PATH"]


def json_payload():
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def valid_client_id(client_id):
    return isinstance(client_id, str) and re.fullmatch(
        r"[A-Za-z0-9_-]{8,64}", client_id
    ) is not None


def set_like(concert_id, liked):
    if concert_repository.get_concert(concert_id, database_path()) is None:
        return jsonify(error="Concert not found."), 404
    client_id = json_payload().get("clientId")
    if not valid_client_id(client_id):
        return jsonify(error="A valid client ID is required."), 400
    count = concert_repository.set_concert_like(
        concert_id, client_id, liked, database_path()
    )
    return jsonify(likesCount=count, liked=liked)


def validate_concert(payload):
    concert = {}
    errors = []
    for field, (maximum, label) in CONCERT_FIELDS.items():
        value = payload.get(field)
        if not isinstance(value, str):
            value = ""
        concert[field] = value.strip()
        if not concert[field]:
            errors.append(f"{label} is required.")
        elif len(concert[field]) > maximum:
            errors.append(f"{label} must be {maximum} characters or fewer.")

    raw_date = payload.get("eventDate")
    event_date = raw_date.strip() if isinstance(raw_date, str) else ""
    try:
        if "T" not in event_date and " " not in event_date:
            raise ValueError
        parsed_date = datetime.fromisoformat(event_date)
        if not is_future(parsed_date):
            errors.append("Concert date must be in the future.")
        concert["event_date"] = event_date
    except ValueError:
        concert["event_date"] = ""
        errors.append("Enter a valid concert date and time.")

    raw_price = payload.get("price")
    try:
        if isinstance(raw_price, bool):
            raise ValueError
        price = float(raw_price)
        if not math.isfinite(price) or price < 0:
            raise ValueError
        concert["price"] = round(price, 2)
    except (TypeError, ValueError):
        concert["price"] = None
        errors.append("Price must be a valid non-negative amount.")
    return concert, errors


def validate_reservation(payload, allow_past=False):
    reservation = {}
    errors = []
    raw_concert_id = payload.get("concertId")
    try:
        if isinstance(raw_concert_id, bool):
            raise ValueError
        if isinstance(raw_concert_id, int):
            concert_id = raw_concert_id
        elif isinstance(raw_concert_id, float) and math.isfinite(raw_concert_id):
            if not raw_concert_id.is_integer():
                raise ValueError
            concert_id = int(raw_concert_id)
        elif isinstance(raw_concert_id, str) and re.fullmatch(
            r"[0-9]+", raw_concert_id.strip()
        ):
            concert_id = int(raw_concert_id)
        else:
            raise ValueError
        if concert_id < 1:
            raise ValueError
        concert = concert_repository.get_concert(concert_id, database_path())
        if concert is None:
            errors.append("Choose an existing concert.")
        elif not allow_past and not concert_repository.is_upcoming(
            datetime.fromisoformat(concert["event_date"])
        ):
            errors.append("Tickets are only available for upcoming concerts.")
        reservation["concert_id"] = concert_id
    except (TypeError, ValueError):
        reservation["concert_id"] = 0
        errors.append("Choose an existing concert.")

    for public_field, (field, maximum, label) in RESERVATION_TEXT_FIELDS.items():
        value = payload.get(public_field)
        value = value.strip() if isinstance(value, str) else ""
        reservation[field] = value
        if not value:
            errors.append(f"{label} is required.")
        elif len(value) > maximum:
            errors.append(f"{label} must be {maximum} characters or fewer.")

    for field in ("first_name", "last_name"):
        value = reservation[field]
        if value and (
            len(value) < 2
            or not any(character.isalpha() for character in value)
            or not all(character.isalpha() or character in " '-." for character in value)
        ):
            errors.append(f"{field.replace('_', ' ').capitalize()} contains invalid characters.")
    if reservation["email"] and not EMAIL_PATTERN.fullmatch(reservation["email"]):
        errors.append("Enter a valid email address.")
    if reservation["phone"] and not PHONE_PATTERN.fullmatch(reservation["phone"]):
        errors.append("Enter a valid phone number.")

    ticket_type = payload.get("ticketType")
    reservation["ticket_type"] = ticket_type if ticket_type in {"General", "VIP"} else ""
    if not reservation["ticket_type"]:
        errors.append("Choose General or VIP ticket type.")

    raw_quantity = payload.get("quantity")
    try:
        if isinstance(raw_quantity, bool):
            raise ValueError
        quantity = int(raw_quantity)
        if str(raw_quantity).strip() != str(quantity) or not 1 <= quantity <= 10:
            raise ValueError
        reservation["quantity"] = quantity
    except (TypeError, ValueError):
        reservation["quantity"] = 0
        errors.append("Ticket quantity must be a whole number between 1 and 10.")

    requests = payload.get("specialRequests", "")
    if not isinstance(requests, str):
        requests = ""
        errors.append("Special requests must be text.")
    requests = requests.strip()
    if len(requests) > 300:
        errors.append("Special requests must be 300 characters or fewer.")
    reservation["special_requests"] = requests
    return reservation, errors


def is_future(value):
    now = datetime.now(value.tzinfo) if value.tzinfo else datetime.now()
    return value > now


def concert_to_json(concert, include_engagement=False):
    event_date = datetime.fromisoformat(concert["event_date"])
    result = {
        "id": concert["id"],
        "title": concert["title"],
        "artist": concert["artist"],
        "genre": concert["genre"],
        "venue": concert["venue"],
        "eventDate": concert["event_date"],
        "description": concert["description"],
        "price": concert["price"],
        "isUpcoming": concert_repository.is_upcoming(event_date),
    }
    if include_engagement:
        result["likesCount"] = concert["like_count"]
        result["liked"] = bool(concert["liked"])
    return result


def reservation_to_json(reservation):
    return {
        "id": reservation["id"],
        "concertId": reservation["concert_id"],
        "concertTitle": reservation["concert_title"],
        "firstName": reservation["first_name"],
        "lastName": reservation["last_name"],
        "email": reservation["email"],
        "phone": reservation["phone"],
        "ticketType": reservation["ticket_type"],
        "quantity": reservation["quantity"],
        "specialRequests": reservation["special_requests"],
        "createdAt": reservation["created_at"],
        "paymentStatus": reservation["payment_status"],
    }


def comment_to_json(comment):
    return {
        "id": comment["id"],
        "concertId": comment["concert_id"],
        "displayName": comment["display_name"],
        "content": comment["content"],
        "createdAt": comment["created_at"],
    }


def stripe_value(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)
