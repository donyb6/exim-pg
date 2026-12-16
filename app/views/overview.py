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

f1, f2, _ = st.columns([4, 1.4, 3])
with st.container(horizontal=True, vertical_alignment="center", gap="small"):
    preset = st.segmented_control(
        "Period",
        ["Last 3", "Last 5", "Last 10", "All", "Custom"],
        default="All",
        label_visibility="collapsed",
        key="ov_preset",
    ) or "All"
    with st.popover("Filters", icon=":material/tune:"):
        custom = st.select_slider(
            "Custom fiscal years",
            options=years,
            value=(years[0], years[-1]),
            disabled=preset != "Custom",
            key="ov_years",
        )
        chosen = st.pills("Programs", programs, selection_mode="multi", default=programs, key="ov_programs")
        st.caption('Choose "Custom" in the period bar to use the fiscal-year range.')

selected = chosen or programs
if preset in PRESETS:
    y_min = years[-PRESETS[preset]:][0]
    y_max = years[-1]
elif preset == "Custom":
    y_min, y_max = custom
else:
    y_min, y_max = years[0], years[-1]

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
        key="ov_amount",
    )
with right:
    by_program = d.groupby("program", as_index=False)["approved_amount"].sum()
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