"""Request lists and their popups, for students and for the staff who decide them."""

import streamlit as st

import api_client as api
from components import ui

TYPES = {"attendance_correction": "Attendance correction", "fee_installment": "Fee installment",
         "prerequisite_exception": "Prerequisite exception"}


def subject(request: dict) -> str:
    if request["request_type"] == "attendance_correction":
        return f'{request["course_code"]} on {ui.day(request["attendance_date"])}'
    return request["voucher_number"] or request["course_code"] or "—"


def row(request: dict, with_student: bool = True) -> dict:
    values = {"No.": request["id"], "Student": request["registration_number"],
              "Type": TYPES[request["request_type"]], "About": subject(request),
              "Status": ui.words(request["status"]), "Sent": ui.day(request["created_at"])}
    if not with_student:
        del values["Student"]
    return values


def _facts(request: dict) -> None:
    st.markdown(f'**{TYPES[request["request_type"]]}** · request {request["id"]}')
    left, right = st.columns(2)
    left.caption("Student")
    left.write(request["registration_number"])
    right.caption("About")
    right.write(subject(request))
    left.caption("Sent")
    left.write(ui.day(request["created_at"]))
    right.caption("Status")
    right.write(ui.words(request["status"]))
    st.caption("Reason given")
    st.text(request["description"])
    details = request["details"] or {}
    if parts := details.get("installments"):
        ui.table([{"Installment": number, "Amount": ui.money(part["amount"]), "Due": ui.day(part["due_date"])}
                  for number, part in enumerate(parts, 1)])
    if wanted := details.get("requested_status"):
        st.caption(f"Asked to be marked: {wanted}")
    if missing := details.get("missing_prerequisites"):
        st.caption("Missing prerequisites: " + ", ".join(map(str, missing)))
    if request["decision_comments"]:
        st.caption("Reviewer's comment")
        st.text(request["decision_comments"])


@st.dialog("Request details")
def show(request: dict) -> None:
    _facts(request)


@st.dialog("Review request")
def review(request: dict) -> None:
    _facts(request)
    if request["status"] != "pending":
        return
    comments = st.text_area("Comment", placeholder="Required when rejecting", max_chars=1000)
    approve, reject = st.columns(2)
    decision = ("approved" if approve.button("Approve", type="primary", width="stretch", icon=":material/check:")
                else "rejected" if reject.button("Reject", width="stretch", icon=":material/close:") else None)
    if not decision:
        return
    if decision == "rejected" and not comments.strip():
        st.error("Give a reason when rejecting.")
        return
    with ui.guard():
        api.post(f'/requests/{request["id"]}/decision', {"decision": decision, "comments": comments.strip() or None})
        ui.done(f'Request {request["id"]} {decision}.')


def review_screen(section: str, title: str, request_type: str) -> None:
    """Requests of one type with tabs by status; a ticked row opens the review popup."""
    ui.header(section, title)
    with ui.guard():
        requests = [r for r in api.get("/requests") if r["request_type"] == request_type]
        count = {status: sum(r["status"] == status for r in requests)
                 for status in ("pending", "approved", "rejected")}
        ui.metrics(("⏳", "Pending", count["pending"], "requests", "", "warn", "waiting for a decision"),
                   ("✔", "Approved", count["approved"], "requests", "", "good", ""),
                   ("✖", "Rejected", count["rejected"], "requests", "", "bad", ""))
        with ui.card(request_type):
            tab = st.segmented_control("Status", ["Pending", "Approved", "Rejected", "All"], default="Pending",
                                       key=f"tab_{request_type}", label_visibility="collapsed") or "Pending"
            shown = [r for r in requests if tab == "All" or r["status"] == tab.lower()]
            picked = ui.table([row(r) for r in shown], f"No {tab.lower()} requests.", key=f"list_{request_type}")
            if picked is not None:
                review(shown[picked])
