import sys
from decimal import Decimal
from pathlib import Path

import pandas as pd
import streamlit as st
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.db import get_session


@st.cache_data(ttl=3600, show_spinner=False)
def _run(sql, params=None):
    session = get_session()
    try:
        df = pd.read_sql(text(sql), session.connection(), params=params)
    finally:
        session.close()
    for col in df.columns:
        if len(df[col]) and isinstance(df[col].iloc[0], Decimal):
            df[col] = df[col].astype(float)
    return df


def overview_kpis():
    return _run("SELECT * FROM gold.v_overview_kpis ORDER BY fiscal_year")


def year_program():
    return _run("SELECT * FROM gold.v_year_program ORDER BY fiscal_year")


def overview_program():
    return _run("SELECT * FROM gold.v_overview_program ORDER BY fiscal_year, program")


def program_detail():
    return _run("SELECT * FROM gold.v_program_detail ORDER BY fiscal_year, program")


def policy_types():
    return _run("SELECT * FROM gold.v_policy_type ORDER BY fiscal_year, policy_type")


def markets():
    return _run("SELECT * FROM gold.v_market ORDER BY fiscal_year, country_name")

def exporter_detail():
    return _run("SELECT * FROM gold.v_exporter_detail")


def entity_detail():
    return _run("SELECT * FROM gold.v_entity_detail")


def exposure_detail():
    return _run("SELECT * FROM gold.v_exposure_detail")


def deal_size():
    return _run("SELECT * FROM gold.v_deal_size")


def tenor():
    return _run("SELECT * FROM gold.v_tenor")


def features():
    return _run("SELECT * FROM gold.v_features")