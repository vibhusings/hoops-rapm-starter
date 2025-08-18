
import os

DATA_DIR = os.environ.get("DATA_DIR", "data")
SQLITE_PATH = os.environ.get("SQLITE_PATH", f"{DATA_DIR}/nba.db")
DEFAULT_SEASON = os.environ.get("SEASON", "2023-24")
RATE_LIMIT_SLEEP = float(os.environ.get("RATE_LIMIT_SLEEP", "0.7"))
