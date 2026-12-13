import re, sys
from pathlib import Path

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.db import get_session

THRESHOLDS = {
    "primary_lender": (95, 85),
    "primary_applicant": (95, 85),
    "primary_exporter": (95, 90),
    "primary_borrower": (95, 95),  # no review band
    "primary_source_of_repayment_psor": (95, 95),  # no review band
}

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

SUFFIXES = {"INCORPORATED": "INC", "CORPORATION": "CORP", "COMPANY": "CO",
            "LIMITED": "LTD", "NATIONAL ASSOCIATION": "NA"}

GENERIC = {"INTERNATIONAL", "INDUSTRIES", "INDUSTRY", "TECHNOLOGIES", "TECHNOLOGY",
           "MANUFACTURING", "ENTERPRISES", "PRODUCTS", "SYSTEMS", "GROUP", "SERVICES",
           "HOLDINGS", "TRADING", "FOODS", "AEROSPACE", "USA"}


def norm(v):
    v = v.upper().replace("&", " AND ")
    v = re.sub(r"\(.*?\)", " ", v)  # drop branch brackets
    v = re.sub(r"[.']", "", v)
    v = re.sub(r"[^A-Z0-9 ]", " ", v)
    v = re.sub(r"\b([A-Z]) (?=[A-Z]\b)", r"\1", v)  # N A -> NA, J P -> JP
    v = re.sub(r"\s+", " ", v).strip()
    v = re.sub(r"^THE | THE$", "", v)
    for k, s in SUFFIXES.items():
        v = re.sub(rf"\b{k}\b", s, v)
    return v


def core(k):
    return " ".join(w for w in k.split() if w not in GENERIC) or k


def std_suffix(v):
    v = re.sub(r"\bL\.\s?L\.\s?C\b\.?", "LLC", v, flags=re.I)
    v = re.sub(r"\bL\.\s?L\.\s?P\b\.?", "LLP", v, flags=re.I)
    v = re.sub(r"\bL\.\s?P\b\.?", "LP", v, flags=re.I)
    v = re.sub(r"\bL\.\s?C\b\.?", "L.C.", v, flags=re.I)
    v = re.sub(r"\bincorporated\b\.?", "Inc.", v, flags=re.I)
    v = re.sub(r"\binc\b\.?", "Inc.", v, flags=re.I)
    v = re.sub(r"\bN\.?\s?A\b\.?(?=\s*(?:$|[,(]))", "N.A.", v, flags=re.I)
    v = re.sub(r"\bS\.\s?A\b\.?(?=\s*(?:$|[,(]))", "S.A.", v, flags=re.I)
    return re.sub(r"\b(llc|llp|lp|lllp|pllc|plc)\b", lambda m: m.group(1).upper(), v, flags=re.I)

ACRO_SKIP = {"LLC", "LLP", "LP", "LLLP", "PLLC", "PLC", "INC", "CO", "LTD", "NA", "AND", "OF", "THE", "DBA",
             "CORP", "BANK", "GROUP", "TRUST", "FUND", "CAPITAL"}


def build_acronyms(values):
    acr = set()
    for v in values:
        if v.isupper() or v.islower():
            continue
        acr |= set(re.findall(r"\b[A-Z]{2,5}\b", v)) - ACRO_SKIP
    return acr


def fix_acronyms(v, acr):
    return re.sub(r"\b[A-Za-z]{2,5}\b",
                  lambda m: m.group(0).upper() if m.group(0).upper() in acr else m.group(0), v)

def find(p, i):
    while p[i] != i:
        p[i] = p[p[i]]
        i = p[i]
    return i


def clean_column(column, auto, review_cut):
    session = get_session()
    df = pd.read_sql(text(
        f"SELECT TRIM({column}) AS raw_value, COUNT(*) AS n "
        f"FROM bronze.raw_exim_fy26q3 "
        f"WHERE NULLIF(TRIM({column}), '') IS NOT NULL GROUP BY 1"), session.connection())
    session.close()

    df["key"] = df.raw_value.map(norm)
    acr = build_acronyms(df.raw_value)

    # Step 1: exact merge on normalized key
    df["mixed"] = ~df.raw_value.str.isupper()
    df = df.sort_values(["mixed", "n"], ascending=False)
    g = df.groupby("key", sort=False).agg(canonical=("raw_value", "first"), n=("n", "sum")).reset_index()

    # Step 2: fuzzy merge on the distinctive part of each name
    g["core"] = g.key.map(core)
    sim = process.cdist(g.core, g.core, scorer=fuzz.token_sort_ratio, workers=-1, score_cutoff=review_cut)
    digits = [tuple(re.findall(r"\d+", k)) for k in g.key]
    gen = [frozenset(w for w in k.split() if w in GENERIC) for k in g.key]

    parent = list(range(len(g)))
    review = []
    for i, j in zip(*np.nonzero(np.triu(sim, 1))):
        if digits[i] != digits[j]:
            continue
        if sim[i, j] >= auto and gen[i] == gen[j]:
            parent[find(parent, i)] = find(parent, j)
        else:
            review.append((i, j))

    g["group"] = [find(parent, i) for i in range(len(g))]
    gn = g.groupby("group").n.sum()
    g["mixed"] = ~g.canonical.str.isupper()
    canon = g.sort_values(["mixed", "n"], ascending=False).groupby("group").first().canonical

    # Mapping table: raw -> canonical
    df = df.merge(g[["key", "group"]], on="key")
    df["canonical_value"] = df.group.map(canon)
    df["method"] = np.where(df.raw_value == df.canonical_value, "canonical",
                   np.where(df.key == df.canonical_value.map(norm), "exact_key", "fuzzy_auto"))

    # Reviewed overrides first: their from_value matches the unstandardized canonical name
    ov_path = DATA_DIR / f"overrides_{column}.csv"
    n_over = 0
    if ov_path.exists():
        ov = pd.read_csv(ov_path)
        mapping = dict(zip(ov.from_value, ov.to_value))
        mask = df.canonical_value.isin(mapping)
        df.loc[mask, "canonical_value"] = df.loc[mask, "canonical_value"].map(mapping)
        df.loc[mask, "method"] = "reviewed"
        n_over = int(mask.sum())

    # Then standardize casing, acronyms and legal suffixes
    df["canonical_value"] = df.canonical_value.map(lambda v: fix_acronyms(v, acr)).map(std_suffix)
    changed = (df.method == "canonical") & (df.raw_value != df.canonical_value)
    df.loc[changed, "method"] = "standardized"
    df[["raw_value", "canonical_value", "method"]].to_csv(DATA_DIR / f"map_{column}.csv", index=False)

    # Review queue: middle-band clusters, ranked by row count
    p2 = list(range(len(g)))
    for i, j in review:
        a, b = find(parent, i), find(parent, j)
        if a != b:
            p2[find(p2, a)] = find(p2, b)

    clusters = {}
    for r in gn.index:
        clusters.setdefault(find(p2, r), []).append(r)

    rows = []
    for members in clusters.values():
        if len(members) > 1:
            rows.append((int(sum(gn[m] for m in members)),
                         " ; ".join(f"{canon[m]} ({gn[m]})" for m in sorted(members, key=lambda m: -gn[m]))))
    rows.sort(reverse=True)
    pd.DataFrame(rows, columns=["total_rows", "variants"]).to_csv(DATA_DIR / f"review_{column}.csv", index=False)

    print(f"{column}: distinct raw {len(df)} | after exact {len(g)} | after auto-fuzzy {g.group.nunique()} "
          f"| review clusters {len(rows)} | overrides applied to {n_over}")


columns = sys.argv[1:] or list(THRESHOLDS)
for col in columns:
    if col not in THRESHOLDS:
        raise ValueError(f"Unsupported column: {col}")
    clean_column(col, *THRESHOLDS[col])