import streamlit as st
from google import genai


@st.cache_resource
def get_client():
    return genai.Client(api_key=st.secrets["GEMINI_API_KEY"])


def model_name():
    return st.secrets["GEMINI_MODEL"]


def ask(prompt):
    response = get_client().models.generate_content(model=model_name(), contents=prompt)
    return response.text