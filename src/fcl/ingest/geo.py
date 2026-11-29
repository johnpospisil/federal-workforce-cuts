"""Census geography: county shapes (cartographic 1:20m, 2023), county->CBSA crosswalk (2023 delineation)."""
import geopandas as gpd
import pandas as pd

from fcl.ingest._http import fetch
from fcl.paths import PROCESSED

BASE = "https://www2.census.gov"
COUNTY = f"{BASE}/geo/tiger/GENZ2023/shp/cb_2023_us_county_20m.zip"
STATE = f"{BASE}/geo/tiger/GENZ2023/shp/cb_2023_us_state_20m.zip"
DELIN = f"{BASE}/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx"
DC_CBSA = "47900"


def main():
    c = gpd.read_file(fetch(COUNTY, "geo", "cb_2023_us_county_20m.zip"))
    c = c.rename(columns={"GEOID": "fips", "NAMELSAD": "county_name", "STUSPS": "state"})
    c[["fips", "county_name", "state", "STATEFP", "geometry"]].to_parquet(PROCESSED / "geo_counties.parquet")
    s = gpd.read_file(fetch(STATE, "geo", "cb_2023_us_state_20m.zip"))
    s.rename(columns={"STUSPS": "state"})[["state", "STATEFP", "NAME", "geometry"]].to_parquet(PROCESSED / "geo_states.parquet")

    x = pd.read_excel(fetch(DELIN, "geo", "list1_2023.xlsx"), skiprows=2, dtype=str)
    x = x.dropna(subset=["FIPS State Code"])
    x["fips"] = x["FIPS State Code"].str.zfill(2) + x["FIPS County Code"].str.zfill(3)
    x = x.rename(columns={"CBSA Code": "cbsa", "CBSA Title": "cbsa_title",
                          "Metropolitan/Micropolitan Statistical Area": "cbsa_type"})
    x[["fips", "cbsa", "cbsa_title", "cbsa_type"]].to_parquet(PROCESSED / "geo_cbsa.parquet", index=False)
    print(f"counties={len(c):,} cbsa rows={len(x):,} DC metro counties={(x.cbsa == DC_CBSA).sum()}")


if __name__ == "__main__":
    main()
