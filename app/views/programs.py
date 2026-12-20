import streamlit as st

from queries import policy_types, program_detail
from ui import charts
from ui.components import delta_pct, delta_pts, kpi, money, pct, period_filters, policy_explainer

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

yearly = d.groupby("fiscal_year", as_index=False)[num].sum().sort_values("fiscal_year")
year_list = yearly["fiscal_year"].tolist()


def by_year(mask, col):
    return d[mask].groupby("fiscal_year")[col].sum().reindex(year_list, fill_value=0)


def share_by_year(mask, col):
    whole = yearly.set_index("fiscal_year")[col]
    return (by_year(mask, col) / whole.where(whole > 0) * 100).fillna(0)


is_deleg = d["decision_authority"].str.contains("delegated", case=False, na=False)
is_board = d["decision_authority"].str.contains("board", case=False, na=False)
is_short = d["term"].str.contains("short", case=False, na=False)

total_amt = d["approved_amount"].sum()
total_deals = d["deals_approved"].sum()
prog_totals = d.groupby("program")["approved_amount"].sum().sort_values(ascending=False)
top_prog = prog_totals.index[0]
top_share = prog_totals.iloc[0] / total_amt * 100 if total_amt else 0
deleg_series = share_by_year(is_deleg, "deals_approved")
short_series = share_by_year(is_short, "approved_amount")
pol = d[(d["policy_type"] != "Not applicable") & (d["approved_amount"] > 0)]
pol_series = pol.groupby("fiscal_year")["policy_type"].nunique().reindex(year_list, fill_value=0)

kc = st.columns(6)
kpi(kc[0], "Largest program", top_prog, by_year(d["program"] == top_prog, "approved_amount"),
    f"{top_share:.1f}% of approved amount",
    "The program with the highest approved amount in the selected years. The sparkline is that program's approved amount by year.",
    "area", delta_color="off")
kpi(kc[1], "Delegated authority", f"{d[is_deleg]['deals_approved'].sum() / total_deals * 100 if total_deals else 0:.1f}%", deleg_series,
    delta_pts(deleg_series),
    "Share of approved deals decided under individual delegated authority, rather than by the Board or a committee.",
    "line", delta_color="off")
kpi(kc[2], "Board-approved", money(d[is_board]["approved_amount"].sum()), by_year(is_board, "approved_amount"),
    delta_pct(by_year(is_board, "approved_amount")),
    "Approved amount that needed a Board decision. These are usually the largest transactions.",
    "area", delta_color="off")
kpi(kc[3], "Declined value", money(d["declined_amount"].sum()), yearly["declined_amount"],
    delta_pct(yearly["declined_amount"]),
    "Combined requested value of the deals EXIM declined in the selected years.",
    "bar", delta_color="inverse")
kpi(kc[4], "Short-term share", f"{d[is_short]['approved_amount'].sum() / total_amt * 100 if total_amt else 0:.1f}%", short_series,
    delta_pts(short_series),
    "Share of the approved amount financed on short terms. The rest is medium or long term.",
    "line", delta_color="off")
pol_rank = pol.groupby("policy_type")["approved_amount"].sum().sort_values(ascending=False)
with kc[5]:
    with st.container(border=True):
        st.metric(
            "Policy types in use",
            f"{len(pol_rank)}",
            help="Number of different insurance policy types with approved deals in the selected years. Hover over a bar to see which policy type it is and its approved amount. Bars use a log scale so small policy types stay visible, so bar heights are not proportional to amounts.",
        )
        charts.spark_bars(
            pol_rank.index,
            pol_rank.values,
            key="pg_pol_spark",
        )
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
        show_pct=True,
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
        center=money(d["approved_amount"].sum()),
        show_pct=True,
        sub="Approved",
        min_angle=10,
        key="pg_authority",
    )

pt_df = policy_types()
pt_df = pt_df[pt_df["fiscal_year"].between(y_min, y_max) & pt_df["program"].isin(selected)]
pt = (
    pt_df.groupby(["policy_type", "policy_type_description"], as_index=False)
    .agg(
        approved_amount=("approved_amount", "sum"),
        outstanding_amount=("outstanding_amount", "sum"),
        deals_approved=("deals_approved", "sum"),
        deals_declined=("deals_declined", "sum"),
    )
    .sort_values("approved_amount", ascending=False)
)
pt = pt[(pt["deals_approved"] > 0) | (pt["deals_declined"] > 0)].reset_index(drop=True)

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
    top = pt[pt["approved_amount"] > 0].head(10)
    if top.empty:
        st.info("No insurance policy types in the selected programs.")
    else:
        charts.bar(
            top["policy_type"],
            {"Approved amount ($M)": (top["approved_amount"] / 1e6).round(1)},
            title="Top 10 insurance policy types ($M)",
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


pt_df = policy_types()
@st.dialog("Policy type details", width="large")
def show_policy(row, trend):
    st.markdown(f"### {row['policy_type']}")
    st.caption(f"EXIM data dictionary: {row['policy_type_description']}")
    for line in policy_explainer(row["policy_type_description"]):
        st.markdown(f"- {line}")
    m = st.columns(4)
    m[0].metric("Approved amount", money(row["approved_amount"]), border=True)
    m[1].metric("Approved deals", f"{int(row['deals_approved']):,}", border=True)
    m[2].metric("Declined deals", f"{int(row['deals_declined']):,}", border=True)
    m[3].metric("Outstanding", money(row["outstanding_amount"]), border=True)
    if len(trend) > 1:
        charts.bar(
            trend["fiscal_year"],
            {"Approved amount ($M)": (trend["approved_amount"] / 1e6).round(1)},
            title="Approved amount by fiscal year ($M)",
            height=260,
            key=f"pt_trend_{row['policy_type']}",
        )


if pt.empty:
    st.info("No insurance policy types in the selected programs.")
else:
    with st.container(border=True):
        st.markdown(f"**All insurance policy types** ({len(pt)})")
        widths = [1, 3, 1.2, 1.6, 1.2, 1.6, 1.1]
        head = st.columns(widths)
        for c, label in zip(head, ["Policy type", "Description", "Approved deals", "Approved amount", "Declined deals", "Outstanding", ""]):
            c.caption(label)
        with st.container(height=340, border=False):
            for _, row in pt.iterrows():
                cells = st.columns(widths, vertical_alignment="center")
                cells[0].markdown(f"**{row['policy_type']}**")
                cells[1].caption(row["policy_type_description"])
                cells[2].write(f"{int(row['deals_approved']):,}")
                cells[3].write(money(row["approved_amount"]))
                cells[4].write(f"{int(row['deals_declined']):,}")
                cells[5].write(money(row["outstanding_amount"]))
                if cells[6].button("Expand", key=f"pt_expand_{row['policy_type']}"):
                    trend = (
                        pt_df[pt_df["policy_type"] == row["policy_type"]]
                        .groupby("fiscal_year", as_index=False)["approved_amount"]
                        .sum()
                    )
                    show_policy(row.to_dict(), trend)
                
                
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