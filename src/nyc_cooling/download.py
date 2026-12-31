"""Step 2a: download the public data. Every source is pinned or a fixed release."""

from __future__ import annotations

import shutil
import urllib.request

from nyc_cooling import config

# City health data is published in a Git repository, so one commit pins every file.
CITY_COMMIT = "19d060f979f099c8663b950b44b70ac29fe50394"  # December 16, 2026
CITY = f"https://raw.githubusercontent.com/nychealth/EHDP-data/{CITY_COMMIT}/key-topics"
CENSUS = "https://www2.census.gov/programs-surveys"
FILES = {
    "ed_previous_years.csv": f"{CITY}/heat-syndrome/previous_years.csv",
    "ed_2026.csv": f"{CITY}/heat-syndrome/edheat2026_live.csv",
    "hvi_nta.csv": f"{CITY}/heat-vulnerability-index/hvi-nta-2020.csv",
    "tract_to_nta.csv": "https://data.cityofnewyork.us/resource/hm78-6dwm.csv?$limit=5000",
    "lace_tract.csv": f"{CENSUS}/demo/datasets/lace/2023/LACE_23_Tract.csv",
    "acs_tenure_age.dat": f"{CENSUS}/acs/summary_file/2023/table-based-SF/data/5YRData/"
                          "acsdt5y2023-b25007.dat",
}
# National files: keep only the five New York City counties.
NYC_TRACTS = tuple(f"1400000US36{county}" for county in ("005", "047", "061", "081", "085"))
NATIONAL = {"lace_tract.csv", "acs_tenure_age.dat"}


def _fetch(name: str, url: str) -> None:
    target = config.RAW / name
    if target.exists():
        return
    partial = target.with_suffix(".partial")
    request = urllib.request.Request(url, headers={"User-Agent": config.USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response, partial.open("wb") as out:
        if name in NATIONAL:
            out.write(next(response))
            keep = tuple(prefix.encode() for prefix in NYC_TRACTS)
            out.writelines(line for line in response if line.startswith(keep))
        else:
            shutil.copyfileobj(response, out)
    partial.replace(target)
    print(f"downloaded {name} ({target.stat().st_size / 1e3:,.0f} kB)", flush=True)


def run() -> None:
    config.ensure_folders()
    for name, url in FILES.items():
        _fetch(name, url)
