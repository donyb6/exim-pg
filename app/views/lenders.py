from functools import partial

import pandas as pd
import streamlit as st

from queries import entity_detail
from ui import charts
from ui.components import delta_pct, delta_pts, kpi, money, name_caveat, period_filters
from ui.profile import selectable_table as _selectable_table
from ui.groups import apply_groups, is_grouped

st.title("Lenders & Borrowers")
subtitle = st.empty()

df = entity_detail()
years = sorted(df["fiscal_year"].unique().tolist())
programs = sorted(df["program"].unique().tolist())

y_min, y_max, selected = period_filters("lb", years, programs)

role = st.segmented_control("Show", ["Lenders", "Borrowers"], default="Lenders", key="lb_role", label_visibility="collapsed") or "Lenders"
col = "lender" if role == "Lenders" else "borrower"
single = role[:-1]

group_on = False
if role == "Lenders":
    group_on = st.toggle(
        "Group subsidiaries under their parent bank",
        key="lb_group",
        help="Merges names such as the different Wells Fargo or JPMorgan entities into one lender.",
    )
if group_on:
    df = apply_groups(df, "lender")


def loader():
    x = entity_detail()
    return apply_groups(x, "lender") if group_on else x


selectable_table = partial(_selectable_table, loader=loader, y_min=y_min, y_max=y_max, selected=selected)

scope = "All programs" if len(selected) == len(programs) else ", ".join(selected)
subtitle.caption(f"{role} · {scope} · FY{y_min}–FY{y_max}")

d = df[df["fiscal_year"].between(y_min, y_max) & df["program"].isin(selected)]
a = d[d["approved_amount"] > 0]
if a.empty:
    st.info("No approved deals match the selected filters.")
    st.stop()

total = a["approved_amount"].sum()
year_list = sorted(a["fiscal_year"].unique())
ranked = a[a[col] != "Unknown"]
if ranked.empty:
    st.info(f"No named {single.lower()} for the selected filters.")
    st.stop()
r_total = ranked["approved_amount"].sum()
unknown_share = (total - r_total) / total * 100

by_party = ranked.groupby(col)["approved_amount"].sum().sort_values(ascending=False)
if group_on:
    with st.expander("Largest lender names not in any group yet"):
        ungrouped = by_party[[not is_grouped(n) for n in by_party.index]].head(25)
        st.dataframe(
            ungrouped.rename("Approved amount ($M)").div(1e6).round(1).reset_index().rename(columns={col: "Lender"}),
            hide_index=True,
            width="stretch",
        ) # To merge any of these into a parent, add a line to GROUPS in ui/groups.py

top_name = by_party.index[0]
top_share = by_party.iloc[0] / r_total * 100

detailed = st.session_state.get("detailed", False)

# Yearly series, used only for the change badges
active_s = ranked.groupby("fiscal_year")[col].nunique().reindex(year_list, fill_value=0)
top_s = ranked[ranked[col] == top_name].groupby("fiscal_year")["approved_amount"].sum().reindex(year_list, fill_value=0)
yearly_party = ranked.groupby(["fiscal_year", col])["approved_amount"].sum()
conc_s = yearly_party.groupby(level=0).apply(lambda s: s.nlargest(10).sum() / s.sum() * 100 if s.sum() else 0).reindex(year_list, fill_value=0)
out_s = ranked.groupby("fiscal_year")["outstanding_amount"].sum().reindex(year_list, fill_value=0)
dec = d[d[col] != "Unknown"].groupby("fiscal_year")[["deals_approved", "deals_declined"]].sum().reindex(year_list, fill_value=0)
decided = dec["deals_approved"] + dec["deals_declined"]
rate_s = (dec["deals_declined"] / decided.where(decided > 0) * 100).fillna(0)
rate_all = dec["deals_declined"].sum() / decided.sum() * 100 if decided.sum() else 0

first_year = df[(df["approved_amount"] > 0) & (df[col] != "Unknown")].groupby(col)["fiscal_year"].min()
new_parties = first_year[first_year > years[0]]
new_s = new_parties.value_counts().reindex(year_list, fill_value=0)
new_count = int(new_parties.between(y_min, y_max).sum())

conc_all = by_party.head(10).sum() / r_total * 100

cols = st.columns(6)
kpi(cols[0], f"Active {role.lower()}", f"{ranked[col].nunique():,}", active_s,
    delta_pct(active_s),
    f"Number of different {role.lower()} with at least one approved deal in the selected years and programs.",
    chart=None)
kpi(cols[1], f"Top {single.lower()} :gray[{top_share:.1f}% of total]", top_name, top_s,
    delta_pct(top_s),
    f"The {single.lower()} with the highest approved amount. The badge shows how that {single.lower()}'s approved amount changed against the year before.",
    chart=None)
kpi(cols[2], "Top-10 concentration", f"{conc_all:.1f}%", conc_s,
    delta_pts(conc_s),
    f"Share of the approved amount held by the ten largest {role.lower()}. A rise means fewer names dominate.",
    chart=None, delta_color="inverse")
kpi(cols[3], "Outstanding", money(ranked["outstanding_amount"].sum()), out_s,
    delta_pct(out_s),
    f"Disbursed money not yet repaid on deals with a named {single.lower()}.",
    chart=None, delta_color="inverse")
kpi(cols[4], "Decline rate", f"{rate_all:.2f}%", rate_s,
    delta_pts(rate_s),
    f"Declined deals as a share of all decided deals (approved plus declined) for named {role.lower()}.",
    chart=None, delta_color="inverse")
kpi(cols[5], f"New {role.lower()}", f"{new_count:,}", new_s,
    delta_pct(new_s),
    f"{role} whose first approved deal in the dataset falls inside the selected years. The dataset's first year is excluded, because everyone would count as new there.",
    chart=None)

left, right = st.columns(2)
with left:
    top15 = by_party.head(15)
    charts.bar(
        top15.index,
        {"Approved amount ($M)": (top15 / 1e6).round(1)},
        title=f"Top 15 {role.lower()} by approved amount ($M)",
        x_label=single,
        horizontal=True,
        height=460,
        key="lb_top15",
    )
with right:
    top5 = by_party.head(5).index.tolist()
    wide = yearly_party.unstack(fill_value=0)[top5].reindex(year_list, fill_value=0)
    charts.area(
        year_list,
        {n: (wide[n] / 1e6).round(1) for n in top5},
        title=f"Top 5 {role.lower()} over time ($M)",
        height=460,
        key="lb_top5_time",
    )

c1, c2 = st.columns(2)
with c1:
    top10 = ranked.groupby(col)[["disbursed_amount", "outstanding_amount"]].sum().loc[by_party.head(10).index]
    charts.bar(
        top10.index,
        {"Disbursed": (top10["disbursed_amount"] / 1e6).round(1), "Outstanding": (top10["outstanding_amount"] / 1e6).round(1)},
        title=f"Disbursed vs outstanding, top 10 {role.lower()} ($M)",
        x_label=single,
        horizontal=True,
        height=420,
        key="lb_exposure",
    )
with c2:
    min_deals = st.number_input("Minimum decided deals (approved + declined)", min_value=1, value=1, step=5, key="lb_min_deals")
    dr = d[d[col] != "Unknown"].groupby(col, as_index=False)[["deals_approved", "deals_declined"]].sum()
    dr["decided"] = dr["deals_approved"] + dr["deals_declined"]
    dr = dr[(dr["decided"] >= min_deals) & (dr["deals_declined"] > 0)]
    dr["rate"] = dr["deals_declined"] / dr["decided"] * 100
    dr = dr.nlargest(15, "rate")
    if dr.empty:
        st.info(f"No {single.lower()} has that many decided deals with a decline.")
    else:
        charts.bar(
            dr[col],
            {"Decline rate (%)": dr["rate"].round(2)},
            title="Highest decline rates (%)",
            x_label=single,
            horizontal=True,
            height=340,
            key="lb_decline",
        )

if detailed:
    # lender to borrower flow
    flow = a[a["lender"] != "Unknown"]
    sl, _ = st.columns([1, 3])
    n_lenders = sl.slider("Lenders shown in the flow", 3, 15, 8, key="lb_flow_n")
    lender_rank = flow.groupby("lender")["approved_amount"].sum().sort_values(ascending=False)
    sub = flow[flow["lender"].isin(lender_rank.head(n_lenders).index)]
    top_b = (
        sub[sub["borrower"] != "Unknown"]
        .groupby("borrower")["approved_amount"].sum()
        .sort_values(ascending=False)
        .head(12)
        .index
    )
    sub = sub.assign(target=sub["borrower"].where(sub["borrower"].isin(top_b), "Other borrowers"))
    links = sub.groupby(["lender", "target"], as_index=False)["approved_amount"].sum()
    links = links.rename(columns={"lender": "source", "approved_amount": "value"})
    links["value"] = (links["value"] / 1e6).round(1)
    links = links[links["value"] > 0]
    charts.sankey(links, title="Who finances whom: lenders to borrowers ($M approved)", height=520, key="lb_sankey")
    covered = sub["approved_amount"].sum() / flow["approved_amount"].sum() * 100
    st.caption(
        f"The top {n_lenders} lenders account for {covered:.1f}% of the approved amount with a named lender. "
        "Borrowers outside the 12 largest are grouped as 'Other borrowers'."
    )

    # market share over time and concentration
    share = yearly_party / yearly_party.groupby(level=0).transform("sum") * 100
    top_n = by_party.head(5).index.tolist()
    share_w = share.unstack(fill_value=0)[top_n].reindex(year_list, fill_value=0)
    hhi = (share ** 2).groupby(level=0).sum().reindex(year_list, fill_value=0)

    m1, m2 = st.columns([3, 2])
    with m1:
        charts.share_over_time(
            year_list,
            {n: share_w[n].round(1) for n in top_n},
            title=f"Share of approved amount, top {len(top_n)} {role.lower()} (%)",
            height=400,
            key="lb_share",
        )
    with m2:
        charts.line(
            year_list,
            {"HHI": hhi.round(0)},
            title=f"Concentration index (HHI), {role.lower()}",
            height=400,
            key="lb_hhi",
        )
    st.caption(
        f"HHI moved from {hhi.iloc[0]:,.0f} in FY{year_list[0]} to {hhi.iloc[-1]:,.0f} in FY{year_list[-1]}. "
        "It adds up each name's squared share: higher means fewer names dominate, and above roughly 1,800 is usually treated as highly concentrated. "
        f"The space above the shaded areas is everyone outside the top {len(top_n)}."
    )

    # specialisation and reach
    top10_names = by_party.head(10).index.tolist()
    sub10 = ranked[ranked[col].isin(top10_names)]
    mix = sub10.pivot_table(index=col, columns="program", values="approved_amount", aggfunc="sum", fill_value=0).reindex(top10_names)
    row_total = mix.sum(axis=1)
    mix_pct = mix.div(row_total.where(row_total > 0), axis=0).fillna(0) * 100
    named = lambda s: s[s != "Unknown"].nunique()
    if role == "Lenders":
        reach = sub10.groupby(col).agg(**{
            "Countries financed": ("country_name", named),
            "Industries financed": ("naics_sic_code", named),
            "Borrowers served": ("borrower", named),
        }).reindex(top10_names)
        reach_title = "Reach, top 10 lenders: countries, industries and borrowers financed"
        reach_note = "how widely each lender has financed, counted over approved deals in the selected period."
    else:
        reach = sub10.groupby(col).agg(**{
            "Lenders used": ("lender", named),
            "Exporters involved": ("exporter", named),
            "Countries": ("country_name", named),
        }).reindex(top10_names)
        reach_title = "Footprint, top 10 borrowers: lenders used, exporters involved and countries"
        reach_note = "how many lenders have financed each borrower, how many exporters its deals involve, and in how many countries."
        
    s1, s2 = st.columns(2)
    with s1:
        charts.bar(
            mix_pct.index,
            {p: mix_pct[p].round(1) for p in mix_pct.columns},
            title=f"Program mix, top 10 {role.lower()} (% of their approved amount)",
            x_label=single,
            stacked=True,
            horizontal=True,
            height=420,
            key="lb_mix",
        )
    with s2:
        charts.bar(
            reach.index,
            {c: reach[c] for c in reach.columns},
            title=reach_title,
            x_label=single,
            horizontal=True,
            height=420,
            key="lb_reach",
        )
    st.caption(
        "Left: a bar of one colour is a specialist in a single program, and a bar split across colours is a generalist. "
        f"Right: {reach_note}"
    )


    # compare mode
    def party_stats(p):
        nm = lambda s: s[s != "Unknown"].nunique()
        r = ranked[ranked[col] == p]
        dd = d[d[col] == p]
        deals = int(r["deals_approved"].sum())
        decided_p = int(dd["deals_approved"].sum() + dd["deals_declined"].sum())
        amt, dis, out = r["approved_amount"].sum(), r["disbursed_amount"].sum(), r["outstanding_amount"].sum()
        return {
            "amt": amt,
            "deals": deals,
            "avg": amt / deals if deals else 0,
            "dis": dis,
            "out": out,
            "out_pct": out / dis * 100 if dis else 0,
            "decline": dd["deals_declined"].sum() / decided_p * 100 if decided_p else 0,
            "countries": nm(r["country_name"]),
            "industries": r["naics_sic_code"].nunique(),
            "borrowers": nm(r["borrower"]),
            "lenders": nm(r["lender"]),
            "exporters": nm(r["exporter"]),
            "programs": r["program"].nunique(),
            "active_years": r["fiscal_year"].nunique(),
            "years": f"FY{int(r['fiscal_year'].min())}–FY{int(r['fiscal_year'].max())}",
        }

    with st.container(border=True):
        st.markdown(f"**Compare {role.lower()}**")
        picks = st.multiselect(
            f"Pick two or three {role.lower()} to compare",
            by_party.index.tolist(),
            default=by_party.head(3).index.tolist(),
            max_selections=3,
            key=f"lb_compare_{col}",
        )
        if len(picks) < 2:
            st.info(f"Pick at least two {role.lower()}.")
        else:
            stats = {p: party_stats(p) for p in picks}
            rows = [
                ("Approved amount", lambda s: money(s["amt"])),
                ("Approved deals", lambda s: f"{s['deals']:,}"),
                ("Average deal size", lambda s: money(s["avg"])),
                ("Disbursed", lambda s: money(s["dis"])),
                ("Outstanding", lambda s: money(s["out"])),
                ("Outstanding as % of disbursed", lambda s: f"{s['out_pct']:.1f}%"),
                ("Decline rate", lambda s: f"{s['decline']:.2f}%"),
            ]
            if role == "Lenders":
                rows += [
                    ("Borrowers served", lambda s: f"{s['borrowers']:,}"),
                    ("Countries financed", lambda s: f"{s['countries']:,}"),
                    ("Industries financed", lambda s: f"{s['industries']:,}"),
                    ("Programs used", lambda s: f"{s['programs']:,}"),
                ]
            else:
                rows += [
                    ("Lenders used", lambda s: f"{s['lenders']:,}"),
                    ("Exporters involved", lambda s: f"{s['exporters']:,}"),
                    ("Countries", lambda s: f"{s['countries']:,}"),
                    ("Industries", lambda s: f"{s['industries']:,}"),
                ]
            rows.append(("Active years", lambda s: s["years"]))
            table = pd.DataFrame(
                {p: [f(s) for _, f in rows] for p, s in stats.items()},
                index=[name for name, _ in rows],
            )
            st.dataframe(table, width="stretch")

    t1, t2 = st.columns(2)
    if len(picks) >= 2:
        with t1:
            charts.line(
                year_list,
                {p: (yearly_party.xs(p, level=col).reindex(year_list, fill_value=0) / 1e6).round(1) for p in picks},
                title="Approved amount by fiscal year ($M)",
                height=380,
                key="lb_compare_trend",
            )
        with t2:
            if role == "Lenders":
                axes = [
                    ("Approved ($M)", lambda s: s["amt"] / 1e6),
                    ("Approved deals", lambda s: s["deals"]),
                    ("Avg deal ($M)", lambda s: s["avg"] / 1e6),
                    ("Borrowers served", lambda s: s["borrowers"]),
                    ("Countries", lambda s: s["countries"]),
                    ("Industries", lambda s: s["industries"]),
                    ("Programs used", lambda s: s["programs"]),
                ]
                radar_title = "Lender profile: scale and breadth (each axis scaled to the largest selected)"
            else:
                axes = [
                    ("Approved ($M)", lambda s: s["amt"] / 1e6),
                    ("Approved deals", lambda s: s["deals"]),
                    ("Outstanding ($M)", lambda s: s["out"] / 1e6),
                    ("Lenders used", lambda s: s["lenders"]),
                    ("Exporters involved", lambda s: s["exporters"]),
                    ("Countries", lambda s: s["countries"]),
                    ("Years active", lambda s: s["active_years"]),
                ]
                radar_title = "Borrower profile: size and relationships (each axis scaled to the largest selected)"
            values = {p: [round(f(s), 1) for _, f in axes] for p, s in stats.items()}
            indicators = [(name, max(1.0, max(values[p][i] for p in picks) * 1.15)) for i, (name, _) in enumerate(axes)]
            charts.radar(indicators, values, title=radar_title, height=380, key="lb_compare_radar")
            
    # Pipeline quality and loan rates
    named = d[d[col] != "Unknown"]
    py = named.groupby("fiscal_year")[["deals_approved", "deals_declined", "deals_cancelled"]].sum().reindex(year_list, fill_value=0)
    py_all = py["deals_approved"] + py["deals_cancelled"]
    py_rec = py_all + py["deals_declined"]
    cancel_y = (py["deals_cancelled"] / py_all.where(py_all > 0) * 100).fillna(0)
    decline_y = (py["deals_declined"] / py_rec.where(py_rec > 0) * 100).fillna(0)

    q1, q2 = st.columns(2)
    with q1:
        charts.line(
            year_list,
            {"Cancelled (% of approved)": cancel_y.round(1), "Declined (% of decided)": decline_y.round(2)},
            title=f"Pipeline friction by fiscal year, all named {role.lower()} (%)",
            height=420,
            key="lb_pipeline_year",
        )
    with q2:
        rated = named[named["rated_deals"] > 0]
        if rated.empty:
            st.info("No loan interest rates recorded for this selection. Rates exist only for direct loans.")
        else:
            ry = rated.groupby("fiscal_year").agg(
                w=("rate_weighted_sum", "sum"),
                amt=("rated_amount", "sum"),
                lo=("min_rate", "min"),
                hi=("max_rate", "max"),
            ).reindex(year_list)
            avg_rate = ry["w"] / ry["amt"].where(ry["amt"] > 0)
            charts.line(
                year_list,
                {
                    "Average (weighted by loan size)": avg_rate.round(2),
                    "Lowest": ry["lo"].round(2),
                    "Highest": ry["hi"].round(2),
                },
                title=f"Loan interest rate by fiscal year, {role.lower()} with direct loans (%)",
                height=420,
                key="lb_rates",
            )
    st.caption(
        "Left: declined deals as a share of all decided deals, and cancelled deals as a share of everything approved. "
        "Right: rates exist only for direct loans, a small part of EXIM's business, so years without loans show a gap. "
        "The average is weighted by loan amount. Both charts follow the Lenders/Borrowers switch, the period bar and the Programs filter."
    )
else:
    st.caption("Switch on 'Detailed analysis' at the top of the page for more charts.")
        
pt = ranked.groupby(col, as_index=False)[["deals_approved", "approved_amount", "disbursed_amount", "outstanding_amount"]].sum()
pt = pt.sort_values("approved_amount", ascending=False)
pt["Share"] = pt["approved_amount"] / r_total * 100
for c in ("approved_amount", "disbursed_amount", "outstanding_amount"):
    pt[c] = (pt[c] / 1e6).round(1)
pt = pt.rename(columns={
    col: single, "deals_approved": "Approved deals", "approved_amount": "Approved amount ($M)",
    "disbursed_amount": "Disbursed ($M)", "outstanding_amount": "Outstanding ($M)",
})
with st.container(border=True):
    name_caveat()
    if unknown_share > 0:
        st.caption(f"Deals with no {single.lower()} recorded ({unknown_share:.1f}% of approved amount) are left out of the rankings and the table.")
    selectable_table(
        pt,
        [single, "Approved deals", "Approved amount ($M)", "Share", "Disbursed ($M)", "Outstanding ($M)"],
        f"lb_{col}_table",
        col,
        {col: single},
        {"Share": st.column_config.ProgressColumn("Share of approved", format="%.1f%%", min_value=0, max_value=100)},
    )