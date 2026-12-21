import math
import sys

from pathlib import Path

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


SPARKLINE_PAGES = {"overview.py"}
CARD_HEIGHT = 135

def kpi(col, label, value, series, delta, help_text, chart="area", delta_color="normal"):
    page = Path(sys._getframe(1).f_code.co_filename).name
    show_chart = bool(chart) and page in SPARKLINE_PAGES
    data = [float(x) for x in series]
    color = delta_color
    text = (delta or "").strip()
    if text and text[0] in "+-−":
        try:
            change = float(text.split()[0].rstrip("%").replace("−", "-"))
        except ValueError:
            change = None
        if change == 0:
            color = "off"
        elif color == "off":
            color = "normal"
    else:
        color = "off"
    if show_chart:
        col.metric(
            label,
            value,
            delta=delta,
            delta_color=color,
            help=help_text,
            border=True,
            chart_data=data if len(data) > 1 else None,
            chart_type=chart or "area",
        )
    else:
        with col.container(border=True, height=CARD_HEIGHT):
            st.metric(label, value, delta=delta, delta_color=color, help=help_text, border=False)


PRESETS = {"Last 3": 3, "Last 5": 5, "Last 10": 10}


def period_filters(prefix, years, programs):
    k_preset, k_years, k_programs = f"{prefix}_preset", f"{prefix}_years", f"{prefix}_programs"
    st.session_state.setdefault(k_preset, "All")
    st.session_state.setdefault(k_programs, programs)

    def apply_preset():
        p = st.session_state.get(k_preset)
        if p is None:
            return
        window = years if p == "All" else years[-PRESETS[p]:]
        st.session_state[k_years] = (window[0], window[-1])

    def clear_preset():
        st.session_state[k_preset] = None

    with st.container(horizontal=True, vertical_alignment="center", gap="xsmall"):
        st.segmented_control(
            "Period",
            ["Last 3", "Last 5", "Last 10", "All"],
            key=k_preset,
            on_change=apply_preset,
            label_visibility="collapsed",
        )
        with st.popover("Filters", icon=":material/tune:"):
            st.select_slider("Fiscal years", options=years, value=(years[0], years[-1]), key=k_years, on_change=clear_preset)
            st.pills("Programs", programs, selection_mode="multi", key=k_programs, on_change=clear_preset)

    y_min, y_max = st.session_state[k_years]
    selected = st.session_state[k_programs] or programs
    return y_min, y_max, selected


def policy_explainer(description):
    d = (description or "").lower()
    lines = []
    if "short term" in d:
        lines.append("**Short term:** the buyer repays within about a year or less.")
    elif "medium term" in d:
        lines.append("**Medium term:** repayment is spread over more than a year.")
    if "exporter held" in d:
        lines.append("**Exporter held:** the exporter owns the policy and files any claim itself.")
    if "bank held" in d:
        lines.append("**Bank held:** the lender holds the policy and files claims, so the exporter is paid up front.")
    if "single buyer" in d:
        lines.append("**Single buyer:** covers sales to one named foreign buyer.")
    if "multibuyer" in d:
        lines.append("**Multibuyer:** covers sales to a group of buyers under one policy.")
    return lines