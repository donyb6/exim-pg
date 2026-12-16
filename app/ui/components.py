import math

import streamlit as st


def money(v):
    for div, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(v) >= div:
            return f"${v / div:,.1f}{suffix}"
    return f"${v:,.0f}"


def pct(rate):
    return f"{math.floor(rate * 100) / 100:.2f}%"


def name_caveat():
    st.caption("Note: some companies may appear under both their legal and their commercial names, so totals for a single organisation can be split across entries.")
    

def delta_pct(series):
    s = [float(x) for x in series]
    if len(s) < 2 or s[-2] == 0:
        return None
    return f"{(s[-1] - s[-2]) / abs(s[-2]) * 100:+.1f}% vs prior FY"


def delta_pts(series):
    s = [float(x) for x in series]
    if len(s) < 2:
        return None
    return f"{s[-1] - s[-2]:+.2f} pts vs prior FY"


def kpi(col, label, value, series, delta, help_text, chart="area", delta_color="normal"):
    data = [float(x) for x in series]
    col.metric(
        label,
        value,
        delta=delta,
        delta_color=delta_color,
        help=help_text,
        border=True,
        chart_data=data if len(data) > 1 else None,
        chart_type=chart,
    )