"""Housing: Zillow ZHVI (county, typical home value, SA) and Realtor.com county inventory history."""
import pandas as pd

from fcl.ingest._http import fetch
from fcl.paths import PROCESSED

ZHVI = ("https://files.zillowstatic.com/research/public_csvs/zhvi/"
        "County_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv")
RDC = "https://econdata.s3-us-west-2.amazonaws.com/Reports/Core/RDC_Inventory_Core_Metrics_County_History.csv"


def zillow() -> pd.DataFrame:
    p = fetch(ZHVI, "housing", "zillow_county_zhvi.csv", timeout=300)
    z = pd.read_csv(p, dtype={"StateCodeFIPS": str, "MunicipalCodeFIPS": str})
    z["fips"] = z.StateCodeFIPS.str.zfill(2) + z.MunicipalCodeFIPS.str.zfill(3)
    dates = [c for c in z.columns if c[:2] in ("19", "20")]
    z = z.melt(id_vars="fips", value_vars=dates, var_name="date", value_name="zhvi")
    z["date"] = pd.to_datetime(z.date).dt.to_period("M").dt.to_timestamp()
    return z[z.date >= "2019-01-01"].dropna()


def realtor() -> pd.DataFrame:
    p = fetch(RDC, "housing", "realtor_county_history.csv", timeout=300)
    r = pd.read_csv(p, dtype={"county_fips": str, "month_date_yyyymm": str}, low_memory=False)
    r = r[r.month_date_yyyymm.str.fullmatch(r"\d{6}", na=False)]
    r["fips"] = r.county_fips.str.zfill(5)
    r["date"] = pd.to_datetime(r.month_date_yyyymm + "01")
    keep = {"active_listing_count": "active_listings", "median_listing_price": "median_list_price",
            "median_days_on_market": "days_on_market", "new_listing_count": "new_listings",
            "price_reduced_share": "price_reduced_share"}
    r = r[["fips", "date", *keep]].rename(columns=keep)
    return r[r.date >= "2019-01-01"]


def main():
    z, r = zillow(), realtor()
    h = z.merge(r, on=["fips", "date"], how="outer")
    h.to_parquet(PROCESSED / "housing_county_month.parquet", index=False)
    print(f"housing rows={len(h):,} counties={h.fips.nunique():,} zhvi latest={z.date.max().date()} "
          f"realtor latest={r.date.max().date()}")


if __name__ == "__main__":
    main()
