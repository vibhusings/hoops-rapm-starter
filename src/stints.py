
import argparse
import ast
import pandas as pd
import numpy as np
from .utils import sqlite_conn, to_parquet
from .config import DEFAULT_SEASON

def parse_margin(val):
    # SCOREMARGIN is from HOME perspective; e.g., "5", "-2", "TIE", or NaN
    if pd.isna(val):
        return np.nan
    s = str(val).strip().upper()
    if s == "TIE":
        return 0
    try:
        return int(s)
    except Exception:
        try:
            return float(s)
        except Exception:
            return np.nan

def build_stints():
    with sqlite_conn() as conn:
        pbp = pd.read_sql("SELECT * FROM pbp ORDER BY GAME_ID, PERIOD, EVENTNUM", conn)
        box = pd.read_sql("SELECT * FROM box", conn)

    # Parse score margin (home perspective) for each event
    if "SCOREMARGIN" in pbp.columns:
        pbp["MARGIN"] = pbp["SCOREMARGIN"].apply(parse_margin)
    else:
        # Fallback: parse pbp['SCORE'] like "85 - 83" as HOME - AWAY (common in nba_api)
        def parse_score(score):
            if pd.isna(score): return (np.nan, np.nan)
            try:
                a, b = str(score).split("-")
                a, b = int(a.strip()), int(b.strip())
                # Heuristic: treat right-hand side as HOME (typical in NBA API), so margin = right - left
                return a, b
            except Exception:
                return (np.nan, np.nan)
        tmp = pbp["SCORE"].apply(parse_score).apply(pd.Series)
        pbp["SCORE_L"], pbp["SCORE_R"] = tmp[0], tmp[1]
        pbp["MARGIN"] = pbp["SCORE_R"] - pbp["SCORE_L"]

    # starters per team per game
    starters = box[box["START_POSITION"].fillna("")!=""][["GAME_ID","TEAM_ID","PLAYER_ID","PLAYER_NAME"]]
    stints = []
    for gid, gdf in pbp.groupby("GAME_ID", sort=False):
        gstar = starters[starters["GAME_ID"]==gid]
        if gstar.empty:  # skip games lacking starters
            continue
        teams = gstar["TEAM_ID"].unique()
        if len(teams) != 2:
            continue
        on_court = {int(tid): set(gstar[gstar["TEAM_ID"]==tid]["PLAYER_ID"].astype(int).tolist()) for tid in teams}
        last_evnum = None
        last_period = 1
        last_sig = tuple(sorted((int(tid), tuple(sorted(map(int, plist)))) for tid, plist in on_court.items()))

        for _, ev in gdf.iterrows():
            period = int(ev["PERIOD"])
            evnum = int(ev["EVENTNUM"])
            # close stint at period change
            if period != last_period:
                if last_evnum is not None:
                    stints.append({"GAME_ID": gid, "PERIOD": last_period, "START_EVENT": last_evnum, "END_EVENT": evnum-1, "LINEUP_SIG": str(last_sig)})
                last_period = period
                last_evnum = evnum
                last_sig = tuple(sorted((int(tid), tuple(sorted(map(int, plist)))) for tid, plist in on_court.items()))
            # substitutions (EVENTMSGTYPE 8)
            if int(ev["EVENTMSGTYPE"]) == 8:
                if last_evnum is not None:
                    stints.append({"GAME_ID": gid, "PERIOD": period, "START_EVENT": last_evnum, "END_EVENT": evnum-1, "LINEUP_SIG": str(last_sig)})
                last_evnum = evnum
                team_id = int(ev["PLAYER1_TEAM_ID"]) if pd.notna(ev["PLAYER1_TEAM_ID"]) else None
                out_pid = int(ev["PLAYER1_ID"]) if pd.notna(ev["PLAYER1_ID"]) else None
                in_pid = int(ev["PLAYER2_ID"]) if pd.notna(ev["PLAYER2_ID"]) else None
                if team_id in on_court:
                    if out_pid in on_court[team_id]:
                        on_court[team_id].remove(out_pid)
                    if in_pid is not None:
                        on_court[team_id].add(in_pid)
                last_sig = tuple(sorted((int(tid), tuple(sorted(map(int, plist)))) for tid, plist in on_court.items()))
        # close final stint for game
        if last_evnum is not None:
            stints.append({"GAME_ID": gid, "PERIOD": last_period, "START_EVENT": last_evnum, "END_EVENT": int(gdf["EVENTNUM"].max()), "LINEUP_SIG": str(last_sig)})

    st = pd.DataFrame(stints).sort_values(["GAME_ID","PERIOD","START_EVENT"]).reset_index(drop=True)

    # compute delta in HOME margin within stint
    def stint_delta_margin(row):
        s = pbp[(pbp["GAME_ID"]==row["GAME_ID"]) & (pbp["EVENTNUM"].between(row["START_EVENT"], row["END_EVENT"]))][["MARGIN"]].copy()
        s["MARGIN"] = s["MARGIN"].ffill()
        start = s["MARGIN"].dropna().iloc[0] if s["MARGIN"].notna().any() else 0
        end = s["MARGIN"].dropna().iloc[-1] if s["MARGIN"].notna().any() else 0
        return end - start

    st["DELTA_PTS"] = st.apply(stint_delta_margin, axis=1)

    # crude stint length (event counts) → proxy possessions share
    st["STINT_LEN"] = st["END_EVENT"] - st["START_EVENT"] + 1
    st["POSS_STINT"] = st.groupby("GAME_ID")["STINT_LEN"].transform(lambda x: x / x.sum()) * 100.0

    with sqlite_conn() as conn:
        st.to_sql("stints", conn, if_exists="replace", index=False)
    to_parquet(st, f"data/stints.parquet")
    print(f"Built {len(st)} stints.")
    return st

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default=DEFAULT_SEASON)  # season tag only
    args = ap.parse_args()
    build_stints()

if __name__ == "__main__":
    main()
