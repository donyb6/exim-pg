from pathlib import Path
import sys

import pandas as pd
from sqlalchemy import text

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from config.db import get_session

SQL_DIR = PROJECT_DIR / "sql"
DATA_DIR = PROJECT_DIR / "data"
NAME_COLUMNS = ["primary_applicant", "primary_lender", "primary_exporter",
                "primary_borrower", "primary_source_of_repayment_psor"]

session = get_session()
conn = session.connection()

try:
    conn.exec_driver_sql("DROP SCHEMA IF EXISTS silver CASCADE")
    conn.exec_driver_sql((SQL_DIR / "silver_ddl.sql").read_text(encoding="utf-8"))
    print("silver DDL done")

    naics = pd.read_excel(DATA_DIR / "naics_2022.xlsx", usecols=[1, 2], dtype=str)
    naics.columns = ["naics_code", "naics_title"]
    naics = naics.dropna().apply(lambda c: c.str.strip())
    naics = naics[naics.naics_code != ""].drop_duplicates("naics_code")
    naics.to_sql("naics_titles", conn, schema="silver", if_exists="append", index=False)
    print(f"naics titles loaded: {len(naics)}")

    frames = []
    for col in NAME_COLUMNS:
        m = pd.read_csv(DATA_DIR / f"map_{col}.csv", dtype=str, keep_default_na=False)
        m["column_name"] = col
        frames.append(m)
    maps = pd.concat(frames).drop_duplicates(["column_name", "raw_value"])
    maps[["column_name", "raw_value", "canonical_value", "method"]].to_sql(
        "name_mappings", conn, schema="silver", if_exists="append", index=False)
    print(f"name mappings loaded: {len(maps)}")

    conn.exec_driver_sql((SQL_DIR / "silver_insert.sql").read_text(encoding="utf-8"))
    session.commit()

    bronze = session.execute(text("SELECT COUNT(*) FROM bronze.raw_exim_fy26q3")).scalar()
    silver = session.execute(text("SELECT COUNT(*) FROM silver.exim_deals")).scalar()
    print(f"bronze rows: {bronze} | silver rows: {silver}")
except Exception:
    session.rollback()
    raise
finally:
    session.close()