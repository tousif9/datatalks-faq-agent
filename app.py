"""Streamlit chat UI for the FAQ agent.

    uv run streamlit run app.py
"""

import os

import streamlit as st
from dotenv import load_dotenv

from faq_agent import build
from faq_agent.logs import log_run

load_dotenv()


def load_secret_key():
    """On Streamlit Community Cloud the API key comes from the app's secrets."""
    try:
        if "GOOGLE_API_KEY" in st.secrets:
            os.environ["GOOGLE_API_KEY"] = st.secrets["GOOGLE_API_KEY"]
    except FileNotFoundError:
        pass  # running locally with a .env file


load_secret_key()

st.set_page_config(page_title="DataTalksClub FAQ Assistant", page_icon="🎓")


@st.cache_resource(show_spinner="Downloading the FAQ and building the index...")
def get_agent():
    agent, _, courses = build()
    return agent, courses


agent, courses = get_agent()

st.title("🎓 DataTalksClub FAQ Assistant")
st.caption(
    "Ask about the DataTalksClub Zoomcamps. Answers come from the "
    "[community FAQ](https://github.com/DataTalksClub/faq) and link to their sources."
)

with st.sidebar:
    course = st.selectbox("Course", ["Any course"] + courses)
    if st.button("New conversation"):
        st.session_state.messages = []
        st.session_state.history = []

st.session_state.setdefault("messages", [])
st.session_state.setdefault("history", [])

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if question := st.chat_input("e.g. How do I fix Docker permission denied?"):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    prompt = question if course == "Any course" else f"[Course: {course}] {question}"

    with st.chat_message("assistant"):
        with st.spinner("Searching the FAQ..."):
            result = agent.run_sync(prompt, message_history=st.session_state.history)
        st.markdown(result.output)

    st.session_state.history = result.all_messages()
    st.session_state.messages.append({"role": "assistant", "content": result.output})
    log_run(agent, result, source="streamlit")
