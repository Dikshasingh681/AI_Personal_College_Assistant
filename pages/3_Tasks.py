"""Tasks page: assignments, exams and other deadlines."""

from datetime import date, timedelta

import streamlit as st

from core.database import add_task, delete_task, init_db, list_tasks, set_task_status

st.set_page_config(page_title="Tasks", page_icon="✅", layout="centered")

init_db()  # safe to repeat; needed if this page is opened before the chat page

TASK_TYPES = ["Assignment", "Exam", "Other"]
PRIORITIES = ["High", "Medium", "Low"]
PRIORITY_ICONS = {"High": "🔴", "Medium": "🟡", "Low": "🟢"}

st.title("✅ My Tasks")
st.caption("Keep track of assignments, exams and deadlines so nothing slips.")

# A message saved just before the page was redrawn (see "Add a task" below)
if "task_message" in st.session_state:
    st.success(st.session_state.pop("task_message"))

# ---------- Add a task ----------
with st.expander("➕ Add a task", expanded=False):
    with st.form("add_task_form", clear_on_submit=True):
        title = st.text_input("Task", placeholder="e.g. DBMS assignment 3 – ER diagrams")

        col1, col2 = st.columns(2)
        with col1:
            subject = st.text_input("Subject", placeholder="e.g. DBMS")
            task_type = st.selectbox("Type", TASK_TYPES)
        with col2:
            due_date = st.date_input("Due date", value=date.today() + timedelta(days=7),
                                     format="DD/MM/YYYY")
            priority = st.selectbox("Priority", PRIORITIES, index=1)  # Medium by default

        submitted = st.form_submit_button("Add task", type="primary", use_container_width=True)

    if submitted:
        if not title.strip():
            st.warning("Please describe the task.")
        elif due_date < date.today():
            st.warning("The due date is in the past. Please pick today or a later date.")
        else:
            # The date is saved as text like "2026-12-31", which also sorts correctly
            add_task(title.strip(), subject.strip(), task_type, due_date.isoformat(), priority)
            # Redraw to start fresh. The message is kept in session_state
            # because redrawing clears the screen.
            st.session_state.task_message = f"Task added, due {due_date:%d %b %Y}."
            st.rerun()

st.divider()

# ---------- Task list ----------
st.subheader("📋 Task list")

col_status, col_type = st.columns(2)
with col_status:
    status_filter = st.radio("Show", ["Pending", "Done", "All"], horizontal=True)
with col_type:
    type_filter = st.selectbox("Type", ["All types"] + TASK_TYPES)

tasks = list_tasks()  # nearest due date first

# Keep only the tasks that match the chosen filters
shown = [
    t for t in tasks
    if (status_filter == "All" or t["status"] == status_filter.lower())
    and (type_filter == "All types" or t["type"] == type_filter)
]

if not tasks:
    st.info("No tasks here yet. Add your first one above. ☝️")
elif not shown:
    st.info("No tasks match these filters.")

for task in shown:
    is_done = task["status"] == "done"
    due = date.fromisoformat(task["due_date"])  # text back into a real date

    with st.container(border=True):
        col_info, col_status_button, col_delete = st.columns([5, 2, 1])
        with col_info:
            st.text(f"{'✅' if is_done else PRIORITY_ICONS[task['priority']]} {task['title']}")
            if task["subject"]:
                st.text(task["subject"])
            st.caption(f"{task['type']} · {task['priority']} priority · due {due:%d %b %Y}")
        with col_status_button:
            if st.button("Undo" if is_done else "Done", key=f"status_{task['id']}",
                         use_container_width=True):
                set_task_status(task["id"], "pending" if is_done else "done")
                st.rerun()
        with col_delete:
            # Ask before deleting, because the task can't be brought back
            with st.popover("🗑️", help="Delete this task"):
                st.write("Delete this task?")
                if st.button("Yes, delete", key=f"delete_{task['id']}", type="primary"):
                    delete_task(task["id"])
                    st.rerun()
