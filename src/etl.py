
import argparse
import time
from tqdm import tqdm
import pandas as pd
from nba_api.stats.endpoints import leaguegamefinder, playbyplayv2, boxscoretraditionalv2
from nba_api.stats.library.parameters import SeasonTypeAllStar
from .config import DEFAULT_SEASON, RATE_LIMIT_SLEEP
from .utils import sqlite_conn, to_parquet

def fetch_games(season: str, team_id: int = None, limit_games: int = None):
    gf = leaguegamefinder.LeagueGameFinder(
        season_nullable=season, season_type_nullable=SeasonTypeAllStar.regular
    ).get_data_frames()[0]
    if team_id:
        gf = gf[gf["TEAM_ID"] == team_id]
    gf = gf.sort_values("GAME_DATE").reset_index(drop=True)
    if limit_games:
        gf = gf.head(limit_games)
    return gf

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default=DEFAULT_SEASON)
    ap.add_argument("--team_id", type=int, default=None)
    ap.add_argument("--limit_games", type=int, default=20)
    args = ap.parse_args()

    games = fetch_games(args.season, args.team_id, args.limit_games)

    all_pbp, all_box = [], []
    for _, row in tqdm(games.iterrows(), total=len(games), desc="Games"):
        gid = row["GAME_ID"]
        time.sleep(RATE_LIMIT_SLEEP)
        pbp = playbyplayv2.PlayByPlayV2(game_id=gid).get_data_frames()[0]
        pbp["GAME_ID"] = gid
        all_pbp.append(pbp)

        time.sleep(RATE_LIMIT_SLEEP)
        box = boxscoretraditionalv2.BoxScoreTraditionalV2(game_id=gid).get_data_frames()[0]
        box["GAME_ID"] = gid
        all_box.append(box)

    pbp_df = pd.concat(all_pbp, ignore_index=True) if all_pbp else pd.DataFrame()
    box_df = pd.concat(all_box, ignore_index=True) if all_box else pd.DataFrame()

    with sqlite_conn() as conn:
        games.to_sql("games", conn, if_exists="replace", index=False)
        pbp_df.to_sql("pbp", conn, if_exists="replace", index=False)
        box_df.to_sql("box", conn, if_exists="replace", index=False)

    to_parquet(pbp_df, f"data/{args.season}_pbp.parquet")
    to_parquet(box_df, f"data/{args.season}_box.parquet")
    print(f"Saved {len(games)} games, {len(pbp_df)} pbp rows.")

if __name__ == "__main__":
    main()
