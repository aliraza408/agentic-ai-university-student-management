"""Screens every role has: the assistant, policy search and the profile."""

import streamlit as st

import api_client as api
import session
from components import chat, ui


def assistant() -> None:
    chat.assistant()


@st.dialog("Policy passage", width="large")
def _passage(source: dict) -> None:
    st.markdown(f'**{source["title"]}** ({source["document_code"]}, version {source["version"]})')
    st.caption(f'{source["section"]} · page {source["page"]} · {source["filename"]}')
    st.text(source["text"])


def policy_search() -> None:
    ui.header("Tools", "Policy Search")
    with ui.card("policy"):
        with st.form("policy_form", border=False):
            question = st.text_input("Your question", placeholder="What is the minimum attendance requirement?",
                                     max_chars=500)
            asked = st.form_submit_button("Search policies", type="primary", icon=":material/search:")
        if asked:
            if len(question.strip()) < 3:
                st.warning("Type a question first.")
            else:
                with ui.guard(), st.spinner("Reading the policies…"):
                    st.session_state["policy_answer"] = api.post(
                        "/knowledge/query", {"question": question}, timeout=api.SLOW_TIMEOUT)
    answer = st.session_state.get("policy_answer")
    if not answer:
        return
    with ui.card("answer"):
        if answer["answered"]:
            st.markdown(answer["answer"])
        else:
            st.warning(answer["answer"])
        if answer["sources"]:
            st.caption("Sources: select one to read the passage")
            for number, source in enumerate(answer["sources"]):
                if st.button(f'{source["title"]} · {source["section"]} · page {source["page"]}',
                             key=f"source_{number}", icon=":material/description:"):
                    _passage(source)


def profile() -> None:
    ui.header("Account", "My Profile")
    with ui.guard():
        me = api.get("/auth/me")
        facts = [("Full name", me["full_name"]), ("Email", me["email"]),
                 ("Role", session.ROLE_LABELS[me["role"]])]
        if me["department_name"]:
            facts.append(("Department", me["department_name"]))
        if me["role"] == "student":
            student = api.get("/students/me")
            facts += [("Registration number", student["registration_number"]),
                      ("Admission year", student["admission_year"]),
                      ("Current semester", student["current_semester"])]
        with ui.card("profile"):
            left, right = st.columns(2)
            for number, (label, value) in enumerate(facts):
                column = left if number % 2 == 0 else right
                column.caption(label)
                column.markdown(f"**{value}**")
