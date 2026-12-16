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