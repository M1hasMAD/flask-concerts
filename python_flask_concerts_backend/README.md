# LiveStage concerts backend

This independent Flask API and SQLite database serve the LiveStage concert frontend. Concerts and ticket reservations are stored in `model/concerts.db`.

```bash
python3 -m pip install -r requirements.txt
cp -n .env.example .env
# Open .env and add your Stripe test-mode secret and webhook signing keys
python3 api_app.py
```

The API listens at <http://127.0.0.1:5002>. Concert endpoints use `/api/concerts`; reservations use `/api/reservations`.
Checkout uses Stripe test mode and charges the listed ticket price (VIP tickets cost 1.75× the listed price) in USD. Use test API keys from your Stripe dashboard; never put secret keys in frontend code or commit them. For local webhook testing, run `stripe listen --forward-to localhost:5002/api/payments/stripe/webhook` and use the signing secret printed by Stripe CLI. Test card: `4242 4242 4242 4242`, any future expiry date, and any CVC.
The backend loads `.env` from its own directory. Keep that file local; `.env.example` is a safe template.

Likes are stored per browser using a local identifier, and comments are public. The concert manager remains a local educational demo without authentication. Do not expose it publicly.

Run backend tests from the project root:

```bash
python3 -m unittest discover -s python_flask_concerts_backend/tests -v
```
