import streamlit as st

from queries import overview_kpis, year_program
from ui import charts
from ui.components import delta_pct, delta_pts, kpi, money, pct

st.title("Overview")

kpi_df = overview_kpis()
prog = year_program()

years = kpi_df["fiscal_year"].tolist()
y_min, y_max = st.select_slider("Fiscal years", options=years, value=(years[0], years[-1]))

k = kpi_df[kpi_df["fiscal_year"].between(y_min, y_max)].copy()
p = prog[prog["fiscal_year"].between(y_min, y_max)]

k["decided"] = k["deals_approved"] + k["deals_declined"]
k["rate"] = (k["deals_approved"] / k["decided"].where(k["decided"] > 0) * 100).fillna(0)

approved = int(k["deals_approved"].sum())
declined = int(k["deals_declined"].sum())
rate = approved / (approved + declined) * 100 if (approved + declined) else 0

cols = st.columns(5)
kpi(cols[0], "Approved amount", money(k["approved_amount"].sum()), k["approved_amount"],
    delta_pct(k["approved_amount"]),
    "Total value of approved EXIM authorisations in the selected years. Declined and cancelled deals are excluded.",
    "area")
kpi(cols[1], "Approved deals", f"{approved:,}", k["deals_approved"],
    delta_pct(k["deals_approved"]),
    "Number of deals that were approved and not cancelled afterwards.",
    "bar")
kpi(cols[2], "Approval rate", pct(rate), k["rate"],
    delta_pts(k["rate"]),
    f"Approved deals as a share of all decided deals (approved plus declined). {declined:,} of {approved + declined:,} decided deals were declined.",
    "line")
kpi(cols[3], "Disbursed", money(k["disbursed_amount"].sum()), k["disbursed_amount"],
    delta_pct(k["disbursed_amount"]),
    "Amount of approved loans and guarantees that has been paid out, or shipped on insurance policies.",
    "area")
kpi(cols[4], "Outstanding", money(k["outstanding_amount"].sum()), k["outstanding_amount"],
    delta_pct(k["outstanding_amount"]),
    "Part of the disbursed amount that has not been repaid yet, as of the date the dataset was generated.",
    "line", delta_color="inverse")

left, right = st.columns([3, 2])
with left:
    charts.line(
        k["fiscal_year"].astype(str),
        {"Approved amount ($M)": (k["approved_amount"] / 1e6).round(1)},
        title="Approved amount by fiscal year ($M)",
        start=1,
        key="ov_amount",
    )
with right:
    by_program = p.groupby("program", as_index=False)["approved_amount"].sum()
    charts.donut(
        by_program["program"],
        (by_program["approved_amount"] / 1e6).round(1),
        title="Approved amount by program ($M)",
        center=money(k["approved_amount"].sum()),
        sub="Approved",
        key="ov_program",
    )

charts.bar(
    k["fiscal_year"].astype(str),
    {"Approved": k["deals_approved"], "Declined": k["deals_declined"], "Cancelled": k["deals_cancelled"]},
    title="Deals by outcome",
    key="ov_outcome",
)