"""The web GUI: Flask serves the Vue page and a JSON API. Data goes through the database only."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from flask import Flask
from flask.json.provider import DefaultJSONProvider


class JSON(DefaultJSONProvider):
    """Dates as ISO text in local time, and money as numbers."""

    @staticmethod
    def default(o):
        if isinstance(o, datetime):
            return o.isoformat(timespec="seconds")
        if isinstance(o, date):
            return o.isoformat()
        if isinstance(o, Decimal):
            return float(o)
        return DefaultJSONProvider.default(o)


def create_app():
    app = Flask(__name__, static_folder=str(Path(__file__).parent / "static"), static_url_path="/static")
    app.json_provider_class = JSON
    app.json = JSON(app)

    from .api import api

    app.register_blueprint(api)

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/favicon.ico")
    def favicon():
        return app.send_static_file("logo.svg")

    return app
