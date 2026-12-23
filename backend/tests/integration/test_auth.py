"""Sign-in, tokens and account management."""

from datetime import timedelta

import jwt

from app.core.security import create_access_token
from app.db import models as m


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_login_returns_the_signed_in_user(api):
    me = api.client.get("/auth/me", headers=api.login("student01"))
    assert me.status_code == 200
    assert (me.json()["email"], me.json()["role"]) == ("student01@university.test", "student")


def test_wrong_password_and_unknown_email_look_the_same(api):
    wrong = api.client.post("/auth/login", json={"email": "student01@university.test", "password": "nope"})
    unknown = api.client.post("/auth/login", json={"email": "ghost@university.test", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_missing_token_is_refused(api):
    assert api.client.get("/auth/me").status_code == 401


def test_expired_token_is_refused(api):
    user = api.find(m.User, email="student01@university.test")
    token = create_access_token(user.id, lifetime=timedelta(seconds=-1))
    assert api.client.get("/auth/me", headers=bearer(token)).status_code == 401


def test_token_signed_with_another_key_is_refused(api):
    token = jwt.encode({"sub": "1", "exp": 9999999999}, "x" * 40, algorithm="HS256")
    assert api.client.get("/auth/me", headers=bearer(token)).status_code == 401


def test_admin_creates_an_account_and_it_is_audited(api):
    admin = api.login("admin")
    body = {"full_name": "New Officer", "email": "new@university.test", "password": "long-enough",
            "role": "finance_officer"}
    created = api.client.post("/users", json=body, headers=admin)
    assert created.status_code == 201
    assert "password" not in created.text
    assert api.find(m.AuditLog, action="user_created").entity_id == created.json()["id"]
    assert api.client.post("/users", json=body, headers=admin).status_code == 409


def test_new_student_needs_a_student_profile(api):
    body = {"full_name": "No Profile", "email": "np@university.test", "password": "long-enough",
            "role": "student"}
    assert api.client.post("/users", json=body, headers=api.login("admin")).status_code == 422


def test_deactivated_user_loses_access_at_once(api):
    student = api.login("student01")
    user_id = api.client.get("/auth/me", headers=student).json()["id"]
    response = api.client.patch(f"/users/{user_id}", json={"is_active": False}, headers=api.login("admin"))
    assert response.status_code == 200
    assert api.client.get("/auth/me", headers=student).status_code == 401
    again = api.client.post("/auth/login", json={"email": "student01@university.test",
                                                 "password": "test-password"})
    assert again.status_code == 401
