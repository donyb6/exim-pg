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
    if p == "All":
        st.session_state["ov_programs"] = programs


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