"""Every screen of every role renders against a running API.

Needs a backend with the sample data:  API_BASE_URL=... TEST_PASSWORD=... pytest tests
"""

import os
import sys
from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

FRONTEND = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, FRONTEND)
BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")
PASSWORD = os.environ.get("TEST_PASSWORD")
pytestmark = pytest.mark.skipif(not PASSWORD, reason="TEST_PASSWORD is not set")

ACCOUNTS = {"student": "student01", "teacher": "teacher1", "hod": "hod.cs",
            "finance_officer": "finance", "admin": "admin"}


def signed_in(role: str) -> tuple[str, dict]:
    body = {"email": f"{ACCOUNTS[role]}@university.test", "password": PASSWORD}
    token = httpx.post(f"{BASE_URL}/auth/login", json=body, timeout=30).json()["access_token"]
    user = httpx.get(f"{BASE_URL}/auth/me", headers={"Authorization": f"Bearer {token}"}, timeout=30).json()
    return token, user


def run(role: str, code: str) -> AppTest:
    token, user = signed_in(role)
    app = AppTest.from_string(f"import sys\nsys.path.insert(0, {FRONTEND!r})\n{code}", default_timeout=60)
    app.session_state["token"], app.session_state["user"] = token, user
    return app.run()


def screens():
    from components import menu
    return [(role, screen.path) for role in ACCOUNTS
            for items in menu.sections(role).values() for screen in items]


@pytest.mark.parametrize("role, path", screens())
def test_screen_renders(role, path):
    app = run(role, "from components import menu\n"
                    f"next(s for items in menu.sections({role!r}).values() for s in items"
                    f" if s.path == {path!r}).view()")
    assert not app.exception, app.exception[0].message
    assert not app.error, app.error[0].value


@pytest.mark.parametrize("role", ACCOUNTS)
def test_sidebar_shows_name_role_and_logout(role):
    token, user = signed_in(role)
    app = AppTest.from_file(f"{FRONTEND}/app.py", default_timeout=60)
    app.session_state["token"], app.session_state["user"] = token, user
    app.run()
    assert not app.exception, app.exception[0].message
    assert [button.label for button in app.sidebar.button] == ["Logout"]
    app.sidebar.button[0].click().run()
    assert app.text_input[0].label == "Email address"


def test_sign_in():
    app = AppTest.from_file(f"{FRONTEND}/app.py", default_timeout=60).run()
    app.text_input[0].input("admin@university.test")
    app.text_input[1].input("wrong-password")
    app.button[0].click().run()
    assert app.error[0].value == "Incorrect email or password"
    app.text_input[1].input(PASSWORD)
    app.button[0].click().run()
    assert app.session_state["user"]["role"] == "admin"


POPUPS = [
    ("student", "from views import student\nstudent._prerequisites('CS101')"),
    ("student", "import api_client as api\nfrom views import student\n"
                "student._voucher(api.get('/students/me/fees')[-1])"),
    ("student", "import api_client as api\nfrom views import student\n"
                "student._correct(api.get('/students/me/attendance/classes')[0])"),
    ("admin", "import api_client as api\nfrom components import request_cards\n"
                "request_cards.review(api.get('/requests')[0])"),
    ("hod", "from components import records\nrecords.record_popup(1, 'Student')"),
    ("finance_officer", "from views import finance\nfinance._new_voucher()"),
    ("finance_officer", "import api_client as api\nfrom views import finance\n"
                        "finance._voucher(api.get('/fee-vouchers?outstanding_only=true')[0])"),
    ("admin", "from views import admin\nadmin._add_user('student')"),
    ("admin", "import api_client as api\nfrom views import admin\n"
              "admin._user(api.get('/users', role='student')[0])"),
    ("admin", "from views import admin\nadmin._rebuild()"),
]


@pytest.mark.parametrize("role, code", POPUPS)
def test_popup_renders(role, code):
    app = run(role, code)
    assert not app.exception, app.exception[0].message
    assert not app.error, app.error[0].value
