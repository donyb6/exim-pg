import pandas as pd
import streamlit as st

from queries import overview_program
from ui import charts
from ui.components import delta_pct, delta_pts, kpi, money, pct

st.title("Overview")
subtitle = st.empty()

df = overview_program()
years = sorted(df["fiscal_year"].unique().tolist())
programs = sorted(df["program"].unique().tolist())
PRESETS = {"Last 3": 3, "Last 5": 5, "Last 10": 10}

st.session_state.setdefault("ov_preset", "All")
st.session_state.setdefault("ov_programs", programs)


def apply_preset():
    p = st.session_state.get("ov_preset")
    if p is None:
        return
    window = years if p == "All" else years[-PRESETS[p]:]
    st.session_state["ov_years"] = (window[0], window[-1])


def clear_preset():
    st.session_state["ov_preset"] = None


with st.container(horizontal=True, vertical_alignment="center", gap="xsmall"):
    st.segmented_control(
        "Period",
        ["Last 3", "Last 5", "Last 10", "All"],
        key="ov_preset",
        on_change=apply_preset,
        label_visibility="collapsed",
    )
    with st.popover("Filters", icon=":material/tune:"):
        st.select_slider("Fiscal years", options=years, value=(years[0], years[-1]), key="ov_years", on_change=clear_preset)
        st.pills("Programs", programs, selection_mode="multi", key="ov_programs", on_change=clear_preset)

y_min, y_max = st.session_state["ov_years"]
selected = st.session_state["ov_programs"] or programs

scope = "All programs" if len(selected) == len(programs) else ", ".join(selected)
subtitle.caption(f"{scope} · FY{y_min}–FY{y_max}")

d = df[df["fiscal_year"].between(y_min, y_max) & df["program"].isin(selected)]
if d.empty:
    st.info("No deals match the selected filters.")
    st.stop()

k = d.drop(columns="program").groupby("fiscal_year", as_index=False).sum().sort_values("fiscal_year")
k["decided"] = k["deals_approved"] + k["deals_declined"]
k["rate"] = (k["deals_approved"] / k["decided"].where(k["decided"] > 0) * 100).fillna(0)

approved = int(k["deals_approved"].sum())
declined = int(k["deals_declined"].sum())
rate = approved / (approved + declined) * 100 if (approved + declined) else 0

cols = st.columns(5)
kpi(cols[0], "Approved amount", money(k["approved_amount"].sum()), k["approved_amount"],
    delta_pct(k["approved_amount"]),
    "Total value of approved EXIM authorizations in the selected years. Declined and cancelled deals are excluded.",
    "area")
total_deals = int(k["deals_total"].sum())
kpi(cols[1], f"Approved deals :gray[of {total_deals:,}]", f"{approved:,}", k["deals_approved"],
    delta_pct(k["deals_approved"]),
    f"Deals that were approved and not cancelled afterwards, out of {total_deals:,} recorded deals (approved, declined and cancelled) in the selected years.",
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

for c in ("small_business", "woman_owned", "minority_owned"):
    k[f"{c}_share"] = (k[f"{c}_amount"] / k["approved_amount"].where(k["approved_amount"] > 0) * 100).fillna(0)
k["avg_deal"] = (k["approved_amount"] / k["deals_approved"].where(k["deals_approved"] > 0)).fillna(0)
k["repaid_amount"] = (k["disbursed_amount"] - k["outstanding_amount"]).clip(lower=0)

total_amount = k["approved_amount"].sum()
cancelled = int(k["deals_cancelled"].sum())


def share(col):
    return k[col].sum() / total_amount * 100 if total_amount else 0


cols2 = st.columns(6)
kpi(cols2[0], "Avg deal size", money(total_amount / approved if approved else 0), k["avg_deal"],
    delta_pct(k["avg_deal"]),
    "Average approved amount per approved deal in the selected years.",
    "line")
kpi(cols2[1], "Small business", f"{share('small_business_amount'):.1f}%", k["small_business_share"],
    delta_pts(k["small_business_share"]),
    "Share of the approved amount that supported small businesses.",
    "line")
kpi(cols2[2], "Woman-owned", f"{share('woman_owned_amount'):.1f}%", k["woman_owned_share"],
    delta_pts(k["woman_owned_share"]),
    "Share of the approved amount that supported woman-owned companies.",
    "line")
kpi(cols2[3], "Minority-owned", f"{share('minority_owned_amount'):.1f}%", k["minority_owned_share"],
    delta_pts(k["minority_owned_share"]),
    "Share of the approved amount that supported minority-owned companies.",
    "line")
kpi(cols2[4], "Undisbursed", money(k["undisbursed_amount"].sum()), k["undisbursed_amount"],
    delta_pct(k["undisbursed_amount"]),
    "Approved amount that has not been disbursed yet (approved minus disbursed or shipped), as of the date the dataset was generated.",
    "area", delta_color="off")
kpi(cols2[5], "Cancelled", f"{cancelled:,}", k["deals_cancelled"],
    delta_pct(k["deals_cancelled"]),
    "Deals that were approved and then cancelled. They are not counted in the approved totals.",
    "bar", delta_color="inverse")


left, right = st.columns([3, 2])
with left:
    charts.line(
        k["fiscal_year"].astype(str),
        {"Approved amount ($M)": (k["approved_amount"] / 1e6).round(1)},
        title="Approved amount by fiscal year ($M)",
        key="ov_amount",
    )
with right:
    by_program = d.groupby("program", as_index=False)["approved_amount"].sum()
    charts.donut(
        by_program["program"],
        (by_program["approved_amount"] / 1e6).round(1),
        title="Approved amount by program ($M)",
        value_label="Approved amount ($M)",
        center=money(k["approved_amount"].sum()),
        show_pct=True,
        sub="Approved",
        key="ov_program",
    )

c1, c2 = st.columns(2)
with c1:
    charts.bar(
        k["fiscal_year"],
        {
            "Repaid": (k["repaid_amount"] / 1e6).round(1),
            "Outstanding": (k["outstanding_amount"] / 1e6).round(1),
            "Undisbursed": (k["undisbursed_amount"] / 1e6).round(1),
        },
        title="Where approved money stands ($M)",
        stacked=True,
        key="ov_exposure",
    )
with c2:
    charts.line(
        k["fiscal_year"],
        {
            "Small business": k["small_business_share"].round(1),
            "Woman-owned": k["woman_owned_share"].round(1),
            "Minority-owned": k["minority_owned_share"].round(1),
        },
        title="Share of approved amount (%)",
        key="ov_inclusion",
    )

charts.bar(
    k["fiscal_year"].astype(str),
    {"Approved": k["deals_approved"], "Declined": k["deals_declined"], "Cancelled": k["deals_cancelled"]},
    title="Deals by outcome",
    key="ov_outcome",
)

last = k.iloc[-1]
prev = k.iloc[-2] if len(k) > 1 else None
peak = k.loc[k["approved_amount"].idxmax()]
by_prog_year = d.groupby(["fiscal_year", "program"], as_index=False)["approved_amount"].sum()
last_prog = by_prog_year[by_prog_year["fiscal_year"] == last["fiscal_year"]].sort_values("approved_amount", ascending=False)
recorded = approved + declined + cancelled
disb_total = k["disbursed_amount"].sum()
repaid_total = max(disb_total - k["outstanding_amount"].sum(), 0)

lines = [f"Approved amount peaked in **FY{int(peak['fiscal_year'])}** at **{money(peak['approved_amount'])}**."]
if prev is not None and prev["approved_amount"] > 0:
    change = (last["approved_amount"] - prev["approved_amount"]) / prev["approved_amount"] * 100
    lines.append(f"**FY{int(last['fiscal_year'])}** approved {money(last['approved_amount'])}, {change:+.1f}% against FY{int(prev['fiscal_year'])}.")
if not last_prog.empty and last["approved_amount"] > 0:
    lead = last_prog.iloc[0]
    lines.append(f"**{lead['program']}** led FY{int(last['fiscal_year'])} with {lead['approved_amount'] / last['approved_amount'] * 100:.1f}% of the approved amount.")
if prev is not None and prev["avg_deal"] > 0:
    lines.append(f"The average deal was {money(last['avg_deal'])} in FY{int(last['fiscal_year'])}, against {money(prev['avg_deal'])} the year before.")
if recorded:
    lines.append(f"Of {recorded:,} recorded deals, {approved:,} were approved, {declined:,} declined and {cancelled:,} cancelled.")
if disb_total > 0:
    lines.append(f"Outstanding exposure is {k['outstanding_amount'].sum() / disb_total * 100:.1f}% of everything disbursed.")

g1, g2 = st.columns([2, 3])
with g1:
    with st.container(border=True, height=392):
        st.markdown("**At a glance**")
        for line in lines:
            st.markdown(f"- {line}")
with g2:
    charts.funnel(
        ["Approved", "Disbursed", "Repaid"],
        [round(k["approved_amount"].sum() / 1e6, 1), round(disb_total / 1e6, 1), round(repaid_total / 1e6, 1)],
        title="From approval to repayment ($M)",
        height=340,
        key="ov_funnel",
    )


h1, h2 = st.columns(2)
with h1:
    if prev is not None:
        yl, yp = int(last["fiscal_year"]), int(prev["fiscal_year"])
        pa = d.pivot_table(index="program", columns="fiscal_year", values="approved_amount", aggfunc="sum", fill_value=0)
        pa = pa.reindex(columns=[yp, yl], fill_value=0)
        delta = (pa[yl] - pa[yp]).sort_values(ascending=False)
        charts.waterfall(
            f"FY{yp}", pa[yp].sum() / 1e6,
            {p: v / 1e6 for p, v in delta.items()},
            f"FY{yl}", pa[yl].sum() / 1e6,
            title=f"What moved the approved amount, FY{yp} to FY{yl} ($M)",
            height=380,
            key="ov_bridge",
        )
    else:
        st.info("Pick at least two fiscal years to see the bridge.")
with h2:
    bub = pd.DataFrame({
        "Fiscal year": k["fiscal_year"].astype(str),
        "Approved deals": k["deals_approved"],
        "Average deal size ($M)": (k["avg_deal"] / 1e6).round(2),
        "Approved amount ($M)": (k["approved_amount"] / 1e6).round(1),
    })
    charts.bubble(
        bub, "Fiscal year", "Approved deals", "Average deal size ($M)", "Approved amount ($M)",
        title="Deals vs deal size, one dot per fiscal year (dot size = amount)",
        height=380,
        key="ov_bubble",
    )


hm = d.groupby(["program", "fiscal_year"], as_index=False)["approved_amount"].sum()
hm["approved_amount"] = (hm["approved_amount"] / 1e6).round(1)
charts.heatmap(
    hm.rename(columns={"program": "Program", "fiscal_year": "Fiscal year", "approved_amount": "Approved amount ($M)"}),
    "Fiscal year", "Program", "Approved amount ($M)",
    title="Approved amount by program and fiscal year ($M)",
    height=300,
    key="ov_heatmap",
)


years_k = k["fiscal_year"].tolist()
sc = d.groupby("program", as_index=False)[["deals_approved", "deals_declined", "approved_amount"]].sum()
trend = d.pivot_table(index="program", columns="fiscal_year", values="approved_amount", aggfunc="sum", fill_value=0).reindex(columns=years_k, fill_value=0)
sc["Trend"] = [(trend.loc[p] / 1e6).round(1).tolist() for p in sc["program"]]
sc["Share"] = sc["approved_amount"] / sc["approved_amount"].sum() * 100
decided_p = sc["deals_approved"] + sc["deals_declined"]
sc["Approval rate"] = (sc["deals_approved"] / decided_p.where(decided_p > 0) * 100).fillna(0)
sc["approved_amount"] = (sc["approved_amount"] / 1e6).round(1)
sc = sc.sort_values("approved_amount", ascending=False).rename(columns={
    "program": "Program", "deals_approved": "Approved deals", "deals_declined": "Declined deals",
    "approved_amount": "Approved amount ($M)",
})
with st.container(border=True):
    st.markdown("**Program scorecard**")
    st.dataframe(
        sc[["Program", "Approved amount ($M)", "Share", "Approved deals", "Declined deals", "Approval rate", "Trend"]],
        hide_index=True,
        width="stretch",
        column_config={
            "Share": st.column_config.ProgressColumn("Share of approved", format="%.1f%%", min_value=0, max_value=100),
            "Approval rate": st.column_config.NumberColumn(format="%.2f%%"),
            "Trend": st.column_config.LineChartColumn("Approved amount by year ($M)", y_min=0),
        },
    )