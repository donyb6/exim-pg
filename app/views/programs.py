import streamlit as st
import pandas as pd

from queries import deal_size, entity_detail, features, policy_types, program_detail, tenor
from ui import charts
from ui.components import delta_pct, delta_pts, kpi, money, pct, period_filters, policy_explainer
from ui.profile import selectable_table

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

detailed = st.session_state.get("detailed", False)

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
kpi(kc[5], "Policy types in use", f"{int(pol['policy_type'].nunique())}", pol_series,
    delta_pct(pol_series),
    "Number of different insurance policy types with approved deals in the selected years.",
    "bar")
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

# deal size bands
if detailed:
    sz = deal_size()
    sz = sz[sz["fiscal_year"].between(y_min, y_max) & sz["program"].isin(selected)]
    if not sz.empty:
        st.markdown("**Deal size**")
        bands = sz[["band_order", "size_band"]].drop_duplicates().sort_values("band_order")["size_band"].tolist()

        def by_band(value):
            return (
                sz.pivot_table(index="size_band", columns="program", values=value, aggfunc="sum", fill_value=0)
                .reindex(bands, fill_value=0)
            )

        n_deals, amt = by_band("deals_approved"), by_band("approved_amount")
        z1, z2 = st.columns(2)
        with z1:
            charts.bar(
                bands,
                {p: n_deals[p] for p in n_deals.columns},
                title="Approved deals by size band",
                x_label="Deal size",
                stacked=True,
                height=400,
                key="pg_size_deals",
            )
        with z2:
            charts.bar(
                bands,
                {p: (amt[p] / 1e6).round(1) for p in amt.columns},
                title="Approved amount by size band ($M)",
                x_label="Deal size",
                stacked=True,
                height=400,
                key="pg_size_amount",
            )

        ab = (
            sz.pivot_table(index="decision_authority", columns="size_band", values="approved_amount", aggfunc="sum", fill_value=0)
            .reindex(columns=bands, fill_value=0)
        )
        ab_pct = ab.div(ab.sum(axis=1).where(ab.sum(axis=1) > 0), axis=0).fillna(0) * 100
        au = sz.groupby("decision_authority").agg(deals=("deals_approved", "sum"), amount=("approved_amount", "sum"), largest=("largest_deal", "max"))
        au["avg"] = au["amount"] / au["deals"]
        au["Share of deals"] = au["deals"] / au["deals"].sum() * 100
        au["Share of amount"] = au["amount"] / au["amount"].sum() * 100
        au = au.sort_values("amount", ascending=False)
        measures = {
            "Approved deals": au["deals"],
            "Approved amount ($M)": (au["amount"] / 1e6).round(1),
            "Average deal ($M)": (au["avg"] / 1e6).round(2),
            "Largest deal ($M)": (au["largest"] / 1e6).round(1),
            "Share of deals (%)": au["Share of deals"].round(2),
            "Share of amount (%)": au["Share of amount"].round(2),
        }
        prof = {a_: [float(m.loc[a_]) for m in measures.values()] for a_ in au.index}

        y1, y2 = st.columns(2)
        with y1:
            charts.bar(
                ab_pct.index,
                {b: ab_pct[b].round(1) for b in ab_pct.columns},
                title="Who decides which deal sizes (% of each authority's approved amount)",
                x_label="Decision authority",
                stacked=True,
                horizontal=True,
                height=340,
                key="pg_size_authority",
            )
        with y2:
            charts.log_bar(
                list(measures),
                prof,
                title="Decision authority profile (log scale)",
                height=340,
                key="pg_size_profile",
            )
        st.caption(
            "Size is the approved amount of a single deal. The two top charts usually tell the story: most deals are small, "
            "but a few large ones carry most of the money. The bottom left chart shows whether each decision authority's money sits in small or large deals. "
            "The bottom right chart compares the authorities on six measures on a log scale: each step up the axis is ten times more, "
            "so small authorities stay visible. The measures use different units, so compare bars within one measure. "
            "Use the Show data button or hover for the exact numbers. It follows the period bar and the Programs filter."
        )

    # Decision flow
    if detailed:
        st.markdown("**Decision flow**")
        fl_ctrl, _ = st.columns(2)
        fl_mode = fl_ctrl.segmented_control(
            "Outcomes shown", ["All outcomes", "Declined and cancelled only"], default="All outcomes", key="pg_flow_mode", label_visibility="collapsed"
        ) or "All outcomes"
        outcome_names = {"deals_approved": "Approved", "deals_declined": "Declined", "deals_cancelled": "Cancelled"}
        outs = list(outcome_names) if fl_mode == "All outcomes" else ["deals_declined", "deals_cancelled"]
        fd = d.assign(authority=d["decision_authority"].fillna("Unknown"))
        grid = fd.groupby(["program", "authority"])[outs].sum()
        rows = []
        for (prog, auth), r in grid.iterrows():
            if r.sum() <= 0:
                continue
            rows.append((prog, auth + "\u200b", r.sum()))
            for o in outs:
                if r[o] > 0:
                    rows.append((auth + "\u200b", outcome_names[o] + "\u200b\u200b", r[o]))
        links = pd.DataFrame(rows, columns=["source", "target", "value"])
        if links.empty:
            st.info("No deals to show for this selection.")
        else:
            links = links.groupby(["source", "target"], as_index=False)["value"].sum()
            charts.sankey(links, title="Program, decision authority and outcome (number of deals)", chained=True, height=480, key="pg_flow")
            st.caption(
                "Left: programs. Middle: who decided. Right: the outcome. A band's width is the number of deals. "
                "Approved deals here are the ones that were approved and not cancelled afterwards. "
                "Switch to 'Declined and cancelled only' to see where the rare outcomes sit. It follows the period bar and the Programs filter."
            )
    else:
        st.caption("Switch on 'Detailed analysis' at the top of the page for more charts.")
        
    # Tenor and timing
    tn = tenor()
    tn = tn[tn["fiscal_year"].between(y_min, y_max) & tn["program"].isin(selected)]
    if not tn.empty:
        st.markdown("**Tenor and timing**")
        ty_years = sorted(tn["fiscal_year"].unique())
        g = tn.groupby(["fiscal_year", "program"], as_index=False)[["deals", "tenor_days_sum", "lag_deals", "lag_days_sum"]].sum()
        g["tenor_years"] = (g["tenor_days_sum"] / g["deals"] / 365).round(2)
        g["lag_days"] = (g["lag_days_sum"] / g["lag_deals"].where(g["lag_deals"] > 0)).round(0)
        tw = g.pivot_table(index="fiscal_year", columns="program", values="tenor_years").reindex(ty_years)
        lw = g.pivot_table(index="fiscal_year", columns="program", values="lag_days").reindex(ty_years).dropna(axis=1, how="all")
        bnd = tn[["band_order", "tenor_band"]].drop_duplicates().sort_values("band_order")["tenor_band"].tolist()
        bw = tn.pivot_table(index="tenor_band", columns="program", values="approved_amount", aggfunc="sum", fill_value=0).reindex(bnd, fill_value=0)
        tt = tn.groupby("term", as_index=False)[["deals", "tenor_days_sum"]].sum()
        tt["years"] = (tt["tenor_days_sum"] / tt["deals"] / 365).round(2)

        t1, t2 = st.columns(2)
        with t1:
            charts.line(
                ty_years,
                {p: tw[p] for p in tw.columns},
                title="Average window from effective to expiry date, by program (years)",
                height=380,
                key="pg_tenor_line",
            )
        with t2:
            charts.bar(
                bnd,
                {p: (bw[p] / 1e6).round(1) for p in bw.columns},
                title="Approved amount by effective-to-expiry window ($M)",
                x_label="Deal length",
                stacked=True,
                height=380,
                key="pg_tenor_bands",
            )
        t3, t4 = st.columns(2)
        with t3:
            if lw.empty:
                st.info("No programs have both a decision date and an effective date in this selection.")
            else:
                charts.line(
                    ty_years,
                    {p: lw[p] for p in lw.columns},
                    title="Days from decision to effective date, by program",
                    height=380,
                    key="pg_lag",
                )
        with t4:
            tm_y = d.pivot_table(index="fiscal_year", columns="term", values="approved_amount", aggfunc="sum", fill_value=0).sort_index()
            tm_sum = tm_y.sum(axis=1)
            tm_share = tm_y.div(tm_sum.where(tm_sum > 0), axis=0).fillna(0) * 100
            charts.share_over_time(
                tm_share.index,
                {t_: tm_share[t_].round(1) for t_ in tm_share.columns},
                title="Share of approved amount by financing term (%)",
                height=380,
                key="pg_term_share",
            )
        st.caption(
            "The window is the time between the effective date and the expiration date. Working-capital deals have no effective date, so they count from the decision date. "
            "It is not the financing term: a long-term guarantee can have a window of under a year, which is why the last chart uses the Term column instead. "
            "The delay chart is the gap between the decision and the effective date, for deals with both dates and a gap between 0 and 3 years. "
            "Only approved deals that were not cancelled are counted. It follows the period bar and the Programs filter."
        )
        
    # Special features
    sf = features()
    sf = sf[sf["fiscal_year"].between(y_min, y_max) & sf["program"].isin(selected)]
    if not sf.empty:
        st.markdown("**Special features**")
        fy = sorted(sf["fiscal_year"].unique())

        def yearly(frame, col="deals_approved"):
            return frame.groupby("fiscal_year")[col].sum().reindex(fy, fill_value=0)

        def pct_of(part, whole):
            if hasattr(whole, "where"):
                return (part / whole.where(whole > 0) * 100).fillna(0)
            return (part / whole * 100) if whole > 0 else 0

        ins = sf[sf["program"] == "Insurance"]
        wc = sf[sf["program"] == "Working Capital"]
        mx = sf[sf["is_multiyear"]]

        ins_b_s, ins_t_s = yearly(ins[ins["is_brokered"]]), yearly(ins)
        ins_share_s = pct_of(ins_b_s, ins_t_s)
        wc_d_s, wc_t_s = yearly(wc[wc["is_wc_delegated"]]), yearly(wc)
        wc_share_s = pct_of(wc_d_s, wc_t_s)
        mx_s = yearly(mx)

        fc = st.columns(3)
        kpi(fc[0], "Brokered insurance", f"{pct_of(ins_b_s.sum(), ins_t_s.sum()):.1f}%" if ins_t_s.sum() else "n/a", ins_share_s,
            delta_pts(ins_share_s),
            "Share of approved insurance policies that were placed through a broker.",
            chart=None)
        kpi(fc[1], "Delegated working capital", f"{pct_of(wc_d_s.sum(), wc_t_s.sum()):.1f}%" if wc_t_s.sum() else "n/a", wc_share_s,
            delta_pts(wc_share_s),
            "Share of approved working-capital deals decided under EXIM's delegated authority program, where the lender approves on EXIM's behalf.",
            chart=None)
        kpi(fc[2], "Multiyear extensions", f"{int(mx_s.sum()):,}", mx_s,
            delta_pct(mx_s),
            "Working-capital deals that are extensions of earlier multiyear facilities, made while EXIM's authority had lapsed.",
            chart=None, delta_color="off")

        f1, f2 = st.columns(2)
        with f1:
            if ins_t_s.sum() == 0:
                st.info("No insurance deals in this selection.")
            else:
                ins_amt_b, ins_amt_t = yearly(ins[ins["is_brokered"]], "approved_amount"), yearly(ins, "approved_amount")
                charts.line(
                    fy,
                    {"By number of policies (%)": ins_share_s.round(1), "By amount (%)": pct_of(ins_amt_b, ins_amt_t).round(1)},
                    title="Brokered share of insurance over time (%)",
                    height=380,
                    key="pg_brokered_share",
                )
        with f2:
            pol = (
                ins[ins["policy_type"] != "Not applicable"]
                .groupby(["policy_type", "is_brokered"])["approved_amount"].sum().unstack(fill_value=0)
                .reindex(columns=[False, True], fill_value=0)
            )
            pol = pol.loc[pol.sum(axis=1).nlargest(10).index]
            if pol.empty:
                st.info("No insurance policy types in this selection.")
            else:
                charts.bar(
                    pol.index,
                    {"Not brokered": (pol[False] / 1e6).round(1), "Brokered": (pol[True] / 1e6).round(1)},
                    title="Brokered or not, 10 largest policy types ($M)",
                    x_label="Policy type",
                    stacked=True,
                    horizontal=True,
                    height=380,
                    key="pg_brokered_types",
                )

        f3, f4 = st.columns(2)
        with f3:
            if wc_t_s.sum() == 0:
                st.info("No working-capital deals in this selection.")
            else:
                charts.bar(
                    fy,
                    {"Delegated authority": wc_d_s, "Other authority": wc_t_s - wc_d_s},
                    title="Working-capital deals by who decided",
                    stacked=True,
                    height=380,
                    key="pg_wc_delegated",
                )
        with f4:
            if wc_t_s.sum() == 0:
                st.info("No working-capital deals in this selection.")
            else:
                wd_a, wo_a = yearly(wc[wc["is_wc_delegated"]], "approved_amount"), yearly(wc[~wc["is_wc_delegated"]], "approved_amount")
                wo_s = wc_t_s - wc_d_s
                charts.line(
                    fy,
                    {
                        "Delegated authority": (wd_a / wc_d_s.where(wc_d_s > 0) / 1e6).round(2),
                        "Other authority": (wo_a / wo_s.where(wo_s > 0) / 1e6).round(2),
                    },
                    title="Average working-capital deal size by who decided ($M)",
                    height=380,
                    key="pg_wc_size",
                )

        f5, f6 = st.columns(2)
        with f5:
            if mx_s.sum() == 0:
                st.info("No multiyear working-capital extensions in this selection.")
            else:
                charts.bar(fy, {"Extension deals": mx_s}, title="Multiyear working-capital extensions by fiscal year", height=380, key="pg_mx_deals")
        with f6:
            if mx_s.sum() == 0:
                st.info("No multiyear working-capital extensions in this selection.")
            else:
                mx_a = yearly(mx, "approved_amount")
                wc_a = yearly(wc, "approved_amount")
                charts.line(
                    fy,
                    {"Extensions as % of working-capital amount": pct_of(mx_a, wc_a).round(1)},
                    title="How much of working-capital approvals were extensions (%)",
                    height=380,
                    key="pg_mx_share",
                )
        st.caption(
            "Brokered: the insurance policy was placed through a broker. Delegated: the lender approved the working-capital deal under EXIM's delegated authority program. "
            "Multiyear extensions: EXIM's data dictionary says these are extensions of earlier multiyear working-capital facilities, made while EXIM's authority had lapsed, "
            "so they appear only in those years. Only approved deals that were not cancelled are counted. "
            "It follows the period bar and the Programs filter, so the insurance and working-capital charts need those programs selected."
        )
        
    # Compare programs
    st.markdown("**Compare programs**")
    cmp_ctrl, _ = st.columns(2)
    picks = cmp_ctrl.multiselect(
        "Programs to compare (two or three)", programs, default=programs[:2], max_selections=3, key="pg_cmp"
    )
    if len(picks) < 2:
        st.info("Pick at least two programs to compare.")
    else:
        cb = df[df["fiscal_year"].between(y_min, y_max) & df["program"].isin(picks)]
        ce = entity_detail()
        ce = ce[ce["fiscal_year"].between(y_min, y_max) & ce["program"].isin(picks)]
        cyears = sorted(df[df["fiscal_year"].between(y_min, y_max)]["fiscal_year"].unique())

        def by_year(value, source=cb):
            return (
                source.pivot_table(index="fiscal_year", columns="program", values=value, aggfunc="sum", fill_value=0)
                .reindex(cyears, fill_value=0)
                .reindex(columns=picks, fill_value=0)
            )

        amt_y, deals_y = by_year("approved_amount"), by_year("deals_approved")

        growth = pd.DataFrame(index=cyears)
        for p in picks:
            s = amt_y[p]
            nz = s[s > 0]
            growth[p] = (s / nz.iloc[0] * 100).where(s.index >= nz.index[0]) if not nz.empty else None
        avg_y = amt_y / deals_y.where(deals_y > 0) / 1e6

        k1, k2 = st.columns(2)
        with k1:
            charts.line(
                cyears,
                {p: growth[p].round(1) for p in picks},
                title="Growth index (each program's first approved year = 100)",
                height=380,
                key="pg_cmp_index",
            )
        with k2:
            charts.line(
                cyears,
                {p: avg_y[p].round(2) for p in picks},
                title="Average deal size ($M)",
                height=380,
                key="pg_cmp_avg",
            )

        tot = cb.groupby("program")[["deals_approved", "deals_declined", "deals_cancelled", "approved_amount"]].sum().reindex(picks, fill_value=0)
        etot = ce.groupby("program")[["disbursed_amount", "outstanding_amount"]].sum().reindex(picks, fill_value=0)
        measures = {
            "Approved deals": tot["deals_approved"],
            "Approved amount ($M)": (tot["approved_amount"] / 1e6).round(1),
            "Average deal ($M)": (tot["approved_amount"] / tot["deals_approved"].where(tot["deals_approved"] > 0) / 1e6).round(2),
            "Disbursed ($M)": (etot["disbursed_amount"] / 1e6).round(1),
            "Outstanding ($M)": (etot["outstanding_amount"] / 1e6).round(1),
            "Declined deals": tot["deals_declined"],
            "Cancelled deals": tot["deals_cancelled"],
        }
        prof = {p: [float(m.loc[p]) if pd.notna(m.loc[p]) else 0.0 for m in measures.values()] for p in picks}

        def mix(col):
            m = cb.pivot_table(index="program", columns=col, values="approved_amount", aggfunc="sum", fill_value=0).reindex(picks, fill_value=0)
            return m.div(m.sum(axis=1).where(m.sum(axis=1) > 0), axis=0).fillna(0) * 100

        am, tmx = mix("decision_authority"), mix("term")
        k3, k4 = st.columns(2)
        with k3:
            charts.log_bar(
                list(measures),
                prof,
                title="Program profile (log scale)",
                height=380,
                key="pg_cmp_profile",
            )
        with k4:
            charts.bar(
                am.index,
                {a_: am[a_].round(1) for a_ in am.columns},
                title="Who decides: decision authority mix (% of approved amount)",
                x_label="Program",
                stacked=True,
                horizontal=True,
                height=380,
                key="pg_cmp_auth",
            )

        all_y = df[df["fiscal_year"].between(y_min, y_max)].groupby("fiscal_year")["approved_amount"].sum().reindex(cyears, fill_value=0)
        share_y = amt_y.div(all_y.where(all_y > 0), axis=0).fillna(0) * 100
        k5, k6 = st.columns(2)
        with k5:
            charts.bar(
                tmx.index,
                {t_: tmx[t_].round(1) for t_ in tmx.columns},
                title="Financing term mix (% of approved amount)",
                x_label="Program",
                stacked=True,
                horizontal=True,
                height=380,
                key="pg_cmp_term",
            )
        with k6:
            charts.line(
                cyears,
                {p: share_y[p].round(1) for p in picks},
                title="Share of all approved amount (%)",
                height=380,
                key="pg_cmp_share",
            )
        st.caption(
            "The growth index starts each program at 100 in its first approved year, so lines compare speed of growth even when the programs differ greatly in size. "
            "The profile chart is on a log scale (each step up is ten times more), so compare bars within one measure, not across measures. "
            "A program with no declines or cancellations has no bar for them, because a log scale cannot show zero. "
            "The mix charts show how each program's approved amount splits by decision authority and financing term. "
            "It follows the period bar, but the programs come only from the picker."
        )
else:
    st.caption("Switch on 'Detailed analysis' at the top of the page for more charts.")

@st.fragment
def policy_table(pt, pt_df):
    data = pt[["policy_type", "policy_type_description", "deals_approved", "approved_amount", "deals_declined", "outstanding_amount"]].copy()
    data["approved_amount"] = (data["approved_amount"] / 1e6).round(1)
    data["outstanding_amount"] = (data["outstanding_amount"] / 1e6).round(1)
    data.columns = ["Policy type", "Description", "Approved deals", "Approved amount ($M)", "Declined deals", "Outstanding ($M)"]
    data.insert(0, "View", ":material/open_in_full: View")

    def on_view():
        st.session_state["pt_open"] = st.session_state["pt_click"]["row"]

    with st.container(border=True):
        st.markdown(f"**All insurance policy types** ({len(pt)})")
        st.dataframe(
            data,
            hide_index=True,
            height=340,
            width="stretch",
            column_config={"View": st.column_config.ButtonColumn("", type="tertiary", on_click=on_view, key="pt_click", width="small")},
        )
    idx = st.session_state.pop("pt_open", None)
    if idx is not None:
        row = pt.iloc[idx]
        trend = pt_df[pt_df["policy_type"] == row["policy_type"]].groupby("fiscal_year", as_index=False)["approved_amount"].sum()
        show_policy(row.to_dict(), trend)


if pt.empty:
    st.info("No insurance policy types in the selected programs.")
else:
    policy_table(pt, pt_df)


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
    st.markdown("**Decisions by program** · press View for a program's full profile")
    selectable_table(
        t,
        ["Program", "Approved deals", "Declined deals", "Cancelled deals", "Approval rate", "Approved amount ($M)", "Declined amount ($M)"],
        "pg_prog_table",
        "program",
        {"program": "Program"},
        {},
        entity_detail,
        y_min,
        y_max,
        selected,
        height=215,
    )