"""DOL ETA-539 weekly claims by state (oui.doleta.gov/unemploy/csv/ar539.csv).

Field map (ETA 539): c3 state UI initial claims, c4 UCFE-no-UI initial claims (former federal
employees), c5 UCX initial, c8 state UI continued weeks, c9 UCFE continued weeks, c18 covered employment.
"""
import pandas as pd

from fcl.ingest._http import fetch
from fcl.paths import PROCESSED

URL = "https://oui.doleta.gov/unemploy/csv/ar539.csv"
COLS = {"c3": "ui_initial", "c4": "ucfe_initial", "c5": "ucx_initial",
        "c8": "ui_continued", "c9": "ucfe_continued", "c18": "covered_emp"}


def main(refresh: bool = False):
    p = fetch(URL, "ucfe", "ar539.csv", refresh=refresh)
    d = pd.read_csv(p, parse_dates=["rptdate"])
    d = d[d.rptdate >= "2019-01-01"].rename(columns={"st": "state", "rptdate": "week"})
    d = d[["state", "week", *COLS]].rename(columns=COLS)
    d.to_parquet(PROCESSED / "ucfe_state_week.parquet", index=False)
    print(f"UCFE rows={len(d):,} states={d.state.nunique()} latest={d.week.max().date()}")


if __name__ == "__main__":
    main()
