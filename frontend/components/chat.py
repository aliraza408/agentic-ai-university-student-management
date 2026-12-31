"""The AI assistant: saved chats on the left, the conversation on the right."""

import streamlit as st

import api_client as api
from components import ui


def _send(session_id: str | None, text: str) -> None:
    if session_id is None:
        session_id = api.post("/chat/sessions", {})["id"]
    with st.spinner("Thinking…"):
        reply = api.post(f"/chat/sessions/{session_id}/messages", {"message": text}, timeout=api.SLOW_TIMEOUT)
    st.session_state["chat_id"] = session_id
    st.session_state["chat_reply"] = reply
    st.session_state["chat_ask"] = reply["status"] == "needs_confirmation"
    st.rerun()


@st.dialog("Confirm your request")
def _confirm(session_id: str, message: str) -> None:
    st.markdown(message)
    yes, no = st.columns(2)
    answer = ("yes" if yes.button("Yes, submit", type="primary", width="stretch")
              else "no" if no.button("No, cancel", width="stretch") else None)
    if answer:
        with ui.guard():
            _send(session_id, answer)


def assistant() -> None:
    ui.header("Tools", "AI Assistant")
    history, conversation = st.columns([1, 3])
    current = st.session_state.get("chat_id")
    with history, ui.card("chats"), ui.guard():
        if st.button("New chat", icon=":material/add_comment:", type="primary", width="stretch"):
            for name in ("chat_id", "chat_reply", "chat_ask"):
                st.session_state.pop(name, None)
            st.rerun()
        for chat in api.get("/chat/sessions")[:20]:
            if st.button(chat["title"][:40], key=chat["id"], width="stretch",
                         type="primary" if chat["id"] == current else "tertiary"):
                st.session_state["chat_id"] = chat["id"]
                st.session_state.pop("chat_reply", None)
                st.rerun()
    with conversation, ui.card("conversation"):
        reply = st.session_state.get("chat_reply")
        with st.container(height=470, border=False), ui.guard():
            messages = api.get(f"/chat/sessions/{current}/messages") if current else []
            if not messages:
                st.markdown("#### How can I help?")
                st.caption("Ask about results, attendance, fees or university policy. "
                           "Students can also send requests here.")
            for message in messages:
                with st.chat_message("user" if message["role"] in ("user", "human") else "assistant"):
                    st.markdown(message["content"])
            if reply and messages:
                if agents := [ui.words(h["agent"]) for h in reply["handoffs"]]:
                    st.caption("Answered by: " + ", ".join(dict.fromkeys(agents)))
                if reply["sources"]:
                    with st.expander(f'Sources ({len(reply["sources"])})'):
                        for source in reply["sources"]:
                            st.markdown(f'**{source["title"]}** ({source["document_code"]}) · '
                                        f'{source["section"]}, page {source["page"]}')
        if reply and reply["status"] == "needs_confirmation":
            if st.session_state.pop("chat_ask", False):
                _confirm(current, reply["message"])
            if st.button("Review and confirm", icon=":material/task_alt:"):
                _confirm(current, reply["message"])
        if text := st.chat_input("Type your question", max_chars=500):
            with ui.guard():
                _send(current, text)
