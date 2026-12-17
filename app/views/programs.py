import streamlit as st

from queries import program_detail
from ui import charts
from ui.components import delta_pct, kpi, money, pct, period_filters

st.title("Programs & Decisions")
subtitle = st.empty()

df = program_detail()
years = sorted(df["fiscal_year"].unique().tolist())
programs = sorted(df["program"].unique().tolist())

y_min, y_max, selected = period_filters("pg", years, programs)

scope = "All programs" if len(selected) == len(programs) else ", ".join(selected)
subtitle.caption(f"{scope} · FY{y_min}–FY{y_max}")

d = df[df["fiscal_year"].between(y_min, y_max) & df["program"].isin(selected)]
if d.empty:
    st.info("No deals match the selected filters.")
    st.stop()

num = ["deals_approved", "deals_declined", "deals_cancelled", "approved_amount", "declined_amount"]

yr = d.groupby(["fiscal_year", "program"], as_index=False)[num].sum()
amount = yr.pivot_table(index="fiscal_year", columns="program", values="approved_amount", aggfunc="sum", fill_value=0).sort_index()
deals = yr.pivot_table(index="fiscal_year", columns="program", values="deals_approved", aggfunc="sum", fill_value=0).sort_index()

c1, c2 = st.columns(2)
with c1:
    charts.area(
        amount.index,
        {p: (amount[p] / 1e6).round(1) for p in amount.columns},
        title="Approved amount by program over time ($M)",
        key="pg_area",
    )
with c2:
    total = amount.sum(axis=1)
    mix = amount.div(total.where(total > 0), axis=0).fillna(0) * 100
    charts.bar(
        mix.index,
        {p: mix[p].round(1) for p in mix.columns},
        title="Program mix by fiscal year (%)",
        stacked=True,
        key="pg_mix",
    )

c3, c4 = st.columns(2)
with c3:
    by_term = d.groupby("term", as_index=False)["approved_amount"].sum()
    by_term = by_term[by_term["approved_amount"] > 0]
    charts.donut(
        by_term["term"],
        (by_term["approved_amount"] / 1e6).round(1),
        title="Approved amount by term ($M)",
        label="Term",
        value_label="Approved amount ($M)",
        center=money(d["approved_amount"].sum()),
        sub="Approved",
        key="pg_term",
    )
with c4:
    by_auth = d.groupby("decision_authority", as_index=False)["approved_amount"].sum()
    by_auth = by_auth[by_auth["approved_amount"] > 0]
    charts.donut(
        by_auth["decision_authority"],
        (by_auth["approved_amount"] / 1e6).round(1),
        title="Approved amount by decision authority ($M)",
        label="Decision authority",
        value_label="Approved amount ($M)",
        min_angle=10,
        key="pg_authority",
    )

c5, c6 = st.columns(2)
with c5:
    avg = (amount / deals.where(deals > 0)).fillna(0)
    charts.line(
        avg.index,
        {p: (avg[p] / 1e6).round(2) for p in avg.columns},
        title="Average deal size by program ($M)",
        key="pg_avg",
    )
with c6:
    pt = d[d["policy_type"] != "Not applicable"].groupby("policy_type", as_index=False)["approved_amount"].sum()
    pt = pt[pt["approved_amount"] > 0].nlargest(10, "approved_amount")
    if pt.empty:
        st.info("No insurance policy types in the selected programs.")
    else:
        charts.bar(
            pt["policy_type"],
            {"Approved amount ($M)": (pt["approved_amount"] / 1e6).round(1)},
            title="Top insurance policy types ($M)",
            x_label="Policy type",
            horizontal=True,
            key="pg_policy",
        )

c7, c8 = st.columns(2)
with c7:
    oc = d.groupby("fiscal_year", as_index=False)[["deals_declined", "deals_cancelled"]].sum()
    charts.bar(
        oc["fiscal_year"],
        {"Declined": oc["deals_declined"], "Cancelled": oc["deals_cancelled"]},
        title="Declined and cancelled deals by fiscal year",
        key="pg_outcomes",
    )
with c8:
    auth_year = d.pivot_table(index="fiscal_year", columns="decision_authority", values="deals_approved", aggfunc="sum", fill_value=0).sort_index()
    charts.bar(
        auth_year.index,
        {a: auth_year[a] for a in auth_year.columns},
        title="Approved deals by decision authority",
        stacked=True,
        key="pg_auth_year",
    )

t = d.groupby("program", as_index=False)[num].sum()
t["Approval rate"] = [
    pct(a / (a + b) * 100) if (a + b) else "n/a" for a, b in zip(t["deals_approved"], t["deals_declined"])
]
t["approved_amount"] = (t["approved_amount"] / 1e6).round(1)
t["declined_amount"] = (t["declined_amount"] / 1e6).round(1)
t = t.rename(columns={
    "program": "Program",
    "deals_approved": "Approved deals",
    "deals_declined": "Declined deals",
    "deals_cancelled": "Cancelled deals",
    "approved_amount": "Approved amount ($M)",
    "declined_amount": "Declined amount ($M)",
})
with st.container(border=True):
    st.markdown("**Decisions by program**")
    st.dataframe(
        t[["Program", "Approved deals", "Declined deals", "Cancelled deals", "Approval rate", "Approved amount ($M)", "Declined amount ($M)"]],
        hide_index=True,
        width="stretch",
    )