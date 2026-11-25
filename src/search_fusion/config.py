"""Parameters from config.toml. Keys and the database connection come from .env."""

import os
import tomllib
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

with open(ROOT / "config.toml", "rb") as f:
    CONFIG = tomllib.load(f)


def data_dir():
    """Where screenshots and HTML files go. Relative paths are kept relative in the database."""
    return Path(CONFIG["internet"]["data_dir"])


def connection_string():
    value = os.environ.get("DB_CONNECTION")
    if not value:
        raise RuntimeError("DB_CONNECTION is missing in .env")
    return value
