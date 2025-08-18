
import argparse
import ast
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from .utils import sqlite_conn, to_parquet
from .config import DEFAULT_SEASON

def parse_sig(sig: str):
    # "[(TEAM_ID, (p1,p2,p3,p4,p5)), (TEAM_ID2,(...))]"
    return [(int(t), tuple(int(x) for x in players)) for (t, players) in ast.literal_eval(sig)]

def build_design(stints: pd.DataFrame, player_index: pd.Index):
    X = np.zeros((len(stints), len(player_index)), dtype=np.float32)
    for i, sig in enumerate(stints["LINEUP_SIG"]):
        teams = parse_sig(sig)
        if len(teams) != 2:
            continue
        # Sort by TEAM_ID just to be deterministic; treat smaller TEAM_ID as away, larger as home
        teams = sorted(teams, key=lambda x: x[0])
        away_players, home_players = teams[0][1], teams[1][1]
        for pid in home_players:
            if pid in player_index:
                X[i, player_index.get_loc(pid)] += 1.0
        for pid in away_players:
            if pid in player_index:
                X[i, player_index.get_loc(pid)] -= 1.0
    return X

def train(alpha: float, season: str):
    with sqlite_conn() as conn:
        st = pd.read_sql("SELECT * FROM stints", conn)
        box = pd.read_sql("SELECT DISTINCT PLAYER_ID, PLAYER_NAME FROM box", conn)

    # Target: net points per 100 possessions from HOME perspective within stint
    y = st["DELTA_PTS"].fillna(0).values.astype(float) * (100.0 / np.clip(st["POSS_STINT"].values.astype(float), 1e-6, None))

    players = box["PLAYER_ID"].dropna().astype(int)
    pindex = pd.Index(players.unique())

    X = build_design(st, pindex)

    model = Ridge(alpha=alpha, fit_intercept=False)
    model.fit(X, y)
    coefs = pd.DataFrame({"PLAYER_ID": pindex, "RAPM_per100": model.coef_})
    out = coefs.merge(box.drop_duplicates(), on="PLAYER_ID", how="left").sort_values("RAPM_per100", ascending=False)

    with sqlite_conn() as conn:
        out.to_sql("rapm", conn, if_exists="replace", index=False)
    to_parquet(out, f"data/rapm.parquet")
    print(out.head(15))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default=DEFAULT_SEASON)
    ap.add_argument("--alpha", type=float, default=200.0)
    args = ap.parse_args()
    train(args.alpha, args.season)

if __name__ == "__main__":
    main()
