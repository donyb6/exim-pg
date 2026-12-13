from pathlib import Path
import sys

import pandas as pd
from sqlalchemy import text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from config.db import get_session

FILE = PROJECT_ROOT / "data" / "naics_2022.xlsx"

df = pd.read_excel(FILE, usecols=[1, 2], dtype=str)
df.columns = ["naics_code", "naics_title"]
df = df.dropna().apply(lambda c: c.str.strip())
df = df[df.naics_code != ""].drop_duplicates("naics_code")

session = get_session()
session.execute(text("TRUNCATE silver.naics_titles"))
df.to_sql("naics_titles", session.connection(), schema="silver", if_exists="append", index=False)
session.commit()
session.close()

print(f"loaded {len(df)} NAICS titles")