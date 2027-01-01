import streamlit as st
import numpy as np
import pandas as pd

from queries import entity_detail, markets
from ui import charts, maps
from ui.components import delta_pct, delta_pts, kpi, money, period_filters
from ui.profile import UNNAMED, profile_dialog
from ui.regions import region_map

st.title("Markets")
subtitle = st.empty()

DIMS = {"Country": "country_name", "Fiscal year": "fiscal_year", "Program": "program", "Region": "region"}
MEASURES = {
    "Approved deals": "deals_approved",
    "Declined deals": "deals_declined",
    "Approved amount ($M)": "approved_amount",
    "Disbursed ($M)": "disbursed_amount",
    "Outstanding ($M)": "outstanding_amount",
    "Countries with approved deals": "market",
}
AGGS = {"Sum": "sum", "Average": "mean", "Median": "median", "Min": "min", "Max": "max"}
LABEL = {**{v: k for k, v in DIMS.items()}, **{v: k for k, v in MEASURES.items()}}


@st.dialog("Market profile", width="large")
def country_dialog(name, rank, n_markets, cd):
    st.markdown(f"### {name}")
    st.caption(f"Ranked #{rank} of {n_markets} markets by approved amount in the selected period")
    m = st.columns(4)
    m[0].metric("Approved amount", money(cd["approved_amount"].sum()), border=True)
    m[1].metric("Approved deals", f"{int(cd['deals_approved'].sum()):,}", border=True)
    m[2].metric("Declined deals", f"{int(cd['deals_declined'].sum()):,}", border=True)
    m[3].metric("Outstanding", money(cd["outstanding_amount"].sum()), border=True)
    yr = cd.groupby("fiscal_year", as_index=False)["approved_amount"].sum()
    pr = cd.groupby("program", as_index=False)["approved_amount"].sum()
    pr = pr[pr["approved_amount"] > 0]
    a, b = st.columns([3, 2])
    with a:
        if len(yr) > 1:
            charts.bar(
                yr["fiscal_year"],
                {"Approved amount ($M)": (yr["approved_amount"] / 1e6).round(1)},
                title="Approved amount by fiscal year ($M)",
                height=280,
                key=f"cd_year_{name}",
            )
    with b:
        if not pr.empty:
            charts.donut(
                pr["program"],
                (pr["approved_amount"] / 1e6).round(1),
                title="Program mix ($M)",
                label="Program",
                value_label="Approved amount ($M)",
                height=280,
                show_pct=True,
                key=f"cd_prog_{name}",
            )


@st.dialog("Pivot table", width="large")
def pivot_dialog(data):
    r1, r2 = st.columns(2)
    rows = r1.multiselect("Rows", list(DIMS), default=["Country"])
    cols = r2.multiselect("Columns", [x for x in DIMS if x not in rows])
    v1, v2 = st.columns(2)
    values = v1.multiselect("Values", list(MEASURES), default=["Approved amount ($M)"])
    agg = v2.selectbox("Aggregate", list(AGGS))
    o1, o2, o3 = st.columns(3)
    show = o1.selectbox("Show as", ["Values", "% of column total"], disabled=agg != "Sum")
    top_n = o2.number_input("Top rows (0 = all)", min_value=0, value=25, step=5)
    totals = o3.toggle("Totals", value=True)
    if agg != "Sum":
        show = "Values"
    if not rows or not values:
        st.info("Pick at least one row field and one value.")
        return

    work = data.copy()
    work["market"] = work["country_name"].where(work["approved_amount"] > 0)
    work["fiscal_year"] = work["fiscal_year"].astype(str)
    for label, col in MEASURES.items():
        if "($M)" in label:
            work[col] = work[col] / 1e6

    value_cols = [MEASURES[v] for v in values]
    agg_map = {c: ("nunique" if c == "market" else AGGS[agg]) for c in value_cols}
    pv = pd.pivot_table(
        work,
        index=[DIMS[r] for r in rows],
        columns=[DIMS[c] for c in cols] or None,
        values=value_cols,
        aggfunc=agg_map,
        fill_value=0,
        margins=totals and show == "Values",
        margins_name="Total",
    )

    def flat(c):
        parts = c if isinstance(c, tuple) else (c,)
        return " · ".join(str(LABEL.get(p, p)) for p in parts if p != "")

    pv.columns = [flat(c) for c in pv.columns]
    if show != "Values":
        pv = (pv.div(pv.sum().replace(0, np.nan)) * 100).fillna(0)

    is_total = pv.index.get_level_values(0) == "Total"
    body, tot = pv[~is_total], pv[is_total]
    if rows[0] == "Fiscal year":
        body = body.sort_index()
    else:
        body = body.sort_values(pv.columns[0], ascending=False)
    if top_n:
        body = body.head(int(top_n))
    pv = pd.concat([body, tot]).round(1).reset_index().rename(columns=LABEL)

    cfg = None
    if show != "Values":
        cfg = {c: st.column_config.NumberColumn(format="%.1f%%") for c in pv.columns[len(rows):]}
    st.dataframe(pv, hide_index=True, width="stretch", height=380, column_config=cfg)
    st.caption(f"{len(pv):,} rows · uses the period and programs chosen on the page")

df = markets()
years = sorted(df["fiscal_year"].unique().tolist())
programs = sorted(df["program"].unique().tolist())

y_min, y_max, selected = period_filters("mk", years, programs)

scope = "All programs" if len(selected) == len(programs) else ", ".join(selected)
subtitle.caption(f"{scope} · FY{y_min}–FY{y_max}")

d = df[df["fiscal_year"].between(y_min, y_max) & df["program"].isin(selected)]
d = d.assign(region=d["country_name"].map(region_map(tuple(sorted(d["country_name"].unique())), "Continent")))
num = ["deals_approved", "deals_declined", "approved_amount", "disbursed_amount", "outstanding_amount"]
c = d.groupby("country_name", as_index=False)[num].sum()
c = c[c["approved_amount"] > 0].sort_values("approved_amount", ascending=False).reset_index(drop=True)
if c.empty:
    st.info("No approved deals match the selected filters.")
    st.stop()

year_list = sorted(d["fiscal_year"].unique())
cy = d.groupby(["fiscal_year", "country_name"], as_index=False)["approved_amount"].sum()
cy = cy[cy["approved_amount"] > 0]
total = c["approved_amount"].sum()

detailed = st.session_state.get("detailed", False)

countries_series = cy.groupby("fiscal_year")["country_name"].nunique().reindex(year_list, fill_value=0)
top = c.iloc[0]
top_series = cy[cy["country_name"] == top["country_name"]].set_index("fiscal_year")["approved_amount"].reindex(year_list, fill_value=0)
conc_series = cy.groupby("fiscal_year")["approved_amount"].apply(
    lambda s: s.nlargest(5).sum() / s.sum() * 100 if s.sum() else 0
).reindex(year_list, fill_value=0)
top5_share = c.head(5)["approved_amount"].sum() / total * 100

first_year = df[df["approved_amount"] > 0].groupby("country_name")["fiscal_year"].min()
new_markets = first_year[first_year > years[0]]
new_series = new_markets.value_counts().reindex(year_list, fill_value=0)
new_count = int(new_markets.between(y_min, y_max).sum())

is_us = cy["country_name"].str.contains("United States", case=False, na=False)
year_total = cy.groupby("fiscal_year")["approved_amount"].sum().reindex(year_list, fill_value=0)
year_us = cy[is_us].groupby("fiscal_year")["approved_amount"].sum().reindex(year_list, fill_value=0)
abroad_series = ((1 - year_us / year_total.where(year_total > 0)) * 100).fillna(0)
abroad_share = (1 - cy[is_us]["approved_amount"].sum() / total) * 100

cols = st.columns(5)
kpi(cols[0], "Countries served", f"{len(c):,}", countries_series,
    delta_pct(countries_series),
    "Number of countries with at least one approved deal in the selected years and programs.",
    "bar", delta_color="off")
kpi(cols[1], "Top market", top["country_name"], top_series,
    f"{top['approved_amount'] / total * 100:.1f}% of approved amount",
    "The country with the highest approved amount. The sparkline is that country's approved amount by year.",
    "area", delta_color="off")
kpi(cols[2], "Top-5 concentration", f"{top5_share:.1f}%", conc_series,
    delta_pts(conc_series),
    "Share of the approved amount that went to the five largest markets. A high number means few countries dominate.",
    "line", delta_color="off")
kpi(cols[3], "New markets", f"{new_count:,}", new_series,
    delta_pct(new_series),
    "Countries whose first approved deal in the dataset falls inside the selected years. The dataset's first year is excluded, because every country would count as new there.",
    "bar", delta_color="off")
kpi(cols[4], "Outside the US", f"{abroad_share:.1f}%", abroad_series,
    delta_pts(abroad_series),
    "Share of the approved amount where the credit risk is outside the United States. US entries are mostly working-capital deals.",
    "line", delta_color="off")

METRICS = {
    "Approved amount": ("approved_amount", True),
    "Approved deals": ("deals_approved", False),
    "Outstanding exposure": ("outstanding_amount", True),
    "Declined deals": ("deals_declined", False),
}


@st.fragment
def map_section(d, year_list, total, num):
    if st.session_state.get("mk_view") != "region":
        choice = st.segmented_control(
            "Map metric", list(METRICS) + ["Regions"], default="Approved amount", key="mk_metric", label_visibility="collapsed"
        ) or "Approved amount"
        if choice == "Regions":
            st.session_state["mk_view"] = "region"
            st.rerun(scope="fragment")
        col, is_money = METRICS[choice]
        cm = d.groupby("country_name", as_index=False)[num].sum()
        missing = maps.world_map(cm, "country_name", col, choice, money=is_money, key="mk_map")
        if missing:
            st.caption("Not shown on the map (name not recognised): " + ", ".join(missing))
        return

    back, lvl = st.columns([1, 5], vertical_alignment="center")
    if back.button("Back", icon=":material/arrow_back:", key="mk_region_back"):
        st.session_state["mk_view"] = "metric"
        st.rerun(scope="fragment")
    level = lvl.segmented_control(
        "Region level", ["Continent", "UN sub-region"], default="Continent", key="mk_region_level", label_visibility="collapsed"
    ) or "Continent"

    rmap = region_map(tuple(sorted(d["country_name"].unique())), level)
    r = d.assign(region=d["country_name"].map(rmap))
    reg_tot = r.groupby("region")["approved_amount"].sum().sort_values(ascending=False)
    reg_tot = reg_tot[reg_tot > 0]
    reg_year = r.groupby(["fiscal_year", "region"])["approved_amount"].sum().unstack(fill_value=0).reindex(year_list, fill_value=0)
    ysum = reg_year.sum(axis=1)
    reg_share = reg_year.div(ysum.where(ysum > 0), axis=0).fillna(0) * 100

    rc = d.groupby("country_name", as_index=False)["approved_amount"].sum()
    rc["region_total"] = rc["country_name"].map(rmap).map(reg_tot)
    maps.world_map(rc, "country_name", "region_total", "Region total approved", key="mk_region_map")
    st.caption("Each country is shaded by its region's total, so every country in a region shares one colour.")

    g1, g2 = st.columns(2)
    with g1:
        charts.bar(
            reg_tot.index,
            {"Approved amount ($M)": (reg_tot / 1e6).round(1)},
            title="Approved amount by region ($M)",
            x_label="Region",
            horizontal=True,
            height=420,
            key="mk_region_bar",
        )
    with g2:
        charts.share_over_time(
            year_list,
            {n: reg_share[n].round(1) for n in reg_tot.head(8).index},
            title="Regional share of approved amount over time (%)",
            height=420,
            key="mk_region_share",
        )

    rows = []
    for region, g in r.groupby("region"):
        cs = g.groupby("country_name")["approved_amount"].sum().sort_values(ascending=False)
        cs = cs[cs > 0]
        if cs.empty:
            continue
        reg_amt = cs.sum()
        rows.append({
            "Region": region,
            "Approved amount ($M)": round(reg_amt / 1e6, 1),
            "Share": reg_amt / total * 100,
            "Countries": len(cs),
            "Largest countries": ", ".join(f"{n} {v / reg_amt * 100:.0f}%" for n, v in cs.head(3).items()),
        })
    with st.container(border=True):
        st.markdown("**Regions at a glance**")
        st.dataframe(
            pd.DataFrame(rows).sort_values("Approved amount ($M)", ascending=False),
            hide_index=True,
            width="stretch",
            column_config={"Share": st.column_config.ProgressColumn("Share of approved", format="%.1f%%", min_value=0, max_value=100)},
        )
    unmatched = sorted(n for n, reg in rmap.items() if reg == "Other")
    if unmatched:
        st.caption("Not matched to a region: " + ", ".join(unmatched))


map_section(d, year_list, total, num)
left, right = st.columns(2)
with left:
    top15 = c.head(15)
    charts.bar(
        top15["country_name"],
        {"Approved amount ($M)": (top15["approved_amount"] / 1e6).round(1)},
        title="Top 15 markets by approved amount ($M)",
        x_label="Country",
        horizontal=True,
        height=460,
        key="mk_top15",
    )
with right:
    top5 = c.head(5)["country_name"].tolist()
    wide = cy[cy["country_name"].isin(top5)].pivot_table(
        index="fiscal_year", columns="country_name", values="approved_amount", aggfunc="sum", fill_value=0
    ).reindex(year_list, fill_value=0)
    series = {n: (wide[n] / 1e6).round(1) for n in top5 if n in wide.columns}
    charts.area(
        year_list,
        series,
        title="Top 5 markets over time ($M)",
        height=460,
        key="mk_top5_time",
    )

c1, c2 = st.columns(2)
with c1:
    top10 = c.head(10)
    charts.bar(
        top10["country_name"],
        {
            "Disbursed": (top10["disbursed_amount"] / 1e6).round(1),
            "Outstanding": (top10["outstanding_amount"] / 1e6).round(1),
        },
        title="Disbursed vs outstanding, top 10 markets ($M)",
        x_label="Country",
        horizontal=True,
        height=420,
        key="mk_exposure",
    )
with c2:
    by_deals = c.nlargest(10, "deals_approved")
    charts.bar(
        by_deals["country_name"],
        {"Approved deals": by_deals["deals_approved"]},
        title="Top 10 markets by number of approved deals",
        x_label="Country",
        horizontal=True,
        height=420,
        key="mk_deals",
    )
    
r1, r2 = st.columns(2)
with r1:
    s1, s2 = st.columns(2)
    base = s1.selectbox("From", years, index=0, key="mk_from", format_func=lambda y: f"FY{y}")
    target = s2.selectbox("To", years, index=min(1, len(years) - 1), key="mk_to", format_func=lambda y: f"FY{y}")
    if base == target:
        st.info("Pick two different fiscal years to compare.")
    else:
        scoped = df[df["program"].isin(selected)]
        cur = scoped[scoped["fiscal_year"] == target].groupby("country_name")["approved_amount"].sum()
        prev = scoped[scoped["fiscal_year"] == base].groupby("country_name")["approved_amount"].sum()
        change = cur.sub(prev, fill_value=0)
        change = change[change != 0]
        if change.empty:
            st.info("No change between these two fiscal years for the selected programs.")
        else:
            movers = pd.concat([change.nlargest(8), change.nsmallest(8)])
            movers = movers[~movers.index.duplicated()].sort_values(ascending=False)
            charts.bar(
                movers.index,
                {"Grew": (movers.clip(lower=0) / 1e6).round(1), "Shrank": (movers.clip(upper=0) / 1e6).round(1)},
                title=f"Biggest changes: FY{base} to FY{target} ($M)",
                x_label="Country",
                stacked=True,
                horizontal=True,
                height=400,
                key="mk_movers",
            )
with r2:
    min_deals = st.number_input("Minimum decided deals (approved + declined)", min_value=1, value=20, step=5, key="mk_min_deals")
    dr = d.groupby("country_name", as_index=False)[["deals_approved", "deals_declined"]].sum()
    dr["decided"] = dr["deals_approved"] + dr["deals_declined"]
    dr = dr[(dr["decided"] >= min_deals) & (dr["deals_declined"] > 0)]
    dr["rate"] = dr["deals_declined"] / dr["decided"] * 100
    dr = dr.nlargest(15, "rate")
    if dr.empty:
        st.info("No market has that many decided deals with a decline.")
    else:
        charts.bar(
            dr["country_name"],
            {"Decline rate (%)": dr["rate"].round(2)},
            title="Highest decline rates (%)",
            x_label="Country",
            horizontal=True,
            height=380,
            key="mk_decline",
        )
        
if detailed:    
    # Market lifecycle and concentration
    no_us = st.toggle("Leave the United States out of the lifecycle and concentration charts", key="mk_life_no_us")
    is_us = lambda s: s.str.contains("United States", case=False, na=False)
    pf = df[df["program"].isin(selected) & (df["approved_amount"] > 0)]
    cyl = cy
    if no_us:
        pf = pf[~is_us(pf["country_name"])]
        cyl = cy[~is_us(cy["country_name"])]

    msets = {y: set(pf.loc[pf["fiscal_year"] == y, "country_name"]) for y in years}
    m_first = pf.groupby("country_name")["fiscal_year"].min()
    life_rows = []
    for y in [y for y in year_list if y > years[0]]:
        cur, prev = msets.get(y, set()), msets.get(y - 1, set())
        new_n = sum(1 for c_ in cur if m_first[c_] == y)
        ret_n = len(cur & prev)
        life_rows.append({
            "year": y,
            "New": new_n,
            "Returning": ret_n,
            "Came back": len(cur) - ret_n - new_n,
            "Dropped out": -len(prev - cur),
        })
    life = pd.DataFrame(life_rows)

    if life.empty or cyl.empty:
        st.info("Pick at least two fiscal years to see the market lifecycle.")
    else:
        amt = cyl.set_index(["fiscal_year", "country_name"])["approved_amount"]
        by_yr = amt.groupby(level=0)
        hhi = ((amt / by_yr.transform("sum") * 100) ** 2).groupby(level=0).sum().reindex(year_list, fill_value=0)
        top5y = by_yr.apply(lambda s: s.nlargest(5).sum() / s.sum() * 100 if s.sum() else 0).reindex(year_list, fill_value=0)
        top1y = by_yr.apply(lambda s: s.max() / s.sum() * 100 if s.sum() else 0).reindex(year_list, fill_value=0)

        l1, l2, l3 = st.columns([3, 2, 2])
        with l1:
            charts.bar(
                life["year"],
                {c_: life[c_] for c_ in ("New", "Returning", "Came back", "Dropped out")},
                title="Markets by status each year (bars below zero dropped out)",
                stacked=True,
                height=400,
                key="mk_life_status",
            )
        with l2:
            charts.line(
                year_list,
                {"Top-5 share (%)": top5y.round(1), "Largest market (%)": top1y.round(1)},
                title="Concentration of approved amount (%)",
                height=400,
                key="mk_conc",
            )
        with l3:
            charts.line(
                year_list,
                {"HHI": hhi.round(0)},
                title="Concentration index (HHI)",
                height=400,
                key="mk_hhi",
            )
        st.caption(
            "New: first approved deal in that country ever. Returning: also active the year before. Came back: active earlier but not last year. "
            "Dropped out: active last year, absent this year. The first fiscal year is skipped, because every country would count as new. "
            f"HHI went from {hhi.iloc[0]:,.0f} in FY{year_list[0]} to {hhi.iloc[-1]:,.0f} in FY{year_list[-1]}. "
            "It adds up each market's squared share, so higher means fewer markets dominate, and above roughly 1,800 is usually called highly concentrated. "
            "The United States counts as a market (mostly working-capital deals), so it can dominate. Use the toggle to see the foreign markets alone."
        )
        
    # Growth vs size
    st.markdown("**Growth vs size**")
    gs_ctrl, _ = st.columns(2)
    min_amt = gs_ctrl.number_input("Minimum approved amount per market ($M)", min_value=0, value=100, step=50, key="mk_gs_min")

    if len(year_list) < 2:
        st.info("Pick at least two fiscal years to compare growth with size.")
    else:
        half = max(1, len(year_list) // 2)
        recent_y, earlier_y = year_list[-half:], year_list[-2 * half:-half]
        gv = pd.DataFrame({
            "size": d.groupby("country_name")["approved_amount"].sum(),
            "cur": d[d["fiscal_year"].isin(recent_y)].groupby("country_name")["approved_amount"].sum(),
            "prv": d[d["fiscal_year"].isin(earlier_y)].groupby("country_name")["approved_amount"].sum(),
            "out": d.groupby("country_name")["outstanding_amount"].sum(),
        }).fillna(0)
        gv = gv[gv["size"] >= min_amt * 1e6]
        new_cnt = int(((gv["prv"] == 0) & (gv["cur"] > 0)).sum())
        gv = gv[gv["prv"] > 0]
        gv["growth"] = ((gv["cur"] - gv["prv"]) / gv["prv"] * 100).clip(upper=1000)
        if gv.empty:
            st.info("No market meets that minimum. Lower it to see more.")
        else:
            gb = pd.DataFrame({
                "Country": gv.index,
                "Approved amount ($M)": (gv["size"] / 1e6).round(1).values,
                "Growth (%)": gv["growth"].round(1).values,
                "Outstanding ($M)": (gv["out"] / 1e6).round(1).values,
            })
            med = gb["Growth (%)"].median()
            charts.bubble(
                gb, "Country", "Approved amount ($M)", "Growth (%)", "Outstanding ($M)",
                title="Markets by size and growth (dot size = outstanding exposure)",
                labels=False,
                x_log=True,
                ref_y=med,
                ref_label="Median",
                y_suffix="%",
                y_min=-100,
                height=480,
                key="mk_growth_size",
            )
            st.caption(
                f"Growth compares FY{recent_y[0]}–FY{recent_y[-1]} with FY{earlier_y[0]}–FY{earlier_y[-1]}. "
                "A dot at -100% is a market with no approvals in the recent half. "
                "Top right is a large market that is growing, bottom right is a large one that is shrinking or has stopped, "
                "top left is a small market that is taking off, and bottom left is a small one fading. "
                f"The dashed line is the median growth ({med:.1f}%), which unusual markets pull around less than an average would. "
                f"{new_cnt} market(s) with no approvals in the earlier half are left out, and growth above 1,000% is capped at 1,000%. "
                "Hover a dot to see the country, or the dashed line to see its value."
            )
            
    # Rank race
    st.markdown("**Rank race**")
    rr_ctrl, _ = st.columns(2)
    rr_n = rr_ctrl.slider("Markets shown", 3, 15, 10, key="mk_rr_n")
    amt_y = d.pivot_table(index="fiscal_year", columns="country_name", values="approved_amount", aggfunc="sum", fill_value=0).reindex(year_list, fill_value=0)
    if no_us:
        amt_y = amt_y.loc[:, ~amt_y.columns.str.contains("United States", case=False)]
    rank_cap = 20
    ranks = amt_y.rank(axis=1, ascending=False, method="min").where(amt_y > 0)
    shown = amt_y.sum().sort_values(ascending=False).head(rr_n).index
    charts.bump(
        year_list,
        {n: ranks[n].clip(upper=rank_cap) for n in shown},
        title=f"Rank of the {rr_n} largest markets by approved amount, by fiscal year",
        max_rank=rank_cap,
        key="mk_rank_race",
    )
    st.caption(
        f"Rank 1 is the market with the most approved amount that year. The markets shown are the largest over the whole period, "
        f"and a rank below {rank_cap} is drawn at {rank_cap}. A gap in a line means no approvals that year. "
        "Hover a line to follow one country. It follows the Programs filter, and the United States toggle above the lifecycle charts."
    )

    # Market depth
    st.markdown("**Market depth**")
    ed_all = entity_detail()
    ed_all = ed_all[ed_all["fiscal_year"].between(y_min, y_max) & ed_all["program"].isin(selected) & (ed_all["approved_amount"] > 0)]
    dp = ed_all.groupby("country_name").agg(
        exporters=("exporter", lambda s: s[~s.isin(UNNAMED)].nunique()),
        industries=("naics_sic_code", "nunique"),
        lenders=("lender", lambda s: s[s != "Unknown"].nunique()),
    )
    ed = ed_all[~is_us(ed_all["country_name"])] if no_us else ed_all
    rank_c = ed.groupby("country_name")["approved_amount"].sum().sort_values(ascending=False)
    top15, top10 = rank_c.head(15).index, rank_c.head(10).index


    def mix_pct(by):
        m = ed[ed["country_name"].isin(top10)].pivot_table(
            index="country_name", columns=by, values="approved_amount", aggfunc="sum", fill_value=0
        ).reindex(top10)
        return m.div(m.sum(axis=1).where(m.sum(axis=1) > 0), axis=0).fillna(0) * 100


    pm, tm = mix_pct("program"), mix_pct("term")
    p1, p2 = st.columns(2)
    with p1:
        charts.bar(
            top15,
            {
                "Exporters": dp.loc[top15, "exporters"],
                "Industries": dp.loc[top15, "industries"],
                "Lenders": dp.loc[top15, "lenders"],
            },
            title="Breadth of the 15 largest markets: exporters, industries and lenders",
            x_label="Country",
            horizontal=True,
            height=480,
            key="mk_depth_breadth",
        )
    with p2:
        charts.bar(
            pm.index,
            {p: pm[p].round(1) for p in pm.columns},
            title="Program mix of the 10 largest markets (% of approved amount)",
            x_label="Country",
            stacked=True,
            horizontal=True,
            height=480,
            key="mk_depth_program",
        )

    q1, q2 = st.columns(2)
    with q1:
        charts.bar(
            tm.index,
            {t_: tm[t_].round(1) for t_ in tm.columns},
            title="Term mix of the 10 largest markets (% of approved amount)",
            x_label="Country",
            stacked=True,
            horizontal=True,
            height=420,
            key="mk_depth_term",
        )
    with q2:
        top_ex = ed[~ed["exporter"].isin(UNNAMED)].groupby(["country_name", "exporter"])["approved_amount"].sum().groupby(level=0).max()
        dep_share = (top_ex / rank_c.reindex(top_ex.index) * 100).reindex(top15).dropna()
        charts.bar(
            dep_share.index,
            {"Largest exporter's share (%)": dep_share.round(1)},
            title="How dependent is each market on one exporter? (%)",
            x_label="Country",
            horizontal=True,
            height=420,
            key="mk_depth_dependence",
        )
    st.caption(
        "Breadth counts the different exporters, industries and lenders with approved deals in each market, so a long bar means a market served by many parties. "
        "The mix charts show how each market's approved amount splits across programs and terms (a bar of one colour means a single program or term). "
        "The last chart shows the share of each market's approved amount that came from its single largest exporter, so a high number means one company drives the market. "
        "Exporters recorded as Unknown or Multiple - Exporters are not counted as a company. It follows the period bar, the Programs filter and the United States toggle above."
    )
else:
    st.caption("Switch on 'Detailed analysis' at the top of the page for more charts.")
    
    
t = c.copy()
t["Share"] = t["approved_amount"] / total * 100
for col in ("approved_amount", "disbursed_amount", "outstanding_amount"):
    t[col] = (t[col] / 1e6).round(1)
t = t.rename(columns={
    "country_name": "Country",
    "deals_approved": "Approved deals",
    "approved_amount": "Approved amount ($M)",
    "disbursed_amount": "Disbursed ($M)",
    "outstanding_amount": "Outstanding ($M)",
})
if detailed:
    t["Exporters"] = t["Country"].map(dp["exporters"]).fillna(0).astype(int)
    t["Industries"] = t["Country"].map(dp["industries"]).fillna(0).astype(int)
    t["Lenders"] = t["Country"].map(dp["lenders"]).fillna(0).astype(int)
@st.fragment
def markets_table(t, d, y_min, y_max, selected):
    wanted = ["Country", "Approved deals", "Exporters", "Industries", "Lenders", "Approved amount ($M)", "Share", "Disbursed ($M)", "Outstanding ($M)"]
    data = t[[c for c in wanted if c in t.columns]].copy()
    data.insert(0, "View", ":material/open_in_full: View")

    def on_view():
        st.session_state["mk_open"] = st.session_state["mk_click"]["row"]

    with st.container(border=True):
        head, b_piv = st.columns([5, 1.6], vertical_alignment="center")
        head.markdown(f"**All markets** ({len(t)})")
        if b_piv.button("Pivot table", icon=":material/pivot_table_chart:", key="mk_pivot", width="stretch"):
            pivot_dialog(d)
        st.dataframe(
            data,
            hide_index=True,
            height=340,
            width="stretch",
            column_config={
                "View": st.column_config.ButtonColumn("", type="tertiary", on_click=on_view, key="mk_click", width="small"),
                "Share": st.column_config.ProgressColumn("Share of approved", format="%.1f%%", min_value=0, max_value=100),
            },
        )
    idx = st.session_state.pop("mk_open", None)
    if idx is not None:
        name = t.iloc[idx]["Country"]
        ent = entity_detail()
        ent = ent[ent["fiscal_year"].between(y_min, y_max) & ent["program"].isin(selected) & (ent["country_name"] == name)]
        profile_dialog(
            "market", name, ent,
            note=f"Ranked #{idx + 1} of {len(t)} markets by approved amount · follows the period and programs chosen on the page",
        )


markets_table(t, d, y_min, y_max, selected)