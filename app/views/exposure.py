from datetime import date

import streamlit as st
import math

from queries import entity_detail, exposure_detail, top_exposures
from ui import charts
from ui.components import delta_pct, delta_pts, kpi, money, period_filters
from ui.sectors import sector_of

st.title("Exposure")
subtitle = st.empty()

df = exposure_detail()
years = sorted(df["fiscal_year"].unique().tolist())
programs = sorted(df["program"].unique().tolist())

y_min, y_max, selected = period_filters("xp", years, programs)
scope = "All programs" if len(selected) == len(programs) else ", ".join(selected)
subtitle.caption(f"{scope} · deals approved in FY{y_min}–FY{y_max} · figures as of the date EXIM generated the dataset")

d = df[df["fiscal_year"].between(y_min, y_max) & df["program"].isin(selected)]
if d.empty:
    st.info("No approved deals match the selected filters.")
    st.stop()

this_year = date.today().year
cols = ["deals_approved", "approved_amount", "disbursed_amount", "undisbursed_amount", "outstanding_amount"]
year_list = sorted(d["fiscal_year"].unique())
yr = d.groupby("fiscal_year")[cols].sum().reindex(year_list, fill_value=0)

tot_out = d["outstanding_amount"].sum()
tot_dis = d["disbursed_amount"].sum()
out_pct_s = (yr["outstanding_amount"] / yr["disbursed_amount"].where(yr["disbursed_amount"] > 0) * 100).fillna(0)
by_country = d.groupby("country_name")["outstanding_amount"].sum().sort_values(ascending=False)
c_year = d.groupby(["fiscal_year", "country_name"])["outstanding_amount"].sum()
top5_s = c_year.groupby(level=0).apply(lambda s: s.nlargest(5).sum() / s.sum() * 100 if s.sum() else 0).reindex(year_list, fill_value=0)
top5_share = by_country.head(5).sum() / tot_out * 100 if tot_out else 0
soon = d[d["expiry_year"].between(this_year, this_year + 1)]["outstanding_amount"].sum()
past = d[d["expiry_year"] < this_year]["outstanding_amount"].sum()

detailed = st.session_state.get("detailed", False)

k = st.columns(6)
kpi(k[0], "Outstanding exposure", money(tot_out), yr["outstanding_amount"], delta_pct(yr["outstanding_amount"]),
    "Disbursed money that has not been repaid yet. The badge compares the latest approval year with the one before it.",
    chart=None, delta_color="inverse")
kpi(k[1], "Outstanding of disbursed", f"{tot_out / tot_dis * 100 if tot_dis else 0:.1f}%", out_pct_s, delta_pts(out_pct_s),
    "Share of everything disbursed that is still unpaid. Recent approval years naturally have more left to repay.",
    chart=None, delta_color="inverse")
kpi(k[2], "Undisbursed", money(d["undisbursed_amount"].sum()), yr["undisbursed_amount"], delta_pct(yr["undisbursed_amount"]),
    "Approved money not yet paid out. It is a commitment that could still become exposure.",
    chart=None, delta_color="off")
kpi(k[3], f"Expiring by {this_year + 1}", money(soon), [], None,
    f"Outstanding exposure on deals whose expiration year is {this_year} or {this_year + 1}.",
    chart=None)
kpi(k[4], "Past expiry", money(past), [], f"{past / tot_out * 100 if tot_out else 0:.1f}% of outstanding",
    f"Outstanding exposure on deals whose expiration year is before {this_year}. Often a sign of late repayments or records that were not updated.",
    chart=None)
kpi(k[5], "Top-5 countries", f"{top5_share:.1f}%", top5_s, delta_pts(top5_s),
    "Share of outstanding exposure sitting in the five countries with the most exposure.",
    chart=None, delta_color="inverse")

a1, a2 = st.columns(2)
with a1:
    bp = d.groupby("program")[cols].sum().sort_values("approved_amount", ascending=False)
    repaid = (bp["disbursed_amount"] - bp["outstanding_amount"]).clip(lower=0)
    charts.bar(
        bp.index,
        {
            "Repaid": (repaid / 1e6).round(1),
            "Outstanding": (bp["outstanding_amount"] / 1e6).round(1),
            "Undisbursed": (bp["undisbursed_amount"] / 1e6).round(1),
        },
        title="Where each program's money stands ($M)",
        x_label="Program",
        stacked=True,
        horizontal=True,
        height=420,
        key="xp_program_money",
    )
with a2:
    mw = d.dropna(subset=["expiry_year"]).pivot_table(
        index="expiry_year", columns="program", values="outstanding_amount", aggfunc="sum", fill_value=0
    ).sort_index()
    charts.bar(
        mw.index.astype(int),
        {p: (mw[p] / 1e6).round(1) for p in mw.columns},
        title="Maturity wall: outstanding exposure by expiry year ($M)",
        x_label="Expiry year",
        stacked=True,
        height=420,
        key="xp_maturity",
    )

b1, b2 = st.columns(2)
with b1:
    top_c = by_country[by_country > 0].head(15)
    charts.bar(
        top_c.index,
        {"Outstanding ($M)": (top_c / 1e6).round(1)},
        title="Top 15 countries by outstanding exposure ($M)",
        x_label="Country",
        horizontal=True,
        height=460,
        key="xp_countries",
    )
with b2:
    charts.line(
        year_list,
        {"Outstanding as % of disbursed": out_pct_s.round(1)},
        title="Repayment progress by approval year: share still outstanding (%)",
        height=460,
        key="xp_vintage",
    )

ent = entity_detail()
ent = ent[ent["fiscal_year"].between(y_min, y_max) & ent["program"].isin(selected)]
c1, c2 = st.columns(2)
with c1:
    who = st.segmented_control("Rank by", ["Lenders", "Borrowers", "Exporters"], default="Lenders", key="xp_who", label_visibility="collapsed") or "Lenders"
    wc = {"Lenders": "lender", "Borrowers": "borrower", "Exporters": "exporter"}[who]
    rank = ent[ent[wc] != "Unknown"].groupby(wc)["outstanding_amount"].sum().sort_values(ascending=False)
    rank = rank.drop(["Multiple - Exporters"], errors="ignore").head(10)
    rank = rank[rank > 0]
    if rank.empty:
        st.info("No outstanding exposure for named parties in this selection.")
    else:
        charts.bar(
            rank.index,
            {"Outstanding ($M)": (rank / 1e6).round(1)},
            title=f"Who carries the exposure: top 10 {who.lower()} ($M)",
            x_label=who[:-1],
            horizontal=True,
            height=380,
            key="xp_who_chart",
        )
with c2:
    hm = d.groupby(["program", "term"], as_index=False)["outstanding_amount"].sum()
    hm["outstanding_amount"] = (hm["outstanding_amount"] / 1e6).round(1)
    charts.heatmap(
        hm.rename(columns={"program": "Program", "term": "Term", "outstanding_amount": "Outstanding ($M)"}),
        "Term", "Program", "Outstanding ($M)",
        title="Outstanding exposure by program and term ($M)",
        height=420,
        key="xp_heatmap",
    )
    
if detailed:    
    # Concentration of exposure
    st.markdown("**Concentration of exposure**")
    cc, _ = st.columns(2)
    dim_label = cc.segmented_control(
        "Concentration by", ["Lenders", "Borrowers", "Exporters", "Countries"], default="Lenders", key="xp_conc_dim", label_visibility="collapsed"
    ) or "Lenders"
    dcol = {"Lenders": "lender", "Borrowers": "borrower", "Exporters": "exporter", "Countries": "country_name"}[dim_label]
    ce = ent[(ent["outstanding_amount"] > 0) & ~ent[dcol].isin(["Unknown", "Multiple - Exporters"])]

    if ce.empty:
        st.info("No outstanding exposure for named parties in this selection.")
    else:
        tot_by = ce.groupby(dcol)["outstanding_amount"].sum().sort_values(ascending=False)
        n_names = len(tot_by)
        cum = tot_by.cumsum() / tot_by.sum() * 100
        pts = list(range(1, 101))
        curve = [float(cum.iloc[max(1, math.ceil(n_names * p / 100)) - 1]) for p in pts]
        n80 = int((cum < 80).sum()) + 1

        by_y = ce.groupby(["fiscal_year", dcol])["outstanding_amount"].sum()
        g = by_y.groupby(level=0)
        yrs = sorted(by_y.index.get_level_values(0).unique())
        top10_y = g.apply(lambda s: s.nlargest(10).sum() / s.sum() * 100 if s.sum() else 0).reindex(yrs)
        top1_y = g.apply(lambda s: s.max() / s.sum() * 100 if s.sum() else 0).reindex(yrs)
        hhi_all = ((tot_by / tot_by.sum() * 100) ** 2).sum()

        h1, h2 = st.columns(2)
        with h1:
            charts.line(
                pts,
                {"Share of exposure (%)": [round(v, 1) for v in curve], "If spread evenly (%)": pts},
                title=f"Concentration curve: share of exposure held by the largest {dim_label.lower()} (%)",
                x_label="Share of names, largest first (%)",
                height=400,
                key="xp_pareto",
            )
        with h2:
            charts.line(
                yrs,
                {"Top 10 share (%)": top10_y.round(1), "Largest name (%)": top1_y.round(1)},
                title=f"Concentration by approval year, {dim_label.lower()} (%)",
                height=400,
                key="xp_conc_trend",
            )
        st.caption(
            f"{n80:,} of {n_names:,} {dim_label.lower()} ({n80 / n_names * 100:.1f}%) hold 80% of the outstanding exposure. "
            f"The HHI is {hhi_all:,.0f}: it adds up each name's squared share, so higher means fewer names carry the risk, and above roughly 1,800 counts as highly concentrated. "
            "On the left, the further the curve bends above the dotted even-spread line, the more concentrated the exposure is. "
            "On the right, years are the approval year of the deals. Names recorded as Unknown or Multiple - Exporters are left out. "
            "It follows the period bar and the Programs filter."
        )
        
    # Repayment by cohort
    st.markdown("**Repayment by approval year**")
    rp = d.groupby(["fiscal_year", "program"], as_index=False)[["disbursed_amount", "outstanding_amount"]].sum()
    rp = rp[rp["disbursed_amount"] > 0].copy()
    if rp.empty:
        st.info("No disbursed money in this selection.")
    else:
        rp["left_pct"] = (rp["outstanding_amount"] / rp["disbursed_amount"] * 100).clip(0, 100).round(1)
        rp["repaid_pct"] = (100 - rp["left_pct"]).round(1)
        rp["age"] = this_year - rp["fiscal_year"]

        r1, r2 = st.columns(2)
        with r1:
            charts.heatmap(
                rp.rename(columns={"fiscal_year": "Approval year", "program": "Program", "left_pct": "Still outstanding (%)"}),
                "Approval year", "Program", "Still outstanding (%)",
                title="Share of disbursed money still outstanding (%)",
                height=420,
                key="xp_repay_heatmap",
            )
        with r2:
            age_w = rp.pivot_table(index="age", columns="program", values="repaid_pct", aggfunc="mean").sort_index()
            charts.line(
                age_w.index,
                {p: age_w[p].round(1) for p in age_w.columns},
                title="Seasoning curve: share repaid by age of the deals (%)",
                x_label="Years since approval",
                height=420,
                key="xp_seasoning",
            )
        st.caption(
            "Left: each cell is one approval year and program. A darker cell means more of the disbursed money is still unpaid, and a blank cell means nothing was disbursed. "
            "Recent years are naturally darker, because their deals have had less time to repay, so compare programs within the same year. "
            "Right: the same data lined up by age, so a program whose line rises more slowly repays more slowly than the others at the same age. "
            "Money is counted for approved deals that were not cancelled. It follows the period bar and the Programs filter."
        )
        

    # Undrawn commitments
    st.markdown("**Undrawn commitments**")
    ut = d.groupby(["fiscal_year", "program"], as_index=False)[["approved_amount", "disbursed_amount", "undisbursed_amount"]].sum()
    ut = ut[ut["approved_amount"] > 0].copy()
    if ut.empty:
        st.info("No approved amount in this selection.")
    else:
        ut["util"] = (ut["disbursed_amount"] / ut["approved_amount"] * 100).clip(0, 100).round(1)
        uw = ut.pivot_table(index="fiscal_year", columns="program", values="util").sort_index()
        live = d[d["expiry_year"] >= this_year]
        live_total = live["undisbursed_amount"].sum()
        lapsed_total = d[d["expiry_year"] < this_year]["undisbursed_amount"].sum()
        live_w = live.pivot_table(index="expiry_year", columns="program", values="undisbursed_amount", aggfunc="sum", fill_value=0).sort_index()
        live_w = live_w[live_w.sum(axis=1) > 0]

        u1, u2 = st.columns(2)
        with u1:
            charts.line(
                uw.index,
                {p: uw[p].round(1) for p in uw.columns},
                title="How much of the approved amount has been drawn, by approval year (%)",
                height=400,
                key="xp_utilisation",
            )
        with u2:
            if live_w.empty:
                st.info("No undisbursed money on deals that are still open.")
            else:
                charts.bar(
                    live_w.index.astype(int),
                    {p: (live_w[p] / 1e6).round(1) for p in live_w.columns},
                    title="Undrawn money on open deals, by expiry year ($M)",
                    x_label="Expiry year",
                    stacked=True,
                    height=400,
                    key="xp_undrawn_expiry",
                )
        st.caption(
            f"{money(live_total)} of approved money has not been drawn on deals that are still open (expiry {this_year} or later), so it could still become exposure. "
            f"Another {money(lapsed_total)} sits on deals already past their expiry year, which is probably money that lapsed unused. "
            "Utilisation is disbursed (or, for insurance, shipped) as a share of approved, so a line near 100% means the approved money was used almost in full. "
            "Recent years are lower because their deals are still drawing. Only approved deals that were not cancelled are counted. "
            "It follows the period bar and the Programs filter."
        )
        
    # Remaining life of the exposure
    st.markdown("**Remaining life of the exposure**")
    LIFE = ["Already expired", "Expires this year", "Next year", "In 2 to 5 years", "In over 5 years", "No expiry date"]


    def life_band(y):
        if y is None or y != y:
            return "No expiry date"
        y = int(y)
        if y < this_year:
            return "Already expired"
        if y == this_year:
            return "Expires this year"
        if y == this_year + 1:
            return "Next year"
        if y <= this_year + 5:
            return "In 2 to 5 years"
        return "In over 5 years"


    rl = d.assign(band=d["expiry_year"].map(life_band))
    lw = rl.pivot_table(index="band", columns="program", values="outstanding_amount", aggfunc="sum", fill_value=0).reindex(LIFE, fill_value=0)
    lw = lw.loc[lw.sum(axis=1) > 0]
    pick, _ = st.columns([1, 2])
    past_by = pick.segmented_control("Past-expiry chart shows", ["Lenders", "Borrowers"], default="Lenders", key="xp_past_by") or "Lenders"
    who_col = "lender" if past_by == "Lenders" else "borrower"
    past_p = d[(d["expiry_year"] < this_year) & (d[who_col] != "Unknown")].groupby(who_col)["outstanding_amount"].sum().nlargest(10)
    past_p = past_p[past_p > 0]
    open_p = d[d["expiry_year"] >= this_year].groupby(who_col)["outstanding_amount"].sum().reindex(past_p.index, fill_value=0)

    v1, v2 = st.columns(2)
    with v1:
        charts.bar(
            lw.index,
            {p: (lw[p] / 1e6).round(1) for p in lw.columns},
            title="Outstanding exposure by time left before expiry ($M)",
            x_label="Time left",
            stacked=True,
            height=420,
            key="xp_life",
        )
    with v2:
        if past_p.empty:
            st.info("No outstanding exposure on expired deals for named parties.")
        else:
            charts.bar(
                [n if len(n) <= 34 else n[:33] + "…" for n in past_p.index],
                {"Past expiry": (past_p / 1e6).round(1), "Still on open deals": (open_p / 1e6).round(1)},
                title=f"Who holds exposure past expiry: top 10 {past_by.lower()} ($M)",
                x_label=past_by[:-1],
                stacked=True,
                horizontal=True,
                height=420,
                key="xp_past_expiry",
            )
    st.caption(
        "Left: only the expiry year is known, not the exact day, so 'Expires this year' includes deals that may have expired earlier in the year. "
        "A bar of 'Already expired' exposure is money still unpaid after the deal's end date, which usually means late repayment, workouts or records that were not updated. "
        "Right: the ten names with the most exposure past expiry, with what they hold on open deals shown alongside, so you can see whether the past-expiry part is the bulk or a sliver. "
        "Only approved deals that were not cancelled are counted. It follows the period bar and the Programs filter."
    )

    # Sectors and largest single exposures
    st.markdown("**Sectors and largest single exposures**")
    cut = lambda s, n=40: s if len(s) <= n else s[: n - 1] + "…"
    sx = ent[ent["outstanding_amount"] > 0].assign(sector=lambda x: x["naics_sic_code"].map(sector_of))
    sec_w = sx.pivot_table(index="sector", columns="program", values="outstanding_amount", aggfunc="sum", fill_value=0)
    sec_w = sec_w.loc[sec_w.sum(axis=1).sort_values(ascending=False).index]
    ind_o = sx[sx["product_description"].fillna("Unknown") != "Unknown"].groupby("product_description")["outstanding_amount"].sum().nlargest(12)

    e1, e2 = st.columns(2)
    with e1:
        charts.bar(
            sec_w.index,
            {p: (sec_w[p] / 1e6).round(1) for p in sec_w.columns},
            title="Outstanding exposure by sector ($M)",
            x_label="Sector",
            stacked=True,
            horizontal=True,
            height=460,
            key="xp_sector",
        )
    with e2:
        charts.bar(
            [cut(i) for i in ind_o.index],
            {"Outstanding ($M)": (ind_o / 1e6).round(1)},
            title="12 industries with the most outstanding exposure ($M)",
            x_label="Industry",
            horizontal=True,
            height=460,
            key="xp_industries",
        )

    te = top_exposures()
    te = te[te["fiscal_year"].between(y_min, y_max) & te["program"].isin(selected)].head(15)
    if te.empty:
        st.info("No single deals with outstanding exposure in this selection.")
    else:
        who = te["borrower"].where(te["borrower"] != "Unknown", te["exporter"])
        labels = [f"{i + 1}. {cut(w, 30)} · {p} · FY{y}" for i, (w, p, y) in enumerate(zip(who, te["program"], te["fiscal_year"]))]
        charts.bar(
            labels,
            {"Approved ($M)": (te["approved_amount"] / 1e6).round(1), "Outstanding ($M)": (te["outstanding_amount"] / 1e6).round(1)},
            title="15 largest single exposures ($M)",
            x_label="Deal",
            horizontal=True,
            height=560,
            key="xp_top_deals",
        )
        top_share = te["outstanding_amount"].sum() / tot_out * 100 if tot_out else 0
        st.caption(
            f"The 15 largest deals hold {top_share:.1f}% of all outstanding exposure in this selection. "
            "Each is named by its borrower (or its exporter when no borrower is recorded), the program and the approval year. "
            "A deal with outstanding well below approved has already been repaid in part. "
            "Sectors come from the first digits of the industry code, so older 4-digit SIC codes are approximate. "
            "Only approved deals that were not cancelled are counted. It follows the period bar and the Programs filter."
        )
else:
    st.caption("Switch on 'Detailed analysis' at the top of the page for more charts.")

ct = d.groupby("country_name", as_index=False)[["approved_amount", "disbursed_amount", "undisbursed_amount", "outstanding_amount"]].sum()
ct["Outstanding of disbursed"] = ct["outstanding_amount"] / ct["disbursed_amount"].where(ct["disbursed_amount"] > 0) * 100
ct["Share of outstanding"] = ct["outstanding_amount"] / tot_out * 100 if tot_out else 0
ct = ct.sort_values("outstanding_amount", ascending=False)
for c in ("approved_amount", "disbursed_amount", "undisbursed_amount", "outstanding_amount"):
    ct[c] = (ct[c] / 1e6).round(1)
ct = ct.rename(columns={
    "country_name": "Country", "approved_amount": "Approved ($M)", "disbursed_amount": "Disbursed ($M)",
    "undisbursed_amount": "Undisbursed ($M)", "outstanding_amount": "Outstanding ($M)",
})
with st.container(border=True):
    st.markdown(f"**Exposure by country** ({len(ct)})")
    st.dataframe(
        ct[["Country", "Approved ($M)", "Disbursed ($M)", "Undisbursed ($M)", "Outstanding ($M)", "Outstanding of disbursed", "Share of outstanding"]],
        hide_index=True,
        height=340,
        width="stretch",
        column_config={
            "Outstanding of disbursed": st.column_config.NumberColumn(format="%.1f%%"),
            "Share of outstanding": st.column_config.ProgressColumn("Share of outstanding", format="%.1f%%", min_value=0, max_value=100),
        },
    )