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
}


def short(s, n=32):
    return s if len(s) <= n else s[: n - 1] + "…"

UNNAMED = {"Unknown", "Multiple - Exporters"}


@st.dialog("Profile", width="large")
def profile_dialog(kind, title, df):
    cfg = ENTITY[kind]
    st.markdown(f"### {title}")
    st.caption("Follows the period and programs chosen on the page")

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
        if not pm.empty:
            charts.donut(
                pm["program"], (pm["approved_amount"] / 1e6).round(1),
                title="Program mix ($M)", label="Program", value_label="Approved amount ($M)",
                show_pct=True, height=300, key=f"pf_{kind}_program",
            )
    with b2:
        if not tm.empty:
            charts.donut(
                tm["term"], (tm["approved_amount"] / 1e6).round(1),
                title="Term mix ($M)", label="Term", value_label="Approved amount ($M)",
                show_pct=True, height=300, key=f"pf_{kind}_term",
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


def selectable_table(table, show_cols, state_key, kind, keys, column_config, loader, y_min, y_max, selected):
    picked = (st.session_state.get(state_key) or {}).get("selection", {}).get("rows", [])
    note, btn = st.columns([6, 1.2], vertical_alignment="center")
    note.caption("Select a row, then press View for its detailed breakdown.")
    view = btn.button("View", icon=":material/open_in_full:", key=f"{state_key}_view", disabled=not picked, width="stretch")
    st.dataframe(
        table[show_cols],
        hide_index=True,
        height=340,
        width="stretch",
        column_config=column_config,
        on_select="rerun",
        selection_mode="single-row",
        key=state_key,
    )
    if view and picked:
        row = table.iloc[picked[0]]
        filters = {raw: row[shown] for raw, shown in keys.items()}
        df = loader()
        df = df[df["fiscal_year"].between(y_min, y_max) & df["program"].isin(selected)]
        for raw, val in filters.items():
            df = df[df[raw] == val]
        profile_dialog(kind, str(filters[ENTITY[kind]["title_col"]]), df)