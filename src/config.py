"""Project-wide configuration and path resolution."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# --- Project root ---
ROOT = Path(__file__).resolve().parent.parent

# --- Data paths ---
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"

# --- Database ---
# Override with ECOMMERCE_DB_PATH (e.g. in .env) to point at a different SQLite file.
DATABASE_PATH = Path(os.getenv("ECOMMERCE_DB_PATH", ROOT / "ecommerce.db"))
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"
