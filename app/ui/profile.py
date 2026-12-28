import streamlit as st

from ui import charts
from ui.components import money

ENTITY = {
    "industry": {
        "title_col": "product_description",
        "tops": [("exporter", "Top 5 exporters ($M)", "Exporter"), ("country_name", "Top 5 markets ($M)", "Country")],
        "relations": [
            ("exporter", "Exporters", "exporter"),
            ("lender", "Financial institutions", "financial institution"),
            ("borrower", "Borrowers", "borrower"),
            ("country_name", "Markets", "market"),
            ("state_name", "Locations", "location"),
        ],
        "over_time": ("exporter", "exporters"),
    },
    "exporter": {
        "title_col": "exporter",
        "tops": [("product_description", "Top 5 industries ($M)", "Industry"), ("country_name", "Top 5 markets ($M)", "Country")],
        "relations": [
            ("lender", "Financial institutions", "financial institution"),
            ("borrower", "Borrowers", "borrower"),
            ("product_description", "Industries", "industry"),
            ("country_name", "Markets", "market"),
        ],
        "over_time": ("lender", "financial institutions"),
    },
    "location": {
        "title_col": "state_name",
        "tops": [("exporter", "Top 5 exporters ($M)", "Exporter"), ("product_description", "Top 5 industries ($M)", "Industry")],
        "relations": [
            ("exporter", "Exporters", "exporter"),
            ("lender", "Financial institutions", "financial institution"),
            ("product_description", "Industries", "industry"),
            ("country_name", "Markets", "market"),
        ],
        "over_time": ("exporter", "exporters"),
    },
    "lender": {
        "title_col": "lender",
        "tops": [("borrower", "Top 5 borrowers ($M)", "Borrower"), ("country_name", "Top 5 markets ($M)", "Country")],
        "relations": [
            ("borrower", "Borrowers", "borrower"),
            ("exporter", "Exporters", "exporter"),
            ("product_description", "Industries", "industry"),
            ("country_name", "Markets", "market"),
        ],
        "over_time": ("borrower", "borrowers"),
    },
    "borrower": {
        "title_col": "borrower",
        "tops": [("lender", "Top 5 lenders ($M)", "Lender"), ("country_name", "Top 5 markets ($M)", "Country")],
        "relations": [
            ("lender", "Financial institutions", "financial institution"),
            ("exporter", "Exporters", "exporter"),
            ("product_description", "Industries", "industry"),
            ("country_name", "Markets", "market"),
        ],
        "over_time": ("lender", "financial institutions"),
    },
    "market": {
        "title_col": "country_name",
        "tops": [("exporter", "Top 5 exporters ($M)", "Exporter"), ("product_description", "Top 5 industries ($M)", "Industry")],
        "relations": [
            ("exporter", "Exporters", "exporter"),
            ("lender", "Financial institutions", "financial institution"),
            ("borrower", "Borrowers", "borrower"),
            ("product_description", "Industries", "industry"),
            ("state_name", "Exporter locations", "location"),
        ],
        "over_time": ("exporter", "exporters"),
    },
    "program": {
        "title_col": "program",
        "tops": [("exporter", "Top 5 exporters ($M)", "Exporter"), ("country_name", "Top 5 markets ($M)", "Country")],
        "relations": [
            ("exporter", "Exporters", "exporter"),
            ("lender", "Financial institutions", "financial institution"),
            ("borrower", "Borrowers", "borrower"),
            ("product_description", "Industries", "industry"),
            ("country_name", "Markets", "market"),
        ],
        "over_time": ("lender", "financial institutions"),
    },
}


def short(s, n=32):
    return s if len(s) <= n else s[: n - 1] + "…"

UNNAMED = {"Unknown", "Multiple - Exporters"}


@st.dialog("Profile", width="large")
def profile_dialog(kind, title, df, note=None):
    cfg = ENTITY[kind]
    st.markdown(f"### {title}")
    st.caption(note or "Follows the period and programs chosen on the page")

    cols = ["deals_approved", "deals_declined", "deals_cancelled", "approved_amount", "disbursed_amount", "outstanding_amount"]
    s = df[cols].sum()
    m = st.columns(6)
    m[0].metric("Approved amount", money(s["approved_amount"]), border=True)
    m[1].metric("Approved deals", f"{int(s['deals_approved']):,}", border=True)
    m[2].metric("Disbursed", money(s["disbursed_amount"]), border=True)
    m[3].metric("Outstanding", money(s["outstanding_amount"]), border=True)
    m[4].metric("Declined deals", f"{int(s['deals_declined']):,}", border=True)
    m[5].metric("Cancelled deals", f"{int(s['deals_cancelled']):,}", border=True)

    yr = df.groupby("fiscal_year", as_index=False)[cols].sum().sort_values("fiscal_year")
    total_amt = df["approved_amount"].sum()
    active = yr[yr["approved_amount"] > 0]
    notes = []
    if not active.empty:
        peak = active.loc[active["approved_amount"].idxmax()]
        notes.append(
            f"Active **FY{int(active['fiscal_year'].min())}–FY{int(active['fiscal_year'].max())}**, "
            f"with approved amount peaking in **FY{int(peak['fiscal_year'])}** ({money(peak['approved_amount'])})."
        )
    for rcol, _, singular in cfg["relations"]:
        known = df[~df[rcol].isin(UNNAMED)].groupby(rcol)["approved_amount"].sum().sort_values(ascending=False)
        if len(known) and total_amt > 0 and known.iloc[0] > 0:
            notes.append(
                f"Top {singular}: **{short(str(known.index[0]), 40)}**, "
                f"{known.iloc[0] / total_amt * 100:.1f}% of approved amount (out of {len(known):,} named)."
            )
    with st.container(border=True):
        for note in notes:
            st.markdown(f"- {note}")
    a1, a2 = st.columns(2)
    with a1:
        charts.bar(
            yr["fiscal_year"],
            {"Approved": yr["deals_approved"], "Declined": yr["deals_declined"], "Cancelled": yr["deals_cancelled"]},
            title="Deal outcomes by fiscal year",
            height=300,
            key=f"pf_{kind}_outcomes",
        )
    with a2:
        charts.line(
            yr["fiscal_year"],
            {
                "Approved": (yr["approved_amount"] / 1e6).round(1),
                "Disbursed": (yr["disbursed_amount"] / 1e6).round(1),
                "Outstanding": (yr["outstanding_amount"] / 1e6).round(1),
            },
            title="Money by fiscal year ($M)",
            height=300,
            key=f"pf_{kind}_money",
        )

    pm = df.groupby("program", as_index=False)["approved_amount"].sum()
    pm = pm[pm["approved_amount"] > 0]
    tm = df.groupby("term", as_index=False)["approved_amount"].sum()
    tm = tm[tm["approved_amount"] > 0]
    b1, b2 = st.columns(2)
    with b1:
        mix_df, mix_col, mix_title = (tm, "term", "Term mix ($M)") if kind == "program" else (pm, "program", "Program mix ($M)")
        if not mix_df.empty:
            charts.donut(
                mix_df[mix_col], (mix_df["approved_amount"] / 1e6).round(1),
                title=mix_title, label=mix_col.capitalize(), value_label="Approved amount ($M)",
                show_pct=True, height=300, key=f"pf_{kind}_mix1",
            )
    with b2:
        if kind == "program":
            ti = df.groupby("product_description")["approved_amount"].sum().sort_values(ascending=False).head(5)
            ti = ti[ti > 0]
            if not ti.empty:
                charts.bar(
                    [short(str(i)) for i in ti.index],
                    {"Approved amount ($M)": (ti / 1e6).round(1)},
                    title="Top 5 industries ($M)",
                    x_label="Industry",
                    horizontal=True,
                    height=300,
                    key=f"pf_{kind}_industries",
                )
        elif not tm.empty:
            charts.donut(
                tm["term"], (tm["approved_amount"] / 1e6).round(1),
                title="Term mix ($M)", label="Term", value_label="Approved amount ($M)",
                show_pct=True, height=300, key=f"pf_{kind}_mix2",
            )

    d1, d2 = st.columns(2)
    for slot, (col, ttl, xl) in zip((d1, d2), cfg["tops"]):
        top = df.groupby(col)["approved_amount"].sum().sort_values(ascending=False).head(5)
        top = top[top > 0]
        with slot:
            if not top.empty:
                charts.bar(
                    [short(str(i)) for i in top.index],
                    {"Approved amount ($M)": (top / 1e6).round(1)},
                    title=ttl,
                    x_label=xl,
                    horizontal=True,
                    height=300,
                    key=f"pf_{kind}_top_{col}",
                )
        ot_col, ot_label = cfg["over_time"]
    ot_top = df[~df[ot_col].isin(UNNAMED)].groupby(ot_col)["approved_amount"].sum().nlargest(5).index
    ot = df[df[ot_col].isin(ot_top)].pivot_table(
        index="fiscal_year", columns=ot_col, values="approved_amount", aggfunc="sum", fill_value=0
    ).sort_index()
    if len(ot) > 1:
        charts.area(
            ot.index,
            {short(str(n), 28): (ot[n] / 1e6).round(1) for n in ot.columns},
            title=f"Top 5 {ot_label} over time ($M)",
            height=300,
            key=f"pf_{kind}_over_time",
        )

    st.markdown("**Who they work with**")
    tabs = st.tabs([label for _, label, _ in cfg["relations"]])
    for tab, (rcol, label, singular) in zip(tabs, cfg["relations"]):
        with tab:
            rel = (
                df[~df[rcol].isin(UNNAMED)]
                .groupby(rcol, as_index=False)[["deals_approved", "approved_amount", "outstanding_amount"]]
                .sum()
            )
            rel = rel[rel["deals_approved"] > 0].sort_values("approved_amount", ascending=False)
            if rel.empty:
                st.caption("Nothing recorded for this selection.")
                continue
            rel["Share"] = rel["approved_amount"] / total_amt * 100 if total_amt else 0
            for c in ("approved_amount", "outstanding_amount"):
                rel[c] = (rel[c] / 1e6).round(1)
            name_col = singular.capitalize()
            rel = rel.rename(columns={
                rcol: name_col, "deals_approved": "Approved deals",
                "approved_amount": "Approved amount ($M)", "outstanding_amount": "Outstanding ($M)",
            })
            st.caption(f"{len(rel):,} {label.lower()}")
            st.dataframe(
                rel[[name_col, "Approved deals", "Approved amount ($M)", "Share", "Outstanding ($M)"]],
                hide_index=True,
                height=260,
                width="stretch",
                column_config={"Share": st.column_config.ProgressColumn("Share of approved", format="%.1f%%", min_value=0, max_value=100)},
            )


@st.fragment
def selectable_table(table, show_cols, state_key, kind, keys, column_config, loader, y_min, y_max, selected, height=340):
    data = table[show_cols].copy()
    data.insert(0, "View", ":material/open_in_full: View")
    click_key, open_key = f"{state_key}_click", f"{state_key}_open"

    def on_view():
        st.session_state[open_key] = st.session_state[click_key]["row"]

    cfg = {
        **column_config,
        "View": st.column_config.ButtonColumn("", type="tertiary", on_click=on_view, key=click_key, width="small"),
    }
    st.dataframe(data, hide_index=True, height=height, width="stretch", column_config=cfg)
    
    idx = st.session_state.pop(open_key, None)
    if idx is not None:
        row = table.iloc[idx]
        filters = {raw: row[shown] for raw, shown in keys.items()}
        df = loader()
        df = df[df["fiscal_year"].between(y_min, y_max) & df["program"].isin(selected)]
        for raw, val in filters.items():
            df = df[df[raw] == val]
        profile_dialog(kind, str(filters[ENTITY[kind]["title_col"]]), df)