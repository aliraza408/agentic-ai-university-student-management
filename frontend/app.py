"""University portal. Run from the project root:  streamlit run frontend/app.py"""

from html import escape

import streamlit as st

import session
from api_client import ApiError
from components import menu, theme
from components.ui import words

st.set_page_config(page_title="University Portal", page_icon="🎓", layout="wide",
                   initial_sidebar_state="expanded")

FEATURES = (
    ("💬", "Ask the assistant", "Results, attendance, fees and university policy in one chat."),
    ("📊", "Follow your progress", "GPA, CGPA and attendance worked out from official records."),
    ("✅", "Send and review requests", "Corrections and installments, approved by the right person."))


def login() -> None:
    theme.apply_login()
    with st.container(key="loginbox"):
        form_side, hero_side = st.columns([1, 1.05], vertical_alignment="center")
        with form_side, st.container(key="loginform"):
            st.html('<h1>Welcome back to<br>University Portal</h1>')
            if notice := st.session_state.pop("login_notice", None):
                st.info(notice)
            with st.form("login"):
                email = st.text_input("Email address", placeholder="you@university.test")
                password = st.text_input("Password", type="password", placeholder="Enter your password")
                submitted = st.form_submit_button("Sign in  ↗", width="stretch")
            if submitted:
                if not email.strip() or not password:
                    st.error("Enter your email address and password.")
                else:
                    try:
                        with st.spinner("Signing in…"):
                            session.sign_in(email, password)
                        st.rerun()
                    except ApiError as error:
                        st.error(str(error))
            st.html('<div class="help">Forgot your password or need an account? '
                    'Contact the university administrator.</div>')
        with hero_side:
            points = "".join(f'<div class="feature"><span class="ico">{icon}</span><div><b>{title}</b>'
                             f'<p>{text}</p></div></div>' for icon, title, text in FEATURES)
            st.html('<div class="hero"><div class="logo">🎓 University Portal</div><h2>WELCOME BACK.</h2>'
                    f'<p>Pick up where you left off with your studies and university services.</p>{points}</div>')


def workspace(user: dict) -> None:
    theme.apply()
    sections = menu.sections(user["role"])
    pages = {section: [st.Page(page.view, title=page.title, icon=page.icon, url_path=page.path,
                               default=page.path == "dashboard") for page in items]
             for section, items in sections.items()}
    chosen = st.navigation(pages, position="hidden")
    with st.sidebar:
        st.html('<div class="brand"><b>🎓</b>University Portal</div>')
        for section, items in pages.items():
            if section:
                st.html(f'<div class="group">{section}</div>')
            for page in items:
                st.page_link(page)
        with st.container(key="userbox"):
            st.html(f'<div class="usercard"><div class="n">{escape(user["full_name"])}</div>'
                    f'<div class="r">{escape(session.ROLE_LABELS.get(user["role"], words(user["role"])))}</div></div>')
            st.button("Logout", icon=":material/logout:", key="logout", on_click=session.sign_out, width="stretch")
    chosen.run()


if user := session.current():
    workspace(user)
else:
    login()
