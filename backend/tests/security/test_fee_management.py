"""Who may issue vouchers and record payments, and the rules they must follow."""

from datetime import date, timedelta

import pytest

from app.db import models as m

LATER = (date.today() + timedelta(days=30)).isoformat()
TODAY = date.today().isoformat()


def _student(api, number):
    user = api.find(m.User, email=f"student{number:02d}@university.test")
    return api.find(m.Student, user_id=user.id)


def _new_voucher(api, account="finance", **changes):
    student = _student(api, 1)
    semester = api.db.query(m.Semester).order_by(m.Semester.start_date.desc()).first()
    body = {"semester_id": semester.id, "total_amount": "10000.00", "due_date": LATER} | changes
    return api.client.post(f"/students/{student.id}/fee-vouchers", json=body, headers=api.login(account))


def _pay(api, number, account="finance", **changes):
    body = {"amount": "4000.00", "payment_method": "bank_deposit", "reference_number": "BANK-0001",
            "payment_date": TODAY} | changes
    return api.client.post(f"/fee-vouchers/{number}/payments", json=body, headers=api.login(account))


@pytest.mark.parametrize("account", ["student01", "teacher1", "hod.cs"])
def test_only_finance_and_admin_issue_vouchers_and_records_payments(api, account):
    assert _new_voucher(api, account).status_code == 403
    assert _pay(api, "FV-1-001", account).status_code == 403


@pytest.mark.parametrize("account, expected", [
    ("finance", 200), ("admin", 200), ("student01", 403), ("teacher1", 403), ("hod.cs", 403)])
def test_who_may_list_all_vouchers(api, account, expected):
    assert api.client.get("/fee-vouchers", headers=api.login(account)).status_code == expected


def test_admin_manages_fees_under_their_own_name(api):
    number = _new_voucher(api, "admin").json()["voucher_number"]
    assert _pay(api, number, "admin").status_code == 201
    admin = api.find(m.User, email="admin@university.test").id
    assert api.db.query(m.AuditLog).filter_by(action="payment_recorded", actor_id=admin).count() == 1


def test_part_then_full_payment_updates_the_voucher(api):
    number = _new_voucher(api).json()["voucher_number"]
    assert _pay(api, number).status_code == 201
    assert api.find(m.FeeVoucher, voucher_number=number).status == "partially_paid"
    assert _pay(api, number, amount="6000.00", reference_number="BANK-0002").status_code == 201
    assert api.find(m.FeeVoucher, voucher_number=number).status == "paid"
    listed = api.client.get("/fee-vouchers?outstanding_only=true", headers=api.login("finance")).json()
    assert number not in {row["voucher_number"] for row in listed}
    assert api.db.query(m.AuditLog).filter_by(action="payment_recorded").count() == 2


def test_payment_rules(api):
    number = _new_voucher(api).json()["voucher_number"]
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert _pay(api, number, amount="10000.01").status_code == 422
    assert _pay(api, number, amount="0").status_code == 422
    assert _pay(api, number, payment_date=tomorrow).status_code == 422
    assert _pay(api, "FV-0-000").status_code == 404
    assert _pay(api, number).status_code == 201
    assert _pay(api, number).status_code == 409  # the same bank reference again


def test_voucher_rules(api):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    assert _new_voucher(api, due_date=yesterday).status_code == 422
    assert _new_voucher(api, total_amount="-5").status_code == 422
    assert _new_voucher(api, semester_id=999999).status_code == 404
    first, second = _new_voucher(api).json(), _new_voucher(api).json()
    assert first["voucher_number"] != second["voucher_number"]


def test_installments_cannot_be_approved_after_the_balance_changed(api):
    request = api.find(m.Request, request_type="fee_installment", status="pending")
    number = api.find(m.FeeVoucher, id=request.voucher_id).voucher_number
    assert _pay(api, number, amount="1000.00").status_code == 201
    decision = api.client.post(f"/requests/{request.id}/decision", json={"decision": "approved"},
                               headers=api.login("finance"))
    assert decision.status_code == 422 and "amount owed" in decision.json()["detail"]


@pytest.mark.parametrize("account, expected", [
    ("finance", 200), ("admin", 200), ("student01", 403), ("teacher1", 403), ("hod.cs", 403)])
def test_who_may_list_students_for_vouchers(api, account, expected):
    response = api.client.get("/fee-students", headers=api.login(account))
    assert response.status_code == expected
    if expected == 200:
        assert len(response.json()) == 30
