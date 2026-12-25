"""Main page: chat with your college assistant.

Run with:  streamlit run app.py
"""

import streamlit as st

from core.database import (add_message, create_chat, delete_chat, get_messages,
                           init_db, list_chats)
from core.llm import AssistantError, stream_reply

# ---------- Page setup ----------
st.set_page_config(page_title="College Assistant", page_icon="🎓", layout="centered")


@st.cache_resource
def setup_database():
    """Create the database tables once, when the app starts."""
    init_db()


setup_database()

st.title("🎓 College Assistant")
st.caption("Your personal helper for studies, notes, deadlines and college routine.")

# Which chat is open (None = a new chat that isn't saved yet) and its messages.
# session_state keeps these between Streamlit reruns.
if "chat_id" not in st.session_state:
    st.session_state.chat_id = None
    st.session_state.messages = []


def open_chat(chat_id):
    """Switch to a saved chat and load its messages from the database."""
    st.session_state.chat_id = chat_id
    st.session_state.messages = get_messages(chat_id)


def start_new_chat():
    st.session_state.chat_id = None
    st.session_state.messages = []


def message_text(content) -> str:
    """Readable text of a message (plain text now, a list of blocks later)."""
    if isinstance(content, str):
        return content
    return "".join(block.get("text", "") for block in content if block.get("type") == "text")


# ---------- Sidebar ----------
with st.sidebar:
    if st.button("⬆️ Upload a document", type="primary", use_container_width=True):
        st.switch_page("pages/1_Documents.py")

    st.header("📎 Attach notes")
    st.multiselect(
        "Choose PDFs or images to ask about",
        options=[],  # filled from your uploaded documents later
        placeholder="Coming in the next step",
        disabled=True,
    )

    st.divider()
    if st.button("➕ New chat", use_container_width=True):
        start_new_chat()
        st.rerun()

    st.subheader("💬 Past chats")
    chats = list_chats()
    if not chats:
        st.caption("Your saved chats will appear here.")

    for chat in chats:
        is_open = chat["id"] == st.session_state.chat_id
        col_title, col_delete = st.columns([5, 1])
        with col_title:
            if st.button(chat["title"], key=f"open_{chat['id']}", use_container_width=True,
                         type="primary" if is_open else "secondary"):
                open_chat(chat["id"])
                st.rerun()
        with col_delete:
            if st.button("🗑️", key=f"delete_{chat['id']}", help="Delete this chat"):
                delete_chat(chat["id"])
                if is_open:
                    start_new_chat()
                st.rerun()

# ---------- Welcome message (only when the chat is empty) ----------
if not st.session_state.messages:
    with st.chat_message("assistant"):
        st.markdown(
            "Hi! 👋 I'm your college assistant. I can help you:\n"
            "- 📚 understand topics and solve doubts\n"
            "- 📄 answer questions from your PDFs and images\n"
            "- 📅 keep track of your timetable and deadlines\n"
            "- 📝 plan your study and revision\n\n"
            "What would you like to do today?"
        )
        if st.button("⬆️ Upload a PDF or notes"):
            st.switch_page("pages/1_Documents.py")

# ---------- Show the conversation so far ----------
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(message_text(msg["content"]))

# ---------- Handle a new message ----------
if prompt := st.chat_input("Ask me anything about your studies..."):
    # First message of a new chat: create the chat, named after the question
    is_new_chat = st.session_state.chat_id is None
    if is_new_chat:
        title = prompt if len(prompt) <= 40 else prompt[:40].rstrip() + "…"
        st.session_state.chat_id = create_chat(title)

    # Save and show the question
    st.session_state.messages.append({"role": "user", "content": prompt})
    add_message(st.session_state.chat_id, "user", prompt)
    with st.chat_message("user"):
        st.markdown(prompt)

    # Ask the AI and show its reply while it is being written
    reply = ""
    with st.chat_message("assistant"):
        try:
            reply = st.write_stream(stream_reply(st.session_state.messages))
            if not reply:
                st.error("The AI sent an empty reply. Please try again.")
        except AssistantError as error:
            st.error(str(error))

    # Save only complete replies, never error messages
    if reply:
        st.session_state.messages.append({"role": "assistant", "content": reply})
        add_message(st.session_state.chat_id, "assistant", reply)

        # Redraw once so the new chat shows up in the sidebar list
        # (skipped after an error, because redrawing would hide the message)
        if is_new_chat:
            st.rerun()
