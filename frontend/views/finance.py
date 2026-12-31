"""Fee screens, used by the finance officer and the admin."""

from datetime import date, timedelta

import streamlit as st

import api_client as api
from components import records, request_cards, ui


def _voucher_row(voucher: dict) -> dict:
    owed = float(voucher["outstanding_amount"])
    overdue = owed > 0 and date.fromisoformat(voucher["due_date"]) < date.today()
    values = {"Voucher": voucher["voucher_number"], "Total": ui.money(voucher["total_amount"]),
              "Paid": ui.money(voucher["paid_amount"]), "Owed": ui.money(owed),
              "Due": ui.day(voucher["due_date"]), "Status": "Overdue" if overdue else ui.words(voucher["status"])}
    if "registration_number" in voucher:
        values = {"Voucher": values.pop("Voucher"), "Student": voucher["registration_number"], **values}
    return values


def dashboard() -> None:
    ui.header("Finance", "Finance & Billing")
    with ui.guard():
        vouchers = api.get("/fee-vouchers")
        requests = api.get("/requests", status="pending")
        billed = sum(float(v["total_amount"]) for v in vouchers)
        paid = sum(float(v["paid_amount"]) for v in vouchers)
        overdue = [v for v in vouchers if _voucher_row(v)["Status"] == "Overdue"]
        ui.metrics(("🧾", "Billed", ui.money(billed), "", "", "plain", f"{len(vouchers)} vouchers"),
                   ("✅", "Collected", ui.money(paid), "", f"{paid * 100 / billed:.1f}%" if billed else "",
                    "good", "of billed"),
                   ("⏳", "Outstanding", ui.money(billed - paid), "", "", "warn", ""),
                   ("⚠️", "Overdue", ui.money(sum(float(v["outstanding_amount"]) for v in overdue)), "",
                    f"{len(overdue)} vouchers", "bad" if overdue else "good", ""))
        left, right = st.columns([2, 1])
        with left, ui.card("by_due"):
            st.markdown("**Outstanding by due date**")
            totals: dict[str, float] = {}
            for voucher in sorted(vouchers, key=lambda v: v["due_date"]):
                owed = float(voucher["outstanding_amount"])
                if owed:
                    label = ui.day(voucher["due_date"])
                    totals[label] = totals.get(label, 0) + owed
            if totals:
                records.bar_chart([{"Due date": k, "Owed": v} for k, v in totals.items()], "Due date", "Owed")
            else:
                st.caption("Nothing is owed.")
        with right, ui.card("queue"):
            st.markdown("**Installment requests waiting**")
            ui.rows([(f'{r["registration_number"]} · {r["voucher_number"]}', "Pending", "warn")
                     for r in requests if r["request_type"] == "fee_installment"], "No requests are waiting.")
        with ui.card("owing"):
            st.markdown("**Vouchers with a balance**")
            ui.table([_voucher_row(v) for v in vouchers if float(v["outstanding_amount"]) > 0],
                     "Every voucher is paid.")


@st.dialog("New fee voucher")
def _new_voucher() -> None:
    with ui.guard():
        students = api.get("/fee-students")
        semesters = api.get("/semesters")
        with st.form("voucher", border=False):
            student = st.selectbox("Student", students,
                                   format_func=lambda s: f'{s["registration_number"]} · {s["full_name"]}')
            semester = st.selectbox("Semester", semesters, index=len(semesters) - 1, format_func=lambda s: s["name"])
            amount = st.number_input("Amount (PKR)", min_value=1.0, value=85000.0, step=500.0, format="%.2f")
            due = st.date_input("Due date", value=date.today() + timedelta(days=30), min_value=date.today(),
                                format="DD/MM/YYYY")
            if st.form_submit_button("Create voucher", type="primary"):
                with ui.guard():
                    voucher = api.post(f'/students/{student["student_id"]}/fee-vouchers',
                                       {"semester_id": semester["id"], "total_amount": f"{amount:.2f}",
                                        "due_date": due.isoformat()})
                    ui.done(f'Voucher {voucher["voucher_number"]} created.')


@st.dialog("Fee voucher")
def _voucher(voucher: dict) -> None:
    st.markdown(f'#### {voucher["voucher_number"]} · {voucher.get("registration_number", "")}')
    left, middle, right = st.columns(3)
    left.metric("Total", ui.money(voucher["total_amount"]))
    middle.metric("Paid", ui.money(voucher["paid_amount"]))
    right.metric("Owed", ui.money(voucher["outstanding_amount"]))
    st.write(f'Due {ui.day(voucher["due_date"])} · {ui.words(voucher["status"])}')
    owed = float(voucher["outstanding_amount"])
    if owed <= 0:
        return
    st.divider()
    st.markdown("**Record a payment**")
    st.caption("A simulation: no money moves. Payments cannot be edited or deleted.")
    with st.form("payment", border=False):
        amount = st.number_input("Amount (PKR)", min_value=0.01, max_value=owed, value=owed, format="%.2f")
        method = st.selectbox("Method", ["bank_deposit", "electronic"], format_func=ui.words)
        reference = st.text_input("Bank reference number", max_chars=60)
        paid_on = st.date_input("Payment date", value=date.today(), max_value=date.today(), format="DD/MM/YYYY")
        checked = st.checkbox("I have verified this payment")
        if st.form_submit_button("Record payment", type="primary"):
            if not checked:
                st.error("Confirm that the payment has been verified.")
            else:
                with ui.guard():
                    api.post(f'/fee-vouchers/{voucher["voucher_number"]}/payments',
                             {"amount": f"{amount:.2f}", "payment_method": method,
                              "reference_number": reference.strip(), "payment_date": paid_on.isoformat()})
                    ui.done(f'Payment recorded on {voucher["voucher_number"]}.')


def vouchers() -> None:
    ui.header("Finance", "Fee Vouchers")
    with ui.guard():
        every = api.get("/fee-vouchers")
        with ui.card("vouchers"):
            left, right = st.columns([3, 1])
            with left:
                tab = st.segmented_control("Show", ["All", "Outstanding", "Overdue", "Paid"], default="All",
                                           label_visibility="collapsed") or "All"
            if right.button("New voucher", type="primary", icon=":material/add:", width="stretch"):
                _new_voucher()
            shown = [v for v in every
                     if tab == "All"
                     or (tab == "Outstanding" and float(v["outstanding_amount"]) > 0)
                     or _voucher_row(v)["Status"] == tab]
            table = [_voucher_row(v) for v in shown]
            keep = ui.search(table, "voucher_search", "Search voucher or registration…")
            picked = ui.table([table[i] for i in keep], "No vouchers here.", key="voucher_table")
            if picked is not None:
                _voucher(shown[keep[picked]])


def accounts() -> None:
    ui.header("Finance", "Student Fee Account")
    with ui.guard():
        students = api.get("/fee-students")
        student = st.selectbox("Student", students, index=None, placeholder="Choose a student",
                               format_func=lambda s: f'{s["registration_number"]} · {s["full_name"]}')
        if not student:
            return
        owned = api.get(f'/students/{student["student_id"]}/fees')
        payments = api.get(f'/students/{student["student_id"]}/payments')
        with ui.card("account"):
            st.markdown("**Vouchers**: select one to record a payment")
            picked = ui.table([_voucher_row(v) for v in owned], "No vouchers.", key="account_vouchers")
            if picked is not None:
                _voucher({**owned[picked], "registration_number": student["registration_number"]})
        with ui.card("history"):
            st.markdown("**Payment history**")
            ui.table([{"Reference": p["reference_number"], "Voucher": p["voucher_number"],
                       "Amount": ui.money(p["amount"]), "Method": ui.words(p["payment_method"]),
                       "Date": ui.day(p["payment_date"])} for p in payments], "No payments yet.")


def installments() -> None:
    request_cards.review_screen("Requests", "Installment Requests", "fee_installment")
