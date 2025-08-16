# hoops-rapm-starter


**Stack:** `nba_api` → SQLite → Pandas → scikit-learn → Streamlit

## Quickstart
```bash
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**ETL** (example: Warriors 2023–24, first 20 games):
```bash
python -m src.etl --season 2023-24 --team_id 1610612744 --limit_games 20
```

**Build stints** (substitution/period bounded segments):
```bash
python -m src.stints --season 2023-24
```

**Train RAPM** (ridge; alpha is the regularization strength):
```bash
python -m src.rapm --season 2023-24 --alpha 200.0
```

**Explore dashboard**:
```bash
streamlit run app.py
```

## Notes
- Uses **SQLite** for storage at `data/nba.db` plus parquet artifacts.
- Stint possession weighting is approximated by event-share × 100 possessions per game (simple, fast). You can replace with true possession counts later.
- RAPM design matrix: +1 for home on-court players, −1 for away.
- PBP score deltas computed via `SCOREMARGIN` (home perspective).

## Structure
```
hoops-rapm-starter-full/
├── app.py
├── requirements.txt
├── data/
└── src/
    ├── config.py
    ├── utils.py
    ├── etl.py
    ├── stints.py
    └── rapm.py
```
