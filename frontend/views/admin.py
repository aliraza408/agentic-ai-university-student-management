"""Administrator screens."""

import altair as alt
import pandas as pd
import streamlit as st

import api_client as api
import session
from components import attendance as sheets
from components import records, request_cards, theme, ui
from views import hod

TITLES = {"student": "Students", "teacher": "Teachers", "hod": "Heads of Department",
          "finance_officer": "Finance Officers", "admin": "Admins"}


def dashboard() -> None:
    ui.header("Administration", "University Overview")
    with ui.guard():
        totals = api.get("/admin/dashboard")
        users = {row["role"]: row for row in totals["users"]}
        fees, pending = totals["fees"], totals["pending_requests"]
        ui.metrics(("🎓", "Students", users["student"]["total"], "", f'{users["student"]["active"]} active', "good", ""),
                   ("👩‍🏫", "Teachers", users["teacher"]["total"], "", "", "plain",
                    f'{totals["departments"]} departments'),
                   ("📚", "Courses", totals["courses"], "", "", "plain", ""),
                   ("⏳", "Requests", sum(pending.values()), "pending", "", "warn", ""),
                   ("💳", "Outstanding", ui.money(fees["outstanding"]), "",
                    ui.money(fees["overdue"]) + " overdue", "bad" if float(fees["overdue"]) else "good", ""))
        left, right = st.columns([2, 1])
        with left, ui.card("departments"):
            st.markdown("**Students by department**")
            records.bar_chart([{"Department": d["department"], "Students": d["students"]}
                               for d in totals["students_by_department"]], "Department", "Students")
        with right, ui.card("pending"):
            st.markdown("**Pending requests**")
            ui.rows([(request_cards.TYPES[kind], str(number), "warn" if number else "plain")
                     for kind, number in pending.items()], "None")
        left, right = st.columns([1, 2])
        with left, ui.card("collection"):
            st.markdown("**Fee collection**")
            frame = pd.DataFrame([{"Part": "Paid", "PKR": float(fees["paid"])},
                                  {"Part": "Outstanding", "PKR": float(fees["outstanding"])}])
            st.altair_chart(alt.Chart(frame).mark_arc(innerRadius=55).encode(
                theta="PKR:Q", tooltip=["Part", "PKR"],
                color=alt.Color("Part:N", scale=alt.Scale(domain=["Paid", "Outstanding"],
                                                          range=[theme.GREEN, theme.LIME]),
                                legend=alt.Legend(orient="bottom", title=None))).properties(height=220, background="#ffffff"),
                width="stretch", theme=None)
        with right, ui.card("accounts"):
            st.markdown("**Accounts by role**")
            ui.table([{"Role": session.ROLE_LABELS[row["role"]], "Accounts": row["total"], "Active": row["active"]}
                      for row in totals["users"]])


@st.dialog("Add user")
def _add_user(role: str) -> None:
    with ui.guard():
        departments = api.get("/departments") if role in ("student", "teacher", "hod") else []
        with st.form("new_user", border=False):
            values = {"role": role, "full_name": st.text_input("Full name", max_chars=150),
                      "email": st.text_input("Email address", max_chars=254),
                      "password": st.text_input("Temporary password", type="password", max_chars=128,
                                                help="At least 8 characters")}
            if departments:
                values["department_id"] = st.selectbox("Department", departments,
                                                       format_func=lambda d: d["name"])["id"]
            if role == "student":
                values["registration_number"] = st.text_input("Registration number", max_chars=30)
                left, right = st.columns(2)
                values["admission_year"] = left.number_input("Admission year", 2000, 2100, 2026)
                values["current_semester"] = right.number_input("Current semester", 1, 12, 1)
            if role == "teacher":
                values["designation"] = st.text_input("Designation", placeholder="Lecturer", max_chars=80)
            if st.form_submit_button("Create account", type="primary"):
                missing = [name for name, value in values.items() if value in ("", None)]
                if missing:
                    st.error("Fill in: " + ", ".join(ui.words(name) for name in missing))
                else:
                    with ui.guard():
                        api.post("/users", values)
                        ui.done(f'Account created for {values["full_name"]}.')


@st.dialog("User details", width="large")
def _user(user: dict) -> None:
    st.markdown(f'#### {user["full_name"]}')
    st.write(f'{user["email"]} · {session.ROLE_LABELS[user["role"]]} · '
             f'{"Active" if user["is_active"] else "Deactivated"}')
    facts = {"Department": user["department_name"], "Registration number": user["registration_number"],
             "Admission year": user["admission_year"], "Current semester": user["current_semester"],
             "Designation": user["designation"]}
    for column, (label, value) in zip(st.columns(4), ((k, v) for k, v in facts.items() if v)):
        column.caption(label)
        column.markdown(f"**{value}**")
    if user["student_id"]:
        records.student_record(user["student_id"])
    st.divider()
    action = "Deactivate" if user["is_active"] else "Activate"
    sure = st.checkbox(f"Yes, {action.lower()} this account")
    if st.button(f"{action} account", disabled=not sure, type="primary"):
        with ui.guard():
            api.patch(f'/users/{user["id"]}', {"is_active": not user["is_active"]})
            ui.done(f'{user["full_name"]} is now {"deactivated" if user["is_active"] else "active"}.')


def users(role: str) -> None:
    """One screen for each role."""
    ui.header("Users", TITLES[role])
    with ui.guard():
        found = api.get("/users", role=role, limit=200)
        active = sum(u["is_active"] for u in found)
        ui.metrics(("👥", "Accounts", len(found), "", "", "plain", ""),
                   ("✅", "Active", active, "", "", "good", ""),
                   ("⏸", "Deactivated", len(found) - active, "", "", "plain", ""))
        with ui.card(f"users_{role}"):
            left, right = st.columns([3, 1])
            shown = []
            for user in found:
                values = {"Name": user["full_name"], "Email": user["email"]}
                if role == "student":
                    values |= {"Registration": user["registration_number"], "Department": user["department_name"],
                               "Semester no.": user["current_semester"]}
                if role == "teacher":
                    values |= {"Designation": user["designation"], "Department": user["department_name"]}
                if role == "hod":
                    values["Department"] = user["department_name"] or "—"
                values["Status"] = "Active" if user["is_active"] else "Deactivated"
                shown.append(values)
            with left:
                keep = ui.search(shown, f"search_{role}", f"Search {TITLES[role].lower()}…")
            if right.button("Add " + session.ROLE_LABELS[role].lower(), type="primary", icon=":material/person_add:",
                            width="stretch"):
                _add_user(role)
            picked = ui.table([shown[i] for i in keep], "No accounts.", key=f"table_{role}")
            if picked is not None:
                _user(found[keep[picked]])


def departments() -> None:
    ui.header("Academics", "Departments")
    with ui.guard():
        every = api.get("/departments")
        by_name = {d["name"]: d for d in every}
        name = st.segmented_control("Department", list(by_name), default=every[0]["name"],
                                    label_visibility="collapsed")
        chosen = by_name.get(name, every[0])
        st.caption(f'Head of department: {chosen["hod_name"] or "not assigned"}')
        hod.overview(chosen["id"])


def student_records() -> None:
    ui.header("Academics", "Student Records")
    with ui.guard():
        students = api.get("/users", role="student", limit=200)
        student = st.selectbox("Student", students, index=None, placeholder="Choose a student",
                               format_func=lambda s: f'{s["registration_number"]} · {s["full_name"]}')
        if student:
            with ui.card("record"):
                st.markdown(f'**{student["full_name"]}** · {student["department_name"]}')
                records.student_record(student["student_id"])


def attendance() -> None:
    ui.header("Academics", "Attendance")
    with ui.guard():
        courses = [{"course_id": c["id"], "course_code": c["course_code"], "course_name": c["course_name"]}
                   for c in sorted(api.get("/courses"), key=lambda c: -c["semester_number"])]
        sheets.sheet(courses, "admin_sheet")


def corrections() -> None:
    request_cards.review_screen("Requests", "Attendance Corrections", "attendance_correction")


def exceptions() -> None:
    request_cards.review_screen("Requests", "Prerequisite Exceptions", "prerequisite_exception")


@st.dialog("Rebuild the policy index?")
def _rebuild() -> None:
    st.write("The policy documents are read again and the search index is replaced. This can take some minutes.")
    if st.button("Rebuild now", type="primary", width="stretch"):
        with ui.guard(), st.spinner("Reading the documents…"):
            counts = api.post("/knowledge/ingest", timeout=api.SLOW_TIMEOUT * 3)
            ui.done(f'Indexed {counts["documents"]} documents as {counts["passages"]} passages.')


def policy_documents() -> None:
    ui.header("System", "Policy Documents")
    with ui.card("documents"):
        st.write("Rebuild the search index after a file in `policy_documents/` is added or replaced.")
        if st.button("Rebuild index", type="primary", icon=":material/refresh:"):
            _rebuild()
