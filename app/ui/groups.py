import re

import pandas as pd

# Parent name -> keywords found in subsidiary names. The first group that matches wins.
GROUPS = {
    "Wells Fargo": ["WELLS FARGO"],
    "JPMorgan Chase": ["JPMORGAN", "J.P. MORGAN", "J P MORGAN", "JP MORGAN", "CHASE BANK"],
    "Bank of America": ["BANK OF AMERICA", "MERRILL"],
    "Citigroup": ["CITIBANK", "CITIGROUP"],
    "Fifth Third": ["FIFTH THIRD"],
    "Regions": ["REGIONS BANK", "REGIONS FINANCIAL"],
    "TD Bank Group": ["TORONTO-DOMINION", "TORONTO DOMINION", "TD BANK", "TD BANKNORTH"],
    "CIT Group": ["CIT GROUP"],
    "GE Capital": ["GENERAL ELECTRIC CAPITAL", "GE CAPITAL"],
    "Truist (incl. BB&T, SunTrust)": ["TRUIST", "SUNTRUST", "BB&T"],
    "PNC": ["PNC"],
    "HSBC": ["HSBC"],
    "US Bank": ["U.S. BANK", "US BANK"],
    "Huntington": ["HUNTINGTON NATIONAL"],
    "Banco Monex": ["BANCO MONEX"],
    "Intercam": ["INTERCAM", "INTER BANCO"],
    "Royal Bank of Scotland": ["ROYAL BANK OF SCOTLAND"],
    "Credit Agricole": ["CREDIT AGRICOLE"],
    "Societe Generale": ["SOCIETE GENERALE"],
    "Deutsche Bank": ["DEUTSCHE BANK"],
    "Frost Bank": ["FROST"],
    "Amegy": ["AMEGY"],
    "UPS Capital": ["UPS CAPITAL"],
}

_PATTERNS = [(g, [re.compile(rf"\b{re.escape(k)}") for k in kws]) for g, kws in GROUPS.items()]


def group_of(name):
    up = str(name).upper()
    for group, pats in _PATTERNS:
        if any(p.search(up) for p in pats):
            return group
    return None


def is_grouped(name):
    return name in GROUPS or group_of(name) is not None


def parent_of(name):
    return group_of(name) or name


def apply_groups(frame, col="lender"):
    mapping = {n: parent_of(n) for n in frame[col].unique()}
    return frame.assign(**{col: frame[col].map(mapping)})