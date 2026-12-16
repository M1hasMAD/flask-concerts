import os
from pathlib import Path

from flask import Flask, jsonify
from dotenv import load_dotenv

from concerts_api import concerts_api
from model import database


load_dotenv(Path(__file__).with_name(".env"), override=False)

def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE_PATH=database.DATABASE_PATH,
                STRIPE_SECRET_KEY=os.environ.get("STRIPE_SECRET_KEY", ""),
                STRIPE_WEBHOOK_SECRET=os.environ.get("STRIPE_WEBHOOK_SECRET", ""),
        FRONTEND_BASE_URL=os.environ.get(
            "FRONTEND_BASE_URL", "http://localhost:4300"
        ),
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(os.path.dirname(app.config["DATABASE_PATH"]), exist_ok=True)
    database.initialize_database(app.config["DATABASE_PATH"])
    app.register_blueprint(concerts_api, url_prefix="/api")

    @app.get("/")
    def health():
        return jsonify(status="ok", service="LiveStage Concert API")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(port=5002)
