import tomllib
from functools import lru_cache
from pathlib import Path

import streamlit as st

CONFIG = Path(__file__).resolve().parents[2] / ".streamlit" / "config.toml"
FALLBACK = ["#7c3aed", "#a78bfa", "#2563eb", "#06b6d4", "#14b8a6", "#f59e0b", "#ec4899", "#84cc16", "#f97316", "#64748b"]
TEXT = {"light": "#334155", "dark": "#e2e8f0"}
GRID = {"light": "#e2e8f0", "dark": "#334155"}
BG = {"light": "#ffffff", "dark": "#0e1117"}

@lru_cache
def _config():
    with open(CONFIG, "rb") as f:
        return tomllib.load(f)
    
def theme_type():
    try:
        return st.context.theme.type or "light"
    except Exception:
        return "light"
    
def get_palette():
    mode = theme_type()
    cfg = _config().get("theme", {})
    colors = cfg.get(mode, {}).get("chartCategoricalColors") or cfg.get("chartCategoricalColors") or FALLBACK
    return {
        "colors": colors,
        "text": TEXT[mode],
        "grid": GRID[mode],
        "bg": BG[mode],
    }