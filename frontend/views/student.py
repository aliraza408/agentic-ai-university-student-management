"""Student screens."""

import streamlit as st

import api_client as api
import session
from components import records, request_cards, ui


def dashboard() -> None:
    ui.header("Student", f'Hello, {session.current()["full_name"].split()[0]}')
    with ui.guard():
        gpa = api.get("/students/me/gpa")
        attendance = api.get("/students/me/attendance")
        vouchers = api.get("/students/me/fees")
        requests = api.get("/requests")
        held = sum(a["held"] for a in attendance)
        attended = sum(a["attended"] for a in attendance)
        low = [a for a in attendance if a["meets_minimum"] is False]
        owed = sum(float(v["outstanding_amount"]) for v in vouchers)
        pending = sum(r["status"] == "pending" for r in requests)
        ui.metrics(
            ("🎓", "CGPA", gpa["cgpa"] or "—", "", f'{gpa["credit_hours"]} credit hours', "info", ""),
            ("📅", "Attendance", f"{attended * 100 / held:.1f}%" if held else "—", "",
             f"{len(low)} below minimum" if low else "All courses met", "bad" if low else "good", ""),
            ("💳", "Fee balance", ui.money(owed), "", "Due" if owed else "Paid up", "warn" if owed else "good", ""),
            ("📝", "Requests", pending, "pending", "", "plain", f"{len(requests)} sent in total"))
        left, right = st.columns([2, 1])
        with left, ui.card("gpa"):
            st.markdown("**GPA by semester**")
            if gpa["semesters"]:
                records.bar_chart([{"Semester": s["semester"], "GPA": float(s["gpa"])} for s in gpa["semesters"]],
                                  "Semester", "GPA", domain=[0, 4])
            else:
                st.caption("No graded semester yet.")
        with right, ui.card("standing"):
            st.markdown("**Attendance by course**")
            ui.rows([(f'{a["course_code"]} {a["course_name"]}', f'{float(a["percentage"]):.0f}%',
                      "good" if a["meets_minimum"] else "bad")
                     for a in attendance if a["percentage"] is not None], "No classes marked yet.")
        with ui.card("recent"):
            st.markdown("**Recent requests**")
            ui.table([request_cards.row(r, with_student=False) for r in requests[:5]], "You have sent no requests.")


def results() -> None:
    ui.header("Studies", "Results & GPA")
    with ui.guard():
        gpa = api.get("/students/me/gpa")
        rows = records.result_rows(api.get("/students/me/results"))
        latest = gpa["semesters"][-1] if gpa["semesters"] else None
        ui.metrics(("🎓", "CGPA", gpa["cgpa"] or "—", "", "", "info", ""),
                   ("📈", "Latest GPA", latest["gpa"] if latest else "—", "", "", "info",
                    latest["semester"] if latest else ""),
                   ("📚", "Credit hours", gpa["credit_hours"], "counted", "", "plain", ""))
        with ui.card("results"):
            names = list(dict.fromkeys(r["Semester"] for r in rows))
            tab = st.segmented_control("Semester", ["All", *names], default="All",
                                       label_visibility="collapsed") or "All"
            ui.table([r for r in rows if tab in ("All", r["Semester"])], "No results yet.")


@st.dialog("Prerequisite check", width="large")
def _prerequisites(code: str) -> None:
    with ui.guard():
        check = api.get(f"/students/me/prerequisites/{code}")
        st.markdown(f'#### {check["course_code"]} · {check["course_name"]}')
        ui.table([{"Prerequisite": f'{p["course_code"]} {p["course_name"]}',
                   "Result": "Met" if p["passed"] else "Fail"} for p in check["required"]],
                 "This course has no prerequisite.")
        if check["enrollment"] in ("registered", "completed"):
            st.info(f'You are already {check["enrollment"]} in this course.')
        elif check["approved_exception"]:
            st.success("An exception has been approved for you.")
        elif check["met"]:
            st.success("You meet the prerequisites.")
        else:
            st.warning("You do not meet the prerequisites. You may ask the department for an exception.")
            with st.form("exception", border=False):
                reason = st.text_area("Reason", max_chars=1000)
                if st.form_submit_button("Request exception", type="primary"):
                    with ui.guard():
                        api.post("/requests/prerequisite-exception", {"course_code": code, "reason": reason})
                        ui.done("Your exception request was sent to the head of department.")


def courses() -> None:
    ui.header("Studies", "Courses & Prerequisites")
    with ui.guard():
        results = api.get("/students/me/results")
        me = api.get("/auth/me")
        with ui.card("registered"):
            st.markdown("**Registered courses**")
            ui.table([{"Course": r["course_code"], "Name": r["course_name"], "Credits": r["credit_hours"],
                       "Semester": r["semester"]} for r in results if r["enrollment_status"] == "registered"],
                     "You are not registered in any course.")
        catalogue = api.get("/courses", department_id=me["department_id"])
        with ui.card("catalogue"):
            st.markdown("**Department courses**: select one to check its prerequisites")
            picked = ui.table([{"Course": c["course_code"], "Name": c["course_name"], "Credits": c["credit_hours"],
                                "Semester no.": c["semester_number"],
                                "Prerequisites": ", ".join(c["prerequisites"]) or "None"} for c in catalogue],
                              key="catalogue_table")
            if picked is not None:
                _prerequisites(catalogue[picked]["course_code"])


@st.dialog("Request attendance correction")
def _correct(entry: dict) -> None:
    st.markdown(f'**{entry["course_code"]}** · {ui.day(entry["attendance_date"])} · marked **{entry["status"]}**')
    if entry["correction_pending"]:
        st.info("A correction for this class is already waiting for review.")
        return
    with st.form("correction", border=False):
        wanted = st.selectbox("It should be", [s for s in ("present", "excused") if s != entry["status"]],
                              format_func=ui.words)
        reason = st.text_area("Reason", max_chars=1000)
        if st.form_submit_button("Submit request", type="primary"):
            with ui.guard():
                api.post("/requests/attendance-correction",
                         {"course_code": entry["course_code"], "date": entry["attendance_date"],
                          "requested_status": wanted, "reason": reason})
                ui.done("Your correction request was sent for review.")


def attendance() -> None:
    ui.header("Studies", "Attendance")
    with ui.guard():
        summary = api.get("/students/me/attendance")
        with ui.card("summary"):
            st.markdown("**By course**")
            ui.table(records.attendance_rows(summary), "No classes marked yet.")
        with ui.card("classes"):
            st.markdown("**Class by class**: select an absence to ask for a correction")
            code = st.selectbox("Course", ["All courses", *[a["course_code"] for a in summary]],
                                label_visibility="collapsed")
            classes = api.get("/students/me/attendance/classes",
                              course_code=None if code == "All courses" else code)
            picked = ui.table(records.class_rows(classes), "No classes marked yet.", key="my_classes")
            if picked is not None:
                if classes[picked]["status"] == "present":
                    st.toast("That class is already marked present.")
                else:
                    _correct(classes[picked])


@st.dialog("Fee voucher")
def _voucher(voucher: dict) -> None:
    st.markdown(f'#### {voucher["voucher_number"]}')
    left, middle, right = st.columns(3)
    left.metric("Total", ui.money(voucher["total_amount"]))
    middle.metric("Paid", ui.money(voucher["paid_amount"]))
    right.metric("Owed", ui.money(voucher["outstanding_amount"]))
    st.write(f'Due {ui.day(voucher["due_date"])} · {ui.words(voucher["status"])}')
    if float(voucher["outstanding_amount"]) <= 0:
        return
    st.divider()
    st.markdown("**Ask to pay in installments**")
    with st.form("installments", border=False):
        count = st.segmented_control("Number of installments", [2, 3], default=2)
        reason = st.text_area("Reason", max_chars=1000)
        st.caption("Equal parts, a month apart, starting on the due date.")
        if st.form_submit_button("Submit request", type="primary"):
            with ui.guard():
                api.post("/requests/fee-installment",
                         {"voucher_number": voucher["voucher_number"], "count": count, "reason": reason})
                ui.done("Your installment request was sent to the Finance Office.")


def fees() -> None:
    ui.header("Services", "Fees & Payments")
    with ui.guard():
        vouchers = api.get("/students/me/fees")
        payments = api.get("/students/me/payments")
        billed = sum(float(v["total_amount"]) for v in vouchers)
        owed = sum(float(v["outstanding_amount"]) for v in vouchers)
        ui.metrics(("🧾", "Billed", ui.money(billed), "", "", "plain", f"{len(vouchers)} vouchers"),
                   ("✅", "Paid", ui.money(billed - owed), "", "", "good", f"{len(payments)} payments"),
                   ("⏳", "Outstanding", ui.money(owed), "", "Due" if owed else "Paid up",
                    "warn" if owed else "good", ""))
        with ui.card("fees"):
            tab = st.segmented_control("View", ["Vouchers", "Payments"], default="Vouchers",
                                       label_visibility="collapsed") or "Vouchers"
            if tab == "Vouchers":
                picked = ui.table([{"Voucher": v["voucher_number"], "Total": ui.money(v["total_amount"]),
                                    "Paid": ui.money(v["paid_amount"]), "Owed": ui.money(v["outstanding_amount"]),
                                    "Due": ui.day(v["due_date"]), "Status": ui.words(v["status"])}
                                   for v in vouchers], "No vouchers.", key="my_vouchers")
                if picked is not None:
                    _voucher(vouchers[picked])
            else:
                ui.table([{"Reference": p["reference_number"], "Voucher": p["voucher_number"],
                           "Amount": ui.money(p["amount"]), "Method": ui.words(p["payment_method"]),
                           "Date": ui.day(p["payment_date"])} for p in payments], "No payments yet.")


def requests() -> None:
    ui.header("Services", "My Requests")
    with ui.guard():
        mine = api.get("/requests")
        with ui.card("mine"):
            tab = st.segmented_control("Status", ["All", "Pending", "Approved", "Rejected"], default="All",
                                       label_visibility="collapsed") or "All"
            shown = [r for r in mine if tab == "All" or r["status"] == tab.lower()]
            picked = ui.table([request_cards.row(r, with_student=False) for r in shown],
                              "No requests here.", key="my_requests")
            if picked is not None:
                request_cards.show(shown[picked])
