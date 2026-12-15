import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.db import get_session

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"

OBJECTS = [
    "dim_date", "dim_country", "dim_program", "dim_product", "dim_company",
    "dim_exporter_location", "fact_deal", "v_deal_base", "v_overview_kpis",
    "v_year_program", "v_program_detail", "v_country", "v_state", "v_industry",
    "v_company_summary", "v_exposure", "v_expiry",
]

session = get_session()
try:
    conn = session.connection()

    conn.exec_driver_sql("DROP SCHEMA IF EXISTS gold CASCADE")
    conn.exec_driver_sql((SQL_DIR / "gold_ddl.sql").read_text(encoding="utf-8"))
    print("gold DDL done")

    conn.exec_driver_sql((SQL_DIR / "gold_insert.sql").read_text(encoding="utf-8"))
    print("gold load done")

    counts = {}
    for obj in OBJECTS:
        counts[obj] = conn.execute(text(f"SELECT COUNT(*) FROM gold.{obj}")).scalar()
        print(f"gold.{obj}: {counts[obj]}")

    silver = conn.execute(text("SELECT COUNT(*) FROM silver.exim_deals")).scalar()
    print(f"silver.exim_deals: {silver}")

    if counts["fact_deal"] == counts["v_deal_base"] == silver:
        session.commit()
        print("OK: row counts match, gold committed")
    else:
        session.rollback()
        print("WARNING: silver, fact_deal and v_deal_base row counts do not match, rolled back")
except Exception:
    session.rollback()
    print("ERROR: rolled back, gold left unchanged")
    raise
finally:
    session.close()