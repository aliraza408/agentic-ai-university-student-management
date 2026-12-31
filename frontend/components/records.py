"""One student's academic record, shown inside popups and on the admin's record screen."""

import altair as alt
import pandas as pd
import streamlit as st

import api_client as api
from components import theme, ui


def result_rows(results: list[dict]) -> list[dict]:
    return [{"Semester": r["semester"], "Course": r["course_code"], "Name": r["course_name"],
             "Credits": r["credit_hours"],
             "Marks": f'{float(r["obtained_marks"]):g} / {float(r["total_marks"]):g}'
             if r["obtained_marks"] is not None else "—",
             "Grade": r["grade"] or "—", "Points": r["grade_points"] or "—",
             "Status": "Fail" if r["grade"] == "F" else ui.words(r["enrollment_status"])} for r in results]


def attendance_rows(summary: list[dict]) -> list[dict]:
    return [{"Course": a["course_code"], "Name": a["course_name"], "Held": a["held"], "Present": a["attended"],
             "Absent": a["absent"], "Excused": a["excused"],
             "Percentage": "—" if a["percentage"] is None else f'{float(a["percentage"]):.2f}%',
             "Standing": "—" if a["meets_minimum"] is None else "Met" if a["meets_minimum"] else "Below minimum"}
            for a in summary]


def class_rows(classes: list[dict]) -> list[dict]:
    return [{"Date": ui.day(c["attendance_date"]), "Course": c["course_code"], "Status": ui.words(c["status"]),
             "Note": "Correction pending" if c["correction_pending"] else "Corrected on request"
             if c["corrected"] else ""} for c in classes]


def bar_chart(data: list[dict], x: str, y: str, height: int = 230, domain=None) -> None:
    scale = alt.Scale(domain=domain) if domain else alt.Undefined
    chart = (alt.Chart(pd.DataFrame(data))
             .mark_bar(color=theme.TEAL, cornerRadiusTopLeft=5, cornerRadiusTopRight=5, size=28)
             .encode(x=alt.X(f"{x}:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
                     y=alt.Y(f"{y}:Q", title=None, scale=scale), tooltip=[x, y])
             .properties(height=height, background="#ffffff"))
    st.altair_chart(chart, width="stretch", theme=None)


def student_record(student_id: int) -> None:
    """Results, GPA and attendance, each only if the signed-in user may see it."""
    results_tab, attendance_tab = st.tabs(["Results & GPA", "Attendance"])
    with results_tab, ui.guard():
        gpa = api.get(f"/students/{student_id}/gpa")
        st.markdown(f'**CGPA {gpa["cgpa"] or "—"}** · {gpa["credit_hours"]} credit hours')
        ui.table(result_rows(api.get(f"/students/{student_id}/results")), "No results yet.")
    with attendance_tab, ui.guard():
        ui.table(attendance_rows(api.get(f"/students/{student_id}/attendance")), "No attendance yet.")
        st.caption("Class by class")
        ui.table(class_rows(api.get(f"/students/{student_id}/attendance/classes")), "No classes marked.")


@st.dialog("Student record", width="large")
def record_popup(student_id: int, heading: str) -> None:
    st.markdown(f"#### {heading}")
    student_record(student_id)
