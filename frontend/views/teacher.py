"""Teacher screens."""

import streamlit as st

import api_client as api
import session
from components import attendance, records, request_cards, ui


def dashboard() -> None:
    ui.header("Teacher", f'Hello, {session.current()["full_name"]}')
    with ui.guard():
        courses = api.get("/courses/mine")
        classes = {c["course_id"]: api.get(f'/courses/{c["course_id"]}/students') for c in courses}
        requests = api.get("/requests")
        pending = [r for r in requests if r["status"] == "pending"]
        students = {s["id"] for group in classes.values() for s in group}
        ui.metrics(("📚", "My courses", len(courses), "", "", "plain", ""),
                   ("👥", "My students", len(students), "", "", "info", "across all courses"),
                   ("⏳", "Corrections", len(pending), "waiting", "Needs review" if pending else "All clear",
                    "warn" if pending else "good", ""))
        left, right = st.columns([2, 1])
        with left, ui.card("sizes"):
            st.markdown("**Students per course**")
            if courses:
                records.bar_chart([{"Course": c["course_code"], "Students": len(classes[c["course_id"]])}
                                   for c in courses], "Course", "Students")
        with right, ui.card("assigned"):
            st.markdown("**Assigned courses**")
            ui.rows([(f'{c["course_code"]} {c["course_name"]}', c["semester"], "plain") for c in courses],
                    "No courses assigned.")
        with ui.card("waiting"):
            st.markdown("**Waiting for your decision**")
            ui.table([request_cards.row(r) for r in pending], "No corrections are waiting.")


def courses() -> None:
    ui.header("Teaching", "My Courses")
    with ui.guard():
        mine = api.get("/courses/mine")[::-1]  # current semester first
        if not mine:
            st.info("No courses are assigned to you.")
            return
        with ui.card("classlist"):
            course = st.selectbox("Course", mine,
                                  format_func=lambda c: f'{c["course_code"]} · {c["course_name"]} ({c["semester"]})')
            students = api.get(f'/courses/{course["course_id"]}/students')
            shown = [{"Registration": s["registration_number"], "Student": s["full_name"],
                      "Semester no.": s["current_semester"]} for s in students]
            keep = ui.search(shown, "course_search", "Search students…")
            picked = ui.table([shown[i] for i in keep], "No students.", key="course_students")
            if picked is not None:
                _attendance_popup(students[keep[picked]])


@st.dialog("Student attendance", width="large")
def _attendance_popup(student: dict) -> None:
    st.markdown(f'#### {student["full_name"]} · {student["registration_number"]}')
    with ui.guard():
        ui.table(records.attendance_rows(api.get(f'/students/{student["id"]}/attendance')), "No attendance yet.")
        ui.table(records.class_rows(api.get(f'/students/{student["id"]}/attendance/classes')), "No classes marked.")


def mark() -> None:
    ui.header("Teaching", "Mark Attendance")
    with ui.guard():
        attendance.sheet(api.get("/courses/mine")[::-1], "teacher_sheet")  # current semester first


def corrections() -> None:
    request_cards.review_screen("Teaching", "Correction Requests", "attendance_correction")
