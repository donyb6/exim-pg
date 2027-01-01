import numpy as np
import pandas as pd
import streamlit as st

from queries import entity_detail, exporter_detail
from ui import charts, maps
from ui.components import delta_pct, delta_pts, kpi, money, name_caveat, period_filters
from functools import partial
from ui.profile import selectable_table as _selectable_table
from ui.profile import UNNAMED
from ui.sectors import sector_of


st.title("Exporters & Industries")
subtitle = st.empty()

df = exporter_detail()
df["exporter"] = df["exporter"].fillna("Unknown")
years = sorted(df["fiscal_year"].unique().tolist())
programs = sorted(df["program"].unique().tolist())

y_min, y_max, selected = period_filters("ex", years, programs)
selectable_table = partial(_selectable_table, loader=entity_detail, y_min=y_min, y_max=y_max, selected=selected)
scope = "All programs" if len(selected) == len(programs) else ", ".join(selected)
subtitle.caption(f"{scope} · FY{y_min}–FY{y_max}")

d = df[df["fiscal_year"].between(y_min, y_max) & df["program"].isin(selected)]
a = d[d["approved_amount"] > 0]
if a.empty:
    st.info("No approved deals match the selected filters.")
    st.stop()

total = a["approved_amount"].sum()
year_list = sorted(a["fiscal_year"].unique())
num = ["deals_approved", "approved_amount", "outstanding_amount", "small_business_amount", "woman_owned_amount", "minority_owned_amount"]


def short(s, n=44):
    return s if len(s) <= n else s[: n - 1] + "…"

detailed = st.session_state.get("detailed", False)

# KPI inputs
by_exp = a.groupby("exporter")["approved_amount"].sum().drop("Unknown", errors="ignore").sort_values(ascending=False)
exp_year = a.groupby("fiscal_year")["exporter"].nunique().reindex(year_list, fill_value=0)
top_name = by_exp.index[0]
top_series = a[a["exporter"] == top_name].groupby("fiscal_year")["approved_amount"].sum().reindex(year_list, fill_value=0)
loc_year = a.groupby("fiscal_year")["state_name"].nunique().reindex(year_list, fill_value=0)
ind_year = a.groupby("fiscal_year")["naics_sic_code"].nunique().reindex(year_list, fill_value=0)

sets = {y: set(a[a["fiscal_year"] == y]["exporter"]) for y in year_list}
retention = pd.Series(
    [len(sets[y] & sets[year_list[i - 1]]) / len(sets[y]) * 100 if i and sets[y] else 0 for i, y in enumerate(year_list)],
    index=year_list,
)
repeat_share = (a.groupby("exporter")["fiscal_year"].nunique() > 1).mean() * 100

cols = st.columns(5)
kpi(cols[0], "Exporters", f"{a['exporter'].nunique():,}", exp_year,
    delta_pct(exp_year),
    "Number of different exporter companies with at least one approved deal in the selected years and programs.",
    "bar", delta_color="off")
kpi(cols[1], "Top exporter", top_name, top_series,
    f"{by_exp.iloc[0] / total * 100:.1f}% of approved amount",
    "The exporter with the highest approved amount. The sparkline is that company's approved amount by year.",
    "area", delta_color="off")
kpi(cols[2], "Locations", f"{a['state_name'].nunique():,}", loc_year,
    delta_pct(loc_year),
    "Number of different exporter locations (states, provinces or regions) with approved deals.",
    "bar", delta_color="off")
kpi(cols[3], "Industries", f"{a['naics_sic_code'].nunique():,}", ind_year,
    delta_pct(ind_year),
    "Number of different industry codes (NAICS or SIC) among approved deals.",
    "bar", delta_color="off")
kpi(cols[4], "Repeat exporters", f"{repeat_share:.1f}%", retention.iloc[1:] if len(retention) > 2 else retention,
    delta_pts(retention),
    "Share of exporters with approved deals in more than one fiscal year. The sparkline shows, for each year, the share of that year's exporters who were also active the year before.",
    "line", delta_color="off")

# Map
metrics = {
    "Approved amount": ("approved_amount", True),
    "Approved deals": ("deals_approved", False),
    "Small-business amount": ("small_business_amount", True),
    "Woman-owned amount": ("woman_owned_amount", True),
    "Minority-owned amount": ("minority_owned_amount", True),
}
metric = st.segmented_control(
    "Map metric", list(metrics), default="Approved amount", key="ex_metric", label_visibility="collapsed"
) or "Approved amount"
metric_col, is_money = metrics[metric]
sm = a.groupby(["state_code", "state_name"], as_index=False)[num].sum()
maps.us_map(sm, "state_code", "state_name", metric_col, metric, money=is_money, key="ex_map")
outside = sm[~sm["state_code"].isin(maps.US_STATES)]
if not outside.empty:
    st.caption(
        f"The map covers the 50 US states and DC. Exporters in {outside['state_name'].nunique()} other locations "
        f"({int(outside['deals_approved'].sum()):,} approved deals) appear in the charts and the Locations table."
    )
    
# Top exporters and industries
ind = (
    a.groupby(["naics_sic_code", "product_description"], as_index=False)[["deals_approved", "approved_amount"]]
    .sum()
    .sort_values("approved_amount", ascending=False)
)
left, right = st.columns(2)
with left:
    top_exp = by_exp.head(15)
    charts.bar(
        top_exp.index,
        {"Approved amount ($M)": (top_exp / 1e6).round(1)},
        title="Top 15 exporters by approved amount ($M)",
        x_label="Exporter",
        horizontal=True,
        height=460,
        key="ex_top_exp",
    )
with right:
    top_ind = ind.head(15)
    charts.bar(
        top_ind["product_description"].map(short),
        {"Approved amount ($M)": (top_ind["approved_amount"] / 1e6).round(1)},
        title="Top 15 industries by approved amount ($M)",
        x_label="Industry",
        horizontal=True,
        height=460,
        key="ex_top_ind",
    )

# Industries over time and ownership by state
c1, c2 = st.columns(2)
with c1:
    top5 = ind.head(5)["product_description"].tolist()
    wide = a.groupby(["fiscal_year", "product_description"])["approved_amount"].sum().unstack(fill_value=0).reindex(year_list, fill_value=0)
    series = {short(n, 30): (wide[n] / 1e6).round(1) for n in top5 if n in wide.columns}
    charts.area(year_list, series, title="Top 5 industries over time ($M)", height=420, key="ex_ind_time")
with c2:
    ts = sm[sm["approved_amount"] > 0].nlargest(10, "approved_amount")
    charts.bar(
        ts["state_name"],
        {
            "Small business": (ts["small_business_amount"] / ts["approved_amount"] * 100).round(1),
            "Woman-owned": (ts["woman_owned_amount"] / ts["approved_amount"] * 100).round(1),
            "Minority-owned": (ts["minority_owned_amount"] / ts["approved_amount"] * 100).round(1),
        },
        title="Ownership share of approved amount, top 10 locations (%)",
        x_label="Location",
        height=420,
        key="ex_inclusion",
    )
if detailed: 
    # sector roll up
    sec = a.assign(sector=a["naics_sic_code"].map(sector_of))
    sec_tot = sec.groupby("sector")["approved_amount"].sum().sort_values(ascending=False)
    sec_year = sec.groupby(["fiscal_year", "sector"])["approved_amount"].sum().unstack(fill_value=0).reindex(year_list, fill_value=0)
    sec_share = sec_year.div(sec_year.sum(axis=1).where(sec_year.sum(axis=1) > 0), axis=0).fillna(0) * 100
    top_sec = sec_tot.head(6).index.tolist()

    s1, s2 = st.columns(2)
    with s1:
        charts.bar(
            sec_tot.index,
            {"Approved amount ($M)": (sec_tot / 1e6).round(1)},
            title="Approved amount by sector ($M)",
            x_label="Sector",
            horizontal=True,
            height=460,
            key="ex_sector_bar",
        )
    with s2:
        charts.share_over_time(
            year_list,
            {n: sec_share[n].round(1) for n in top_sec},
            title="Sector mix over time, top 6 sectors (% of approved amount)",
            height=460,
            key="ex_sector_time",
        )
    st.caption(
        "Sectors come from the first two digits of the industry code (NAICS). Older 4-digit SIC codes are mapped to the nearest sector, "
        "so treat their sector as approximate. The space above the shaded areas is every sector outside the top 6."
    )

    # exporter lifecycle
    pf = df[df["program"].isin(selected) & (df["approved_amount"] > 0) & ~df["exporter"].isin(UNNAMED)]
    sets = {y: set(pf.loc[pf["fiscal_year"] == y, "exporter"]) for y in years}
    first_seen = pf.groupby("exporter")["fiscal_year"].min()
    life_rows = []
    for y in [y for y in year_list if y > years[0]]:
        cur, prev = sets.get(y, set()), sets.get(y - 1, set())
        new_n = sum(1 for e in cur if first_seen[e] == y)
        ret_n = len(cur & prev)
        life_rows.append({
            "year": y,
            "New": new_n,
            "Returning": ret_n,
            "Came back": len(cur) - ret_n - new_n,
            "Dropped out": -len(prev - cur),
            "retention": ret_n / len(prev) * 100 if prev else 0,
            "new_share": new_n / len(cur) * 100 if cur else 0,
        })
    life = pd.DataFrame(life_rows)

    if life.empty:
        st.info("Pick at least two fiscal years to see the exporter lifecycle.")
    else:
        l1, l2 = st.columns([3, 2])
        with l1:
            charts.bar(
                life["year"],
                {c: life[c] for c in ("New", "Returning", "Came back", "Dropped out")},
                title="Exporters by status each year (bars below zero dropped out)",
                stacked=True,
                height=420,
                key="ex_life_status",
            )
        with l2:
            charts.line(
                life["year"],
                {
                    "Retention (% of last year's exporters)": life["retention"].round(1),
                    "New (% of this year's exporters)": life["new_share"].round(1),
                },
                title="Retention and renewal (%)",
                height=420,
                key="ex_life_rates",
            )
        st.caption(
            "New: first approved deal ever. Returning: also active the year before. Came back: active earlier but not last year. "
            "Dropped out: active last year, absent this year. Names marked Unknown or Multiple - Exporters are left out. "
            "The first fiscal year is skipped because every exporter would count as new. It follows the Programs filter, and the period bar picks which years are shown."
        )

    # industry movers
    st.markdown("**Industry movers**")
    mv1, mv2, _ = st.columns([1, 1, 3])
    base_y = mv1.selectbox("From", years, index=0, key="ex_mv_from", format_func=lambda y: f"FY{y}")
    target_y = mv2.selectbox("To", years, index=min(1, len(years) - 1), key="ex_mv_to", format_func=lambda y: f"FY{y}")
    if base_y == target_y:
        st.info("Pick two different fiscal years to compare.")
    else:
        scoped = df[df["program"].isin(selected) & (df["product_description"].fillna("Unknown") != "Unknown")]
        cur = scoped[scoped["fiscal_year"] == target_y].groupby("product_description")["approved_amount"].sum()
        prv = scoped[scoped["fiscal_year"] == base_y].groupby("product_description")["approved_amount"].sum()
        chg = cur.sub(prv, fill_value=0)
        chg = chg[chg != 0]
        if chg.empty:
            st.info("No change between these two fiscal years for the selected programs.")
        else:
            movers = pd.concat([chg.nlargest(8), chg.nsmallest(8)])
            movers = movers[~movers.index.duplicated()].sort_values(ascending=False)
            v1, v2 = st.columns(2)
            with v1:
                charts.bar(
                    [short(i) for i in movers.index],
                    {"Grew": (movers.clip(lower=0) / 1e6).round(1), "Shrank": (movers.clip(upper=0) / 1e6).round(1)},
                    title=f"Biggest industry changes: FY{base_y} to FY{target_y} ($M)",
                    x_label="Industry",
                    stacked=True,
                    horizontal=True,
                    height=520,
                    key="ex_ind_movers",
                )
            with v2:
                from_col, to_col = f"FY{base_y} ($M)", f"FY{target_y} ($M)"
                tbl = pd.DataFrame({
                    "Industry": chg.index,
                    from_col: (prv.reindex(chg.index, fill_value=0) / 1e6).round(1).values,
                    to_col: (cur.reindex(chg.index, fill_value=0) / 1e6).round(1).values,
                })
                tbl["Change ($M)"] = (tbl[to_col] - tbl[from_col]).round(1)
                tbl["Change (%)"] = (tbl["Change ($M)"] / tbl[from_col].where(tbl[from_col] > 0) * 100).round(1)
                tbl = tbl.sort_values("Change ($M)", key=abs, ascending=False)
                with st.container(border=True):
                    st.markdown(f"**All industry changes** ({len(tbl):,})")
                    st.dataframe(tbl, hide_index=True, height=440, width="stretch")
        st.caption(
            "Compares exactly two fiscal years and ignores the period bar, but follows the Programs filter. "
            "A blank percentage means the industry had nothing approved in the first year."
        )
        
    # inclusion by industry
    st.markdown("**Inclusion by industry**")
    ic1, ic2, _ = st.columns([2, 2, 2])
    ic1, ic2, _ = st.columns([2, 1.6, 3], vertical_alignment="top")
    ctrl, _ = st.columns(2)
    with ctrl:
        ic1, ic2 = st.columns([3, 2])
        with ic1:
            incl_kind = st.segmented_control(
                "Ownership type",
                ["Small business", "Woman-owned", "Minority-owned"],
                default="Small business",
                key="ex_incl_kind",
            ) or "Small business"
        with ic2:
            incl_min = st.number_input("Minimum approved ($M)", min_value=0, value=100, step=50, key="ex_incl_min")

    incl_col = {"Small business": "small_business_amount", "Woman-owned": "woman_owned_amount", "Minority-owned": "minority_owned_amount"}[incl_kind]
    ia = (
        a[a["product_description"].fillna("Unknown") != "Unknown"]
        .groupby("product_description")[["approved_amount", "small_business_amount", "woman_owned_amount", "minority_owned_amount"]]
        .sum()
    )
    ia = ia[ia["approved_amount"] >= incl_min * 1e6]
    if ia.empty:
        st.info("No industry reaches that minimum. Lower it to see more.")
    else:
        shares = pd.DataFrame({
            "Small business": ia["small_business_amount"] / ia["approved_amount"] * 100,
            "Woman-owned": ia["woman_owned_amount"] / ia["approved_amount"] * 100,
            "Minority-owned": ia["minority_owned_amount"] / ia["approved_amount"] * 100,
        })
        n1, n2 = st.columns(2)
        with n1:
            top_share = shares[incl_kind].nlargest(15)
            charts.bar(
                [short(i) for i in top_share.index],
                {f"{incl_kind} share (%)": top_share.round(1)},
                title=f"Industries with the highest {incl_kind.lower()} share (%)",
                x_label="Industry",
                horizontal=True,
                height=480,
                key="ex_incl_top",
            )
        with n2:
            big = ia["approved_amount"].nlargest(10).index
            sh = shares.loc[big]
            charts.bar(
                [short(i) for i in big],
                {c: sh[c].round(1) for c in sh.columns},
                title="Ownership shares, 10 largest industries (%)",
                x_label="Industry",
                horizontal=True,
                height=480,
                key="ex_incl_big",
            )
        st.caption(
            f"Share of each industry's approved amount that supported {incl_kind.lower()} companies. "
            "The three types can overlap, so they don't add up to 100%. "
            f"Only industries with at least ${incl_min:,.0f}M approved are ranked, so a tiny industry with one deal can't top the chart."
        )    
        
    # industry to market flow
    st.markdown("**Where each industry sells**")
    fl, _ = st.columns(2)
    with fl:
        f1, f2 = st.columns([3, 2], vertical_alignment="bottom")
        n_ind = f1.slider("Industries shown", 3, 15, 8, key="ex_flow_n")
        no_us = f2.toggle("Leave out the US", key="ex_flow_no_us")

    ent = entity_detail()
    ent = ent[
        ent["fiscal_year"].between(y_min, y_max)
        & ent["program"].isin(selected)
        & (ent["approved_amount"] > 0)
        & (ent["product_description"].fillna("Unknown") != "Unknown")
        & (ent["country_name"].fillna("Unknown") != "Unknown")
    ]
    if no_us:
        ent = ent[~ent["country_name"].str.contains("United States", case=False, na=False)]

    if ent.empty:
        st.info("No industry-to-market data for this selection.")
    else:
        ind_rank = ent.groupby("product_description")["approved_amount"].sum().sort_values(ascending=False)
        sub = ent[ent["product_description"].isin(ind_rank.head(n_ind).index)]
        top_c = sub.groupby("country_name")["approved_amount"].sum().sort_values(ascending=False).head(12).index
        sub = sub.assign(
            source=sub["product_description"].map(short),
            target=sub["country_name"].where(sub["country_name"].isin(top_c), "Other markets"),
        )
        links = sub.groupby(["source", "target"], as_index=False)["approved_amount"].sum()
        links = links.rename(columns={"approved_amount": "value"})
        links["value"] = (links["value"] / 1e6).round(1)
        links = links[links["value"] > 0]
        charts.sankey(links, title="Industries to markets ($M approved)", height=520, key="ex_flow")
        covered = sub["approved_amount"].sum() / ent["approved_amount"].sum() * 100
        st.caption(
            f"The top {n_ind} industries make up {covered:.1f}% of the approved amount shown. "
            "Markets outside the 12 largest are grouped as 'Other markets'. Hover over a block or band to follow one industry or country."
        )
else:
    st.caption("Switch on 'Detailed analysis' at the top of the page for more charts.")
    
    
# Tables
share_cfg = {"Share": st.column_config.ProgressColumn("Share of approved", format="%.1f%%", min_value=0, max_value=100)}
with st.container(border=True):
    name_caveat()
    tab_exp, tab_ind, tab_state = st.tabs(["Exporters", "Industries", "Locations"])
    with tab_exp:
        ex = a.groupby("exporter", as_index=False)[["deals_approved", "approved_amount", "outstanding_amount"]].sum()
        ex = ex.sort_values("approved_amount", ascending=False)
        ex["Share"] = ex["approved_amount"] / total * 100
        for col in ("approved_amount", "outstanding_amount"):
            ex[col] = (ex[col] / 1e6).round(1)
        ex = ex.rename(columns={
            "exporter": "Exporter", "deals_approved": "Approved deals",
            "approved_amount": "Approved amount ($M)", "outstanding_amount": "Outstanding ($M)",
        })
        selectable_table(
            ex, ["Exporter", "Approved deals", "Approved amount ($M)", "Share", "Outstanding ($M)"],
            "ex_exp_table", "exporter", {"exporter": "Exporter"}, share_cfg,
        )
    with tab_ind:
        it = ind.copy()
        it["Share"] = it["approved_amount"] / total * 100
        it["approved_amount"] = (it["approved_amount"] / 1e6).round(1)
        it = it.rename(columns={
            "naics_sic_code": "Code", "product_description": "Industry",
            "deals_approved": "Approved deals", "approved_amount": "Approved amount ($M)",
        })
        selectable_table(
            it, ["Code", "Industry", "Approved deals", "Approved amount ($M)", "Share"],
            "ex_ind_table", "industry", {"naics_sic_code": "Code", "product_description": "Industry"}, share_cfg,
        )
    with tab_state:
        st_t = sm.sort_values("approved_amount", ascending=False).copy()
        for col, pct_col in (("small_business_amount", "Small business %"), ("woman_owned_amount", "Woman-owned %"), ("minority_owned_amount", "Minority-owned %")):
            st_t[pct_col] = (st_t[col] / st_t["approved_amount"].where(st_t["approved_amount"] > 0) * 100).round(1)
        st_t["Share"] = st_t["approved_amount"] / total * 100
        st_t["approved_amount"] = (st_t["approved_amount"] / 1e6).round(1)
        st_t = st_t.rename(columns={
            "state_name": "Location", "deals_approved": "Approved deals", "approved_amount": "Approved amount ($M)",
        })
        selectable_table(
            st_t, ["Location", "Approved deals", "Approved amount ($M)", "Share", "Small business %", "Woman-owned %", "Minority-owned %"],
            "ex_loc_table", "location", {"state_name": "Location"}, share_cfg,
        )