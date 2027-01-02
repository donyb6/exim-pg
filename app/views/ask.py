import streamlit as st

from ai import tools

st.title("Ask AI: tool test")
st.caption("Step 2 check: the tools run on their own, with no AI involved. Compare a few numbers with the dashboard.")

tests = {
    "Headline numbers, all years": lambda: tools.headline_numbers(),
    "Top 5 countries by approved amount since 2020": lambda: tools.rank_by("country", "approved_amount", 5, 2020),
    "Approved amount by year, split by program": lambda: tools.trend("approved_amount", "program"),
    "Biggest lender changes, FY2015 to FY2020": lambda: tools.compare_years("lender", "approved_amount", 2015, 2020, 3),
    "Profile of a lender (type a name)": lambda: tools.entity_profile("lender", st.session_state.get("ask_test_name", "Wells Fargo")),
}
st.text_input("Name for the profile test", value="Citibank", key="ask_test_name")
for label, fn in tests.items():
    with st.expander(label):
        st.json(fn())