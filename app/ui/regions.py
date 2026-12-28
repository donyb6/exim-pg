import country_converter as coco
import streamlit as st


@st.cache_data(show_spinner=False)
def region_map(names, level):
    target = "continent" if level == "Continent" else "UNregion"
    found = coco.convert(names=list(names), to=target, not_found="Other")
    if isinstance(found, str):
        found = [found]
    return {n: (f[0] if isinstance(f, list) else f) for n, f in zip(names, found)}