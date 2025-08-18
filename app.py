
import pandas as pd
import streamlit as st
import plotly.express as px
from src.utils import sqlite_conn

st.set_page_config(page_title="Hoops RAPM Starter", layout="wide")
st.title("🏀 Hoops RAPM Starter — Ridge RAPM")

@st.cache_data
def load_tables():
    with sqlite_conn() as conn:
        try:
            rapm = pd.read_sql("SELECT * FROM rapm", conn)
        except Exception:
            rapm = pd.DataFrame(columns=["PLAYER_ID","PLAYER_NAME","RAPM_per100"])
        try:
            games = pd.read_sql("SELECT * FROM games", conn)
        except Exception:
            games = pd.DataFrame()
    return rapm, games

rapm, games = load_tables()

st.subheader("Player RAPM (per 100 possessions, ridge)")
if rapm.empty:
    st.info("Train RAPM first: `python -m src.rapm` (after ETL and stints).")
else:
    q = st.text_input("Filter by player name", "")
    df = rapm.copy()
    if q.strip():
        df = df[df["PLAYER_NAME"].str.contains(q, case=False, na=False)]
    fig = px.bar(df.sort_values("RAPM_per100", ascending=False).head(30),
                 x="RAPM_per100", y="PLAYER_NAME", orientation="h",
                 title="Top RAPM (sample)")
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Recently Pulled Games")
st.dataframe(games.tail(10))
