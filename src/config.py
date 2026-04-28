"""Project-wide configuration and path resolution."""

from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# --- Project root ---
ROOT = Path(__file__).resolve().parent.parent

# --- Data paths ---
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"

# --- Database ---
DATABASE_URL = f"sqlite:///{ROOT / 'ecommerce.db'}"
