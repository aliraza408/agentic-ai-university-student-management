"""Head of department screens."""

import streamlit as st

import api_client as api
from components import attendance as sheets
from components import records, request_cards, ui


def _summary(department_id: int) -> dict:
    return api.get(f"/departments/{department_id}/academic-summary")


def _student_rows(students: list[dict]) -> list[dict]:
    return [{"Registration": s["registration_number"], "Student": s["full_name"], "CGPA": s["cgpa"] or "—",
             "Credits": s["credit_hours"], "Failed": ", ".join(s["failed_courses"]) or "None",
             "Low attendance": ", ".join(s["low_attendance_courses"]) or "None",
             "Pending requests": s["pending_requests"]} for s in students]


def overview(department_id: int) -> None:
    """A department's figures, charts and students. The admin's Departments screen shows it too."""
    summary = _summary(department_id)
    ui.metrics(("👥", "Students", summary["student_count"], "", "", "plain", ""),
               ("🎓", "Average CGPA", summary["average_cgpa"] or "—", "", "", "info", ""),
               ("⚠️", "Failed courses", summary["students_with_failed_courses"], "students", "", "bad", ""),
               ("📅", "Low attendance", summary["students_with_low_attendance"], "students", "", "warn", ""),
               ("📝", "Requests", summary["pending_requests"], "pending", "", "plain", "academic"))
    left, right = st.columns([2, 1])
    with left, ui.card("cgpa"):
        st.markdown("**CGPA by student**")
        records.bar_chart([{"Student": s["registration_number"], "CGPA": float(s["cgpa"])}
                           for s in summary["students"] if s["cgpa"]], "Student", "CGPA", domain=[0, 4])
    with right, ui.card("risk"):
        st.markdown("**Needs attention**")
        ui.rows([(f'{s["full_name"]}: {", ".join(s["low_attendance_courses"])}', "Attendance", "warn")
                 for s in summary["students"] if s["low_attendance_courses"]]
                + [(f'{s["full_name"]}: {", ".join(s["failed_courses"])}', "Failed", "bad")
                   for s in summary["students"] if s["failed_courses"]], "Nothing to flag.")
    with ui.card("department_students"):
        st.markdown("**Students**: select one to open the academic record")
        shown = _student_rows(summary["students"])
        keep = ui.search(shown, "department_search", "Search by name or registration…")
        picked = ui.table([shown[i] for i in keep], "No students.", key="department_table")
        if picked is not None:
            chosen = summary["students"][keep[picked]]
            records.record_popup(chosen["student_id"],
                                 f'{chosen["full_name"]} · {chosen["registration_number"]}')


def dashboard() -> None:
    with ui.guard():
        me = api.get("/auth/me")
        ui.header("Head of Department", me["department_name"] or "Dashboard")
        if me["department_id"]:
            overview(me["department_id"])
        else:
            st.info("No department is assigned to you yet.")


def students() -> None:
    ui.header("Department", "Students")
    with ui.guard():
        found = _summary(api.get("/auth/me")["department_id"])["students"]
        with ui.card("students"):
            shown = _student_rows(found)
            keep = ui.search(shown, "hod_search", "Search by name or registration…")
            picked = ui.table([shown[i] for i in keep], "No students.", key="hod_students")
            if picked is not None:
                chosen = found[keep[picked]]
                records.record_popup(chosen["student_id"],
                                     f'{chosen["full_name"]} · {chosen["registration_number"]}')


def corrections() -> None:
    request_cards.review_screen("Requests", "Attendance Corrections", "attendance_correction")


def exceptions() -> None:
    request_cards.review_screen("Requests", "Prerequisite Exceptions", "prerequisite_exception")


def corrected() -> None:
    ui.header("Department", "Corrected Attendance")
    st.caption("A class corrected on an approved request can be changed here. Other classes belong to the teacher.")
    with ui.guard():
        me = api.get("/auth/me")
        courses = [{"course_id": c["id"], "course_code": c["course_code"], "course_name": c["course_name"]}
                   for c in sorted(api.get("/courses", department_id=me["department_id"]),
                                  key=lambda c: -c["semester_number"])]
        sheets.sheet(courses, "hod_sheet", corrected_only=True)
