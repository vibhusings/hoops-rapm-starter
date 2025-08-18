
import os
import sqlite3
from contextlib import contextmanager
import pandas as pd
from .config import DATA_DIR, SQLITE_PATH

os.makedirs(DATA_DIR, exist_ok=True)

@contextmanager
def sqlite_conn(path=SQLITE_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        yield conn
    finally:
        conn.commit()
        conn.close()

def to_parquet(df: pd.DataFrame, path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_parquet(path, index=False)
