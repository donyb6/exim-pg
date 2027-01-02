from typing import Literal

import streamlit as st

from queries import entity_detail

Dimension = Literal["country", "exporter", "lender", "borrower", "industry", "us_state", "program", "term"]
Measure = Literal[
    "approved_amount", "deals_approved", "deals_declined", "deals_cancelled",
    "disbursed_amount", "undisbursed_amount", "outstanding_amount",
]

COLS = {
    "country": "country_name", "exporter": "exporter", "lender": "lender", "borrower": "borrower",
    "industry": "product_description", "us_state": "state_name", "program": "program", "term": "term",
}
SKIP = {"Unknown", "Multiple - Exporters"}
MONEY = {"approved_amount", "disbursed_amount", "undisbursed_amount", "outstanding_amount"}
RELATED = {
    "country": ["exporter", "lender", "industry"],
    "exporter": ["lender", "borrower", "country"],
    "lender": ["borrower", "exporter", "country"],
    "borrower": ["lender", "exporter", "country"],
    "industry": ["exporter", "lender", "country"],
    "us_state": ["exporter", "lender", "industry"],
    "program": ["exporter", "lender", "country"],
    "term": ["program", "lender", "country"],
}
NOTE = (
    "Money is in US$ millions. Approved figures count deals that were approved and not cancelled. "
    "Entries with no named party (Unknown, Multiple - Exporters) are left out of rankings."
)


def _v(measure, value):
    return round(float(value) / 1e6, 1) if measure in MONEY else int(value)


def _frame(year_from, year_to, program):
    df = entity_detail()
    if year_from:
        df = df[df["fiscal_year"] >= year_from]
    if year_to:
        df = df[df["fiscal_year"] <= year_to]
    if program:
        df = df[df["program"].str.lower() == program.strip().lower()]
    return df


def _done(tool, filters, rows, note=NOTE):
    out = {"tool": tool, "filters": filters, "rows": rows, "note": note}
    st.session_state.setdefault("ai_log", []).append(out)
    return out


def rank_by(dimension: Dimension, measure: Measure, top_n: int = 10, year_from: int = 0, year_to: int = 0, program: str = "") -> dict:
    """Rank entities by a measure, largest first, with each one's share of the total.
    Use for questions like 'top 10 countries by approved amount' or 'which lenders carry the most outstanding exposure'.
    Leave year_from, year_to (0) and program ('') empty for all years and programs."""
    col = COLS[dimension]
    df = _frame(year_from, year_to, program)
    df = df[~df[col].isin(SKIP)]
    s = df.groupby(col)[measure].sum().sort_values(ascending=False)
    s = s[s > 0]
    total = s.sum()
    rows = [
        {"name": str(n), measure: _v(measure, v), "share_pct": round(v / total * 100, 1) if total else 0}
        for n, v in s.head(max(1, min(top_n, 25))).items()
    ]
    filters = {"dimension": dimension, "measure": measure, "year_from": year_from or "first", "year_to": year_to or "last", "program": program or "all"}
    return _done("rank_by", filters, rows, NOTE + f" share_pct is the share of the total across all {len(s):,} named entries.")


def trend(measure: Measure, split_by: Literal["none", "program", "term"] = "none", year_from: int = 0, year_to: int = 0, program: str = "") -> dict:
    """Yearly values of a measure by fiscal year, optionally split by program or term.
    Use for questions about change over time, peaks, growth or decline."""
    df = _frame(year_from, year_to, program)
    if split_by == "none":
        s = df.groupby("fiscal_year")[measure].sum()
        rows = [{"fiscal_year": int(y), measure: _v(measure, v)} for y, v in s.items()]
    else:
        w = df.pivot_table(index="fiscal_year", columns=split_by, values=measure, aggfunc="sum", fill_value=0)
        rows = [{"fiscal_year": int(y), **{str(c): _v(measure, w.loc[y, c]) for c in w.columns}} for y in w.index]
    filters = {"measure": measure, "split_by": split_by, "year_from": year_from or "first", "year_to": year_to or "last", "program": program or "all"}
    return _done("trend", filters, rows)


def compare_years(dimension: Dimension, measure: Measure, year_a: int, year_b: int, top_n: int = 5, program: str = "") -> dict:
    """Compare two fiscal years and list the entities that gained and lost the most going from year_a to year_b.
    Use for questions like 'which markets grew most between 2015 and 2020'."""
    col = COLS[dimension]
    df = _frame(0, 0, program)
    df = df[~df[col].isin(SKIP)]
    a = df[df["fiscal_year"] == year_a].groupby(col)[measure].sum()
    b = df[df["fiscal_year"] == year_b].groupby(col)[measure].sum()
    ch = b.sub(a, fill_value=0)
    ch = ch[ch != 0]
    n = max(1, min(top_n, 15))

    def row(name, v, direction):
        base = a.get(name, 0)
        return {
            "direction": direction, "name": str(name),
            f"year_{year_a}": _v(measure, base), f"year_{year_b}": _v(measure, b.get(name, 0)),
            "change": _v(measure, v), "change_pct": round(v / base * 100, 1) if base else None,
        }

    rows = [row(k, v, "gain") for k, v in ch.nlargest(n).items() if v > 0]
    rows += [row(k, v, "decline") for k, v in ch.nsmallest(n).items() if v < 0]
    filters = {"dimension": dimension, "measure": measure, "year_a": year_a, "year_b": year_b, "program": program or "all"}
    return _done("compare_years", filters, rows, NOTE + f" Total {year_a}: {_v(measure, a.sum())}. Total {year_b}: {_v(measure, b.sum())}.")


def entity_profile(entity_type: Dimension, name: str, year_from: int = 0, year_to: int = 0) -> dict:
    """Summary of one named entity (a country, exporter, lender, borrower, industry, state, program or term):
    its totals, active years, peak year and its top related entities. Use for questions about one specific name.
    If several names match, a list of candidates is returned instead."""
    col = COLS[entity_type]
    df = _frame(year_from, year_to, "")
    names = [n for n in df[col].dropna().unique()]
    key = name.strip().lower()
    hits = [n for n in names if str(n).lower() == key] or [n for n in names if key in str(n).lower()]
    filters = {"entity_type": entity_type, "name": name, "year_from": year_from or "first", "year_to": year_to or "last"}
    if not hits:
        return _done("entity_profile", filters, [], f"No {entity_type} matches '{name}'.")
    if len(hits) > 1:
        amounts = df[df[col].isin(hits)].groupby(col)["approved_amount"].sum().sort_values(ascending=False)
        rows = [{"candidate": str(n), "approved_amount": _v("approved_amount", v)} for n, v in amounts.head(10).items()]
        return _done("entity_profile", filters, rows, f"{len(hits)} names match '{name}'. Ask which one is meant.")
    hit = hits[0]
    sub = df[df[col] == hit]
    cols = ["deals_approved", "deals_declined", "deals_cancelled", "approved_amount", "disbursed_amount", "outstanding_amount"]
    summary = {"name": str(hit), **{k: _v(k, v) for k, v in sub[cols].sum().items()}}
    yr = sub.groupby("fiscal_year")["approved_amount"].sum()
    live = yr[yr > 0]
    if not live.empty:
        summary.update({
            "first_active_year": int(live.index.min()), "last_active_year": int(live.index.max()),
            "peak_year": int(live.idxmax()), "peak_year_approved_amount": _v("approved_amount", live.max()),
        })
    rows = [summary]
    for rel in RELATED[entity_type]:
        rc = COLS[rel]
        top = sub[~sub[rc].isin(SKIP)].groupby(rc)["approved_amount"].sum().nlargest(3)
        rows.append({f"top_{rel}": [{"name": str(n), "approved_amount": _v("approved_amount", v)} for n, v in top.items() if v > 0]})
    return _done("entity_profile", filters, rows)


def headline_numbers(year_from: int = 0, year_to: int = 0, program: str = "") -> dict:
    """Overall totals: approved amount, deals approved, declined and cancelled, approval rate, disbursed and outstanding money,
    and how many countries, exporters and lenders were involved. Use for broad 'how much' or 'how many' questions."""
    df = _frame(year_from, year_to, program)
    cols = ["deals_approved", "deals_declined", "deals_cancelled", "approved_amount", "disbursed_amount", "undisbursed_amount", "outstanding_amount"]
    t = df[cols].sum()
    decided = t["deals_approved"] + t["deals_declined"]
    live = df[df["approved_amount"] > 0]
    row = {k: _v(k, v) for k, v in t.items()}
    row["approval_rate_pct"] = round(t["deals_approved"] / decided * 100, 2) if decided else None
    row["countries"] = int(live["country_name"].nunique())
    row["exporters"] = int(live.loc[~live["exporter"].isin(SKIP), "exporter"].nunique())
    row["lenders"] = int(live.loc[~live["lender"].isin(SKIP), "lender"].nunique())
    filters = {"year_from": year_from or "first", "year_to": year_to or "last", "program": program or "all"}
    return _done("headline_numbers", filters, [row])


TOOLS = [rank_by, trend, compare_years, entity_profile, headline_numbers]