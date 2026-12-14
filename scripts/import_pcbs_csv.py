
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine
from load_postgis import URL

SOURCE = Path("data/pcbs/population.csv")
TARGET = Path("data/processed/pcbs_population.csv")

SOURCE_URL = (
    "https://microdata.pcbs.gov.ps/"
    "statisticsIndicatorsTables.aspx?lang=en&table_id=701"
)


def main():
    df = pd.read_csv(SOURCE, dtype={"locality_code": str})

    df["year"] = df["year"].astype(int)
    df["population"] = df["population"].astype(int)

    df["geography_level"] = "locality"
    df["indicator"] = "population"
    df["unit"] = "persons"
    df["data_type"] = "projection"

    df["source_title"] = "PCBS Population Projections 2017-2026"
    df["source_url"] = SOURCE_URL
    df["publication_date"] = "2021-05-30"

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(TARGET, index=False, encoding="utf-8")

    engine = create_engine(URL)

    df.to_sql(
        "pcbs_population",
        engine,
        if_exists="replace",
        index=False
    )

    print(f"Loaded {len(df)} PCBS records")
    print("PCBS import completed successfully!")


if __name__ == "__main__":
    main()
