import streamlit as st

from queries import overview_kpis, year_program
from ui import charts
from ui.components import money, pct

st.title("Overview")

kpi = overview_kpis()
prog = year_program()

years = kpi["fiscal_year"].tolist()
y_min, y_max = st.select_slider("Fiscal years", options=years, value=(years[0], years[-1]))

k = kpi[kpi["fiscal_year"].between(y_min, y_max)]
p = prog[prog["fiscal_year"].between(y_min, y_max)]

approved = int(k["deals_approved"].sum())
declined = int(k["deals_declined"].sum())
rate = approved / (approved + declined) * 100 if (approved + declined) else 0

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Approved amount", money(k["approved_amount"].sum()), border=True)
c2.metric("Approved deals", f"{approved:,}", border=True)
c3.metric("Approval rate", pct(rate), delta=f"-{declined:,} declined", delta_color="off", border=True)
c4.metric("Disbursed", money(k["disbursed_amount"].sum()), border=True)
c5.metric("Outstanding", money(k["outstanding_amount"].sum()), border=True)

left, right = st.columns([3, 2])
with left:
    charts.line(
        k["fiscal_year"].astype(str),
        {"Approved amount ($M)": (k["approved_amount"] / 1e6).round(1)},
        title="Approved amount by fiscal year ($M)",
        key="ov_amount",
    )
with right:
    by_program = p.groupby("program", as_index=False)["approved_amount"].sum()
    charts.donut(
        by_program["program"],
        (by_program["approved_amount"] / 1e6).round(1),
        title="Approved amount by program ($M)",
        key="ov_program",
    )

charts.bar(
    k["fiscal_year"].astype(str),
    {"Approved": k["deals_approved"], "Declined": k["deals_declined"], "Cancelled": k["deals_cancelled"]},
    title="Deals by outcome",
    key="ov_outcome",
)