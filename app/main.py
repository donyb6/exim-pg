from pathlib import Path

import streamlit as st

BASE = Path(__file__).resolve().parent

st.set_page_config(
    page_title="EXIM Bank Dashboard",
    page_icon=":material/account_balance:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

pages = [
    st.Page(BASE / "views" / "overview.py", title="Overview", icon=":material/dashboard:", default=True),
    st.Page(BASE / "views" / "programs.py", title="Programs & Decisions", icon=":material/account_tree:"),
    st.Page(BASE / "views" / "markets.py", title="Markets", icon=":material/public:"),
    st.Page(BASE / "views" / "exporters.py", title="Exporters & Industries", icon=":material/factory:"),
    st.Page(BASE / "views" / "lenders.py", title="Lenders & Borrowers", icon=":material/business:"),
    st.Page(BASE / "views" / "exposure.py", title="Exposure", icon=":material/monitoring:"),
]

nav = st.navigation(pages, position="top")
with st.container(horizontal=True, horizontal_alignment="right"):
    st.toggle(
        "Detailed analysis",
        key="detailed",
        help="Off: the essentials. On: extra charts and deeper breakdowns on every tab.",
    )
nav.run()