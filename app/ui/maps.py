import math

import numpy as np
import plotly.express as px
import pycountry
import streamlit as st

NAME_FIXES = {
    "Korea, South": "South Korea",
    "Korea, North": "North Korea",
    "Russia": "Russian Federation",
    "Vietnam": "Viet Nam",
    "Turkey": "Türkiye",
    "Czech Republic": "Czechia",
    "Congo, Democratic Republic of": "Congo, The Democratic Republic of the",
    "Congo, Republic of": "Congo",
    "Ivory Coast": "Côte d'Ivoire",
    "Cote d'Ivoire": "Côte d'Ivoire",
    "Laos": "Lao People's Democratic Republic",
    "Bolivia": "Bolivia, Plurinational State of",
    "Venezuela": "Venezuela, Bolivarian Republic of",
    "Tanzania": "Tanzania, United Republic of",
    "Syria": "Syrian Arab Republic",
    "Moldova": "Moldova, Republic of",
    "Brunei": "Brunei Darussalam",
    "Iran": "Iran, Islamic Republic of",
    "Burma": "Myanmar",
    "Macedonia": "North Macedonia",
    "Cape Verde": "Cabo Verde",
    "East Timor": "Timor-Leste",
    "Swaziland": "Eswatini",
    "Gambia, The": "Gambia",
    "Bahamas, The": "Bahamas",
    "Taiwan": "Taiwan, Province of China",
}


@st.cache_data(show_spinner=False)
def to_iso3(name):
    name = NAME_FIXES.get(name, name)
    try:
        return pycountry.countries.lookup(name).alpha_3
    except LookupError:
        return None


def _fmt(v, money=True):
    prefix = "$" if money else ""
    for div, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if v >= div:
            return f"{prefix}{v / div:g}{suffix}"
    return f"{prefix}{v:g}"


def world_map(df, name_col, value_col, label, money=True, height=460, key=None):
    d = df[df[value_col] > 0].copy()
    d["iso3"] = d[name_col].map(to_iso3)
    missing = d.loc[d["iso3"].isna(), name_col].tolist()
    d = d.dropna(subset=["iso3"])
    if d.empty:
        st.info("No countries to show on the map.")
        return missing
    d["scale"] = np.log10(d[value_col])
    ticks = list(range(math.floor(d["scale"].min()), math.ceil(d["scale"].max()) + 1))
    fig = px.choropleth(
        d,
        locations="iso3",
        color="scale",
        hover_name=name_col,
        custom_data=[value_col],
        color_continuous_scale="Plasma",
    )
    unit = "$" if money else ""
    fig.update_traces(hovertemplate="<b>%{hovertext}</b><br>" + label + ": " + unit + "%{customdata[0]:,.0f}<extra></extra>")
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        coloraxis_colorbar=dict(title="", tickvals=ticks, ticktext=[_fmt(10 ** t, money) for t in ticks], len=0.7),
        geo=dict(
            bgcolor="rgba(0,0,0,0)",
            showframe=False,
            showcoastlines=False,
            showlakes=False,
            showocean=False,
            showcountries=True,
            countrycolor="rgba(128,128,128,0.35)",
            landcolor="rgba(128,128,128,0.15)",
            projection_type="natural earth",
        ),
    )
    with st.container(border=True):
        st.markdown(f"**{label} by country**")
        st.plotly_chart(fig, key=key, width="stretch", config={"displaylogo": False})
    return missing


US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY",
    "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH",
    "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
}


def us_map(df, code_col, name_col, value_col, label, money=True, height=420, key=None):
    d = df[(df[value_col] > 0) & df[code_col].isin(US_STATES)].copy()
    if d.empty:
        st.info("No US states to show on the map.")
        return
    d["scale"] = np.log10(d[value_col])
    ticks = list(range(math.floor(d["scale"].min()), math.ceil(d["scale"].max()) + 1))
    fig = px.choropleth(
        d,
        locations=code_col,
        locationmode="USA-states",
        scope="usa",
        color="scale",
        hover_name=name_col,
        custom_data=[value_col],
        color_continuous_scale="Plasma",
    )
    unit = "$" if money else ""
    fig.update_traces(hovertemplate="<b>%{hovertext}</b><br>" + label + ": " + unit + "%{customdata[0]:,.0f}<extra></extra>")
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        coloraxis_colorbar=dict(title="", tickvals=ticks, ticktext=[_fmt(10 ** t, money) for t in ticks], len=0.7),
        geo=dict(
            bgcolor="rgba(0,0,0,0)",
            showlakes=False,
            landcolor="rgba(128,128,128,0.15)",
            subunitcolor="rgba(128,128,128,0.35)",
        ),
    )
    with st.container(border=True):
        st.markdown(f"**{label} by exporter state**")
        st.plotly_chart(fig, key=key, width="stretch", config={"displaylogo": False})