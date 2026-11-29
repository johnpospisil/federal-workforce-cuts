"""Load and validate the cited workforce-actions timeline."""
import pandas as pd

from fcl.paths import PROCESSED, REFERENCE


def load() -> pd.DataFrame:
    t = pd.read_csv(REFERENCE / "workforce_actions.csv", parse_dates=["date"])
    assert t.source.str.startswith("http").all(), "every event needs a source URL"
    return t.sort_values("date")


def main():
    t = load()
    t.to_parquet(PROCESSED / "timeline.parquet", index=False)
    print(t[["date", "type", "verified"]].to_string(index=False))


if __name__ == "__main__":
    main()
