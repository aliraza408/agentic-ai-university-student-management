"""Shared pieces: page header, metric cards, tables, messages and formatting."""

from contextlib import contextmanager
from datetime import date, datetime
from html import escape

import pandas as pd
import streamlit as st

from api_client import ApiError

STATUS_COLOURS = {
    "good": ("#e3f3e9", "#17663f"), "warn": ("#fdf1d6", "#8a5a06"), "bad": ("#fbe4e0", "#9c2f1f"),
    "info": ("#e3eefb", "#1d4f8f"), "plain": ("#eef1ea", "#4d5a52")}
_TONE = {"Paid": "good", "Approved": "good", "Active": "good", "Present": "good", "Pass": "good",
         "Met": "good", "Pending": "warn", "Partly paid": "warn", "Excused": "info", "Registered": "info",
         "Unpaid": "bad", "Overdue": "bad", "Rejected": "bad", "Absent": "bad", "Fail": "bad",
         "Below minimum": "bad", "Deactivated": "plain"}


def header(section: str, title: str) -> None:
    st.html(f'<div class="crumb">{escape(section)}</div><div class="title">{escape(title)}</div>')
    if message := st.session_state.pop("flash", None):
        st.success(message, icon=":material/check_circle:")


def done(message: str) -> None:
    """Closes any popup, reloads the page and shows the message at the top."""
    st.session_state["flash"] = message
    st.rerun()


@contextmanager
def guard():
    """Shows a backend refusal or fault as a message instead of a traceback."""
    try:
        yield
    except ApiError as error:
        st.error(str(error), icon=":material/error:")


def card(key: str):
    return st.container(border=True, key=f"card_{key}")


def metrics(*items: tuple) -> None:
    """Each item: (icon, label, value, unit, badge text, tone, note)."""
    for column, (icon, label, value, unit, badge, tone, note) in zip(st.columns(len(items)), items):
        pill = f'<span class="badge {tone}">{escape(badge)}</span>' if badge else ""
        column.html(
            f'<div class="metric"><div class="h"><span class="i">{icon}</span>{escape(label)}</div>'
            f'<div class="v">{escape(str(value))}<small>{escape(unit)}</small></div>'
            f'{pill}<span class="note">{escape(note)}</span></div>')


def rows(items: list[tuple[str, str, str]], empty: str) -> None:
    """A short list: (text, badge, tone)."""
    if not items:
        st.caption(empty)
        return
    body = "".join(f'<div class="row"><span>{escape(text)}</span><span class="badge {tone}">{escape(badge)}</span></div>'
                   for text, badge, tone in items)
    st.html(f'<div class="rows">{body}</div>')


def _paint(value):
    tone = _TONE.get(value)
    if not tone:
        return ""
    background, colour = STATUS_COLOURS[tone]
    return f"background-color: {background}; color: {colour}; font-weight: 600"


def table(data: list[dict], empty: str = "Nothing to show yet.", key: str | None = None) -> int | None:
    """Draws a table. With a key, rows can be ticked and the chosen row's position is returned once."""
    if not data:
        st.info(empty, icon=":material/inbox:")
        return None
    frame = pd.DataFrame(data)
    styled = frame.style.map(_paint).format(precision=2, na_rep="—")
    if key is None:
        st.dataframe(styled, hide_index=True, width="stretch")
        return None
    # A new widget key after each pick clears the tick, so a closed popup does not reopen.
    turn = st.session_state.get(f"{key}_turn", 0)
    event = st.dataframe(styled, hide_index=True, width="stretch", key=f"{key}_{turn}",
                         on_select="rerun", selection_mode="single-row")
    if not event.selection.rows:
        return None
    st.session_state[f"{key}_turn"] = turn + 1
    return event.selection.rows[0]


def search(data: list[dict], key: str, placeholder: str = "Search…") -> list[int]:
    """A search box over every column; returns the positions of the matching rows."""
    term = st.text_input("Search", key=key, placeholder=placeholder, label_visibility="collapsed").strip().lower()
    return [number for number, row in enumerate(data)
            if not term or term in " ".join(str(value) for value in row.values()).lower()]


def money(value) -> str:
    return f"PKR {float(value):,.0f}"


def day(value) -> str:
    if not value:
        return "—"
    if not isinstance(value, date):
        value = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return f"{value:%d %b %Y}"


def words(value: str) -> str:
    return {"partially_paid": "Partly paid"}.get(value, str(value).replace("_", " ").capitalize())
