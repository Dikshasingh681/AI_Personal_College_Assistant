"""Main page: chat with your college assistant.

Run with:  streamlit run app.py
"""

from datetime import date

import streamlit as st

from core.database import (add_message, create_chat, delete_chat, get_messages,
                           init_db, list_chats, list_documents, list_tasks)
from core.documents import DocumentError, build_attachments
from core.llm import AssistantError, stream_reply

REMINDER_DAYS = 3       # remind about tasks due within this many days
MAX_REMINDERS = 5       # keeps the box small; the rest are on the Tasks page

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
    """Readable text of a message (plain text, or a list of blocks if files were used)."""
    if isinstance(content, str):
        return content
    return "".join(block.get("text", "") for block in content if block.get("type") == "text")


def show_message(content):
    """Show a message and, below it, the changes made and the files used."""
    st.markdown(message_text(content))
    if isinstance(content, list):
        for block in content:
            if block.get("type") == "action":
                st.text(block["text"])  # e.g. "✅ Task added: ..."
            elif block.get("type") == "sources":
                st.caption(f"📎 Read from: {block['text']}")


def due_text(days_left: int) -> str:
    """Days until the due date in words, like "due tomorrow"."""
    if days_left < 0:
        return f"overdue by {-days_left} day{'s' if days_left < -1 else ''}"
    return {0: "due today", 1: "due tomorrow"}.get(days_left, f"due in {days_left} days")


def show_reminder():
    """A box with overdue tasks and tasks due soon. Shows nothing if there are none."""
    urgent = []
    for task in list_tasks("pending"):  # nearest due date first
        days_left = (date.fromisoformat(task["due_date"]) - date.today()).days
        if days_left <= REMINDER_DAYS:
            urgent.append((task, days_left))
    if not urgent:
        return

    with st.container(border=True):
        st.markdown("**⏰ Deadlines coming up**")
        for task, days_left in urgent[:MAX_REMINDERS]:
            icon = "🔴" if days_left <= 0 else "🟡"
            subject = f" ({task['subject']})" if task["subject"] else ""
            st.text(f"{icon} {task['title']}{subject}: {due_text(days_left)}")
        if len(urgent) > MAX_REMINDERS:
            st.caption(f"and {len(urgent) - MAX_REMINDERS} more")
        if st.button("✅ Open my tasks"):
            st.switch_page("pages/3_Tasks.py")


# ---------- Sidebar ----------
with st.sidebar:
    if st.button("⬆️ Upload a document", type="primary", use_container_width=True):
        st.switch_page("pages/1_Documents.py")

    st.header("📎 Attach notes")
    file_names = {doc["id"]: doc["filename"] for doc in list_documents()}

    # Streamlit forgets this choice when you visit another page, so we keep a
    # copy in "attached_copy". Deleted files are left out.
    chosen = st.session_state.get("attached", st.session_state.get("attached_copy", []))
    st.session_state.attached = [doc_id for doc_id in chosen if doc_id in file_names]
    attached_ids = st.multiselect(
        "Choose files to ask about",
        options=list(file_names),
        format_func=file_names.get,
        key="attached",
        placeholder="Choose files" if file_names else "No documents uploaded yet",
    )
    st.session_state.attached_copy = attached_ids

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

# ---------- Deadline reminder ----------
show_reminder()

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
        show_message(msg["content"])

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
    history = [{"role": m["role"], "content": message_text(m["content"])}
               for m in st.session_state.messages]
    earlier_questions = [m["content"] for m in history[:-1] if m["role"] == "user"]
    attachments = None
    notes = []  # stream_reply() adds a line here for every change it makes
    reply = ""
    with st.chat_message("assistant"):
        try:
            if attached_ids:
                with st.spinner("Reading your files..."):
                    attachments = build_attachments(
                        attached_ids, prompt, earlier_questions[-1] if earlier_questions else "")
            reply = st.write_stream(stream_reply(history, attachments, notes))
            if not reply and not notes:
                st.error("The AI sent an empty reply. Please try again.")
            elif attachments:
                st.caption(f"📎 Read from: {attachments['sources']}")
        except (AssistantError, DocumentError) as error:
            st.error(str(error))

        # A change can be saved even if the reply failed afterwards. Say so,
        # otherwise the student might ask again and add the same task twice.
        if notes and not reply:
            saved_text = "I couldn't finish my reply, but this change was saved:"
            st.markdown(saved_text)
        for note in notes:
            st.text(note)

    # Save complete replies and changes that were made, never error messages
    if reply or notes:
        content = reply
        if attachments or notes:  # remember the changes made and the files used
            content = [{"type": "text", "text": reply or saved_text}]
            content += [{"type": "action", "text": note} for note in notes]
            if attachments:
                content.append({"type": "sources", "text": attachments["sources"]})
        st.session_state.messages.append({"role": "assistant", "content": content})
        add_message(st.session_state.chat_id, "assistant", content)

        # Redraw once so the new chat shows up in the sidebar list, and the
        # deadline reminder includes any task that was just added or completed
        # (skipped after an error, because redrawing would hide the message)
        if reply and (is_new_chat or notes):
            st.rerun()
