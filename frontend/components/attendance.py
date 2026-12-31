"""The attendance sheet: one course, one day, every student."""

from datetime import date

import pandas as pd
import streamlit as st

import api_client as api
from components import ui

CHOICES = ["present", "absent", "excused"]


@st.dialog("Save attendance?")
def _confirm(course: dict, when: date, changes: list[dict]) -> None:
    st.markdown(f'**{course["course_code"]}** on **{ui.day(when)}**: {len(changes)} change(s)')
    ui.table([{"Student": c["name"], "Was": ui.words(c["old"] or "not marked"), "Now": ui.words(c["new"])}
              for c in changes])
    if not st.button("Save", type="primary", width="stretch"):
        return
    refused = []
    for change in changes:
        try:
            api.put(f'/courses/{course["course_id"]}/attendance',
                    {"student_id": change["student_id"], "date": when.isoformat(), "status": change["new"]})
        except api.ApiError as error:
            refused.append(f'{change["name"]}: {error}')
    if refused:
        st.error("Not saved for:\n\n" + "\n\n".join(refused))
    else:
        ui.done(f'Attendance saved for {len(changes)} student(s).')


def sheet(courses: list[dict], key: str, corrected_only: bool = False) -> None:
    """`courses` holds course_id, course_code and course_name."""
    if not courses:
        st.info("No courses to show.")
        return
    with ui.card(key):
        left, right = st.columns([2, 1])
        course = left.selectbox("Course", courses, key=f"{key}_course",
                                format_func=lambda c: f'{c["course_code"]} · {c["course_name"]}'
                                + (f' ({c["semester"]})' if "semester" in c else ""))
        when = right.date_input("Class date", value=date.today(), max_value=date.today(), key=f"{key}_date",
                                format="DD/MM/YYYY")
        with ui.guard():
            rows = api.get(f'/courses/{course["course_id"]}/attendance', date=when.isoformat())
            if corrected_only:
                rows = [r for r in rows if r["corrected"]]
            if not rows:
                st.info("No class corrected on a request on this day." if corrected_only
                        else "No students for this course on this date. Choose another course, or a date inside its semester.")
                return
            frame = pd.DataFrame([{"Registration": r["registration_number"], "Student": r["full_name"],
                                   "Status": r["status"], "Note": "Corrected on request" if r["corrected"] else ""}
                                  for r in rows])
            edited = st.data_editor(
                frame, hide_index=True, width="stretch", key=f"{key}_{course['course_id']}_{when}",
                disabled=["Registration", "Student", "Note"],
                column_config={"Status": st.column_config.SelectboxColumn(
                    "Status", options=CHOICES, help="Choose present, absent or excused")})
            changes = [{"student_id": r["student_id"], "name": r["full_name"], "old": r["status"], "new": new}
                       for r, new in zip(rows, edited["Status"]) if isinstance(new, str) and new != r["status"]]
            st.caption(f"{len(changes)} unsaved change(s). Pick a status in the Status column.")
            if st.button("Save changes", type="primary", disabled=not changes, key=f"{key}_save",
                         icon=":material/save:"):
                _confirm(course, when, changes)
