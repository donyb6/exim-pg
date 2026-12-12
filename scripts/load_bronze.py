import os, sys
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import insert, MetaData, Table
from config.db import get_session
from dotenv import load_dotenv

load_dotenv()

COLUMNS = [
    "fiscal_year", "unique_identifier", "deal_number", "decision", "decision_date", "effective_date",
    "expiration_date", "brokered", "deal_cancelled", "country", "program", "policy_type", "decision_authority",
    "primary_export_product_naics_sic_code", "product_description", "term", "primary_applicant", "primary_lender",
    "primary_exporter", "primary_exporter_city", "primary_exporter_state_code", "primary_exporter_state_name", "primary_borrower",
    "primary_source_of_repayment_psor", "working_capital_delegated_authority", "approved_declined_amount", "disbursed_shipped_amount",
    "undisbursed_exposure_amount", "outstanding_exposure_amount", "small_business_authorized_amount", "woman_owned_authorized_amount",
    "minority_owned_authorized_amount", "loan_interest_rate", "multiyear_working_capital_extension",
]

RAW_CSV_PATH = "data/raw/exim_fy26q3.csv"
TABLE_NAME = "bronze.raw_exim_fy26q3"

def run():
    s = get_session()
    try:
        print("Reading raw CSV...")
        df = pd.read_csv(RAW_CSV_PATH, dtype=str)
        df.columns = [
            c.strip().lower().replace(" ", "_").replace("-", "_").replace("/", "_")
                .replace("(", "").replace(")", "")
                for c in df.columns
            ]

        schema, table_name = TABLE_NAME.split(".", 1)
        table = Table(
            table_name,
            MetaData(),
            schema=schema,
            autoload_with=s.connection(),
        )

        records = [
            {
                column: None if pd.isna(value) else value
                for column, value in row.items()
            }
            for row in df[COLUMNS].to_dict(orient="records")
        ]
        s.execute(insert(table), records)
        s.commit()
        print("Write completed.")
    except Exception:
        s.rollback()
        print("Write failed; transaction rolled back.")
        raise
    finally:
        s.close()


if __name__ == "__main__":
    run()