# LiveStage concerts

This project contains a Flask API and Angular frontend. Concert data and reservations are stored in `python_flask_concerts_backend/model/concerts.db`.

Install dependencies once:

```bash
python3 -m pip install -r python_flask_concerts_backend/requirements.txt
npm --prefix python_flask_concerts_frontend install
```

From the project root, start the API and frontend together:

```bash
cp -n python_flask_concerts_backend/.env.example python_flask_concerts_backend/.env
# Add your Stripe test keys to python_flask_concerts_backend/.env
bash start.sh
```

The frontend is at <http://localhost:4300> and the API listens on port 5002. Press Ctrl+C to stop both servers. If either port is occupied, stop the existing server using that port first.

The app includes Stripe test-mode checkout, concert search, likes, comments, and infinite scrolling. Create `python_flask_concerts_backend/.env` from `.env.example` and fill it with Stripe test-mode keys beginning with `sk_test_`; live keys are rejected. The local `.env` file is ignored by Git. See [the backend README](./python_flask_concerts_backend/README.md) for Stripe CLI setup and test card details.

See [the backend README](./python_flask_concerts_backend/README.md) for individual API commands. The concert administration pages are a local educational demo without authentication. Do not expose them publicly.
