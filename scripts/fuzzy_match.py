import re, sys
from pathlib import Path

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.db import get_session

COLUMN = sys.argv[1]
AUTO, REVIEW = 95, 85  # similarity thresholds. increase to 95, 90 for primary_exporter; 95, 95 for primary_borrower and psor

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

SUFFIXES = {"INCORPORATED": "INC", "CORPORATION": "CORP", "COMPANY": "CO",
            "LIMITED": "LTD", "NATIONAL ASSOCIATION": "NA"}

GENERIC = {"INTERNATIONAL", "INDUSTRIES", "INDUSTRY", "TECHNOLOGIES", "TECHNOLOGY",
           "MANUFACTURING", "ENTERPRISES", "PRODUCTS", "SYSTEMS", "GROUP", "SERVICES",
           "HOLDINGS", "TRADING", "FOODS", "AEROSPACE", "USA"}


def core(k):
    return " ".join(w for w in k.split() if w not in GENERIC) or k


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
    v = re.sub(r"( (INC|NA|CORP|CO|LTD|LLC))+$", "", v)  # trailing legal suffixes
    return v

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

def find(p, i):
    while p[i] != i:
        p[i] = p[p[i]]
        i = p[i]
    return i


# Load distinct values with row counts
session = get_session()
df = pd.read_sql(text(
    f"SELECT TRIM({COLUMN}) AS raw_value, COUNT(*) AS n "
    f"FROM bronze.raw_exim_fy26q3 "
    f"WHERE NULLIF(TRIM({COLUMN}), '') IS NOT NULL GROUP BY 1"), session.connection())
session.close()
df["key"] = df.raw_value.map(norm)

# Step 1: exact merge on normalized key
df = df.sort_values("n", ascending=False)
g = df.groupby("key", sort=False).agg(canonical=("raw_value", "first"), n=("n", "sum")).reset_index()

# Step 2: fuzzy merge on distinct keys
g["core"] = g.key.map(core)
sim = process.cdist(g.core, g.core, scorer=fuzz.token_sort_ratio, workers=-1, score_cutoff=REVIEW)
digits = [tuple(re.findall(r"\d+", k)) for k in g.key]
gen = [frozenset(w for w in k.split() if w in GENERIC) for k in g.key]

parent = list(range(len(g)))
review = []
for i, j in zip(*np.nonzero(np.triu(sim, 1))):
    if digits[i] != digits[j]:
        continue
    if sim[i, j] >= AUTO and gen[i] == gen[j]:  # same generic words too
        parent[find(parent, i)] = find(parent, j)
    else:
        review.append((i, j))

g["group"] = [find(parent, i) for i in range(len(g))]
gn = g.groupby("group").n.sum()
canon = g.loc[g.groupby("group").n.idxmax()].set_index("group").canonical

# Mapping table: raw -> canonical
df = df.merge(g[["key", "group"]], on="key")
df["canonical_value"] = df.group.map(canon)
df["method"] = np.where(df.raw_value == df.canonical_value, "canonical",
               np.where(df.key == df.canonical_value.map(norm), "exact_key", "fuzzy_auto"))

ov_path = DATA_DIR / f"overrides_{COLUMN}.csv"
if ov_path.exists():
    ov = pd.read_csv(ov_path)
    mapping = dict(zip(ov.from_value, ov.to_value))
    mask = df.canonical_value.isin(mapping)
    df.loc[mask, "canonical_value"] = df.loc[mask, "canonical_value"].map(mapping)
    df.loc[mask, "method"] = "reviewed"
    print(f"overrides applied to {mask.sum()} raw values")

df["canonical_value"] = df.canonical_value.map(std_suffix)
changed = (df.method == "canonical") & (df.raw_value != df.canonical_value)
df.loc[changed, "method"] = "suffix_std"

df[["raw_value", "canonical_value", "method"]].to_csv(DATA_DIR / f"map_{COLUMN}.csv", index=False)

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
pd.DataFrame(rows, columns=["total_rows", "variants"]).to_csv(DATA_DIR / f"review_{COLUMN}.csv", index=False)

print(f"distinct raw: {len(df)} | after exact: {len(g)} | after auto-fuzzy: {g.group.nunique()} | review clusters: {len(rows)}")