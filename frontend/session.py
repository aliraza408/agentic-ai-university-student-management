"""The signed-in user. Only the token and what /auth/me says about it are kept."""

import streamlit as st

import api_client as api

ROLE_LABELS = {"student": "Student", "teacher": "Teacher", "hod": "Head of Department",
               "finance_officer": "Finance Officer", "admin": "Administrator"}


def current() -> dict | None:
    return st.session_state.get("user")


def sign_in(email: str, password: str) -> None:
    token = api.post("/auth/login", {"email": email.strip(), "password": password})["access_token"]
    st.session_state.clear()
    st.session_state["token"] = token
    st.session_state["user"] = api.get("/auth/me")


def sign_out() -> None:
    st.session_state.clear()
