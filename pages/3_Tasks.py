"""Tasks page: assignments, exams and other deadlines."""

from datetime import date, timedelta

import streamlit as st

st.set_page_config(page_title="Tasks", page_icon="✅", layout="centered")

TASK_TYPES = ["Assignment", "Exam", "Other"]
PRIORITIES = ["High", "Medium", "Low"]

st.title("✅ My Tasks")
st.caption("Keep track of assignments, exams and deadlines so nothing slips.")

tasks = []  # filled from the database in Phase 4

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
            # Saving to the database comes in Phase 4
            st.info(
                f"🔧 '{title}' ({task_type}, {priority} priority) due {due_date:%d %b %Y} "
                "– saving tasks will be added in Phase 4."
            )

st.divider()

# ---------- Task list ----------
st.subheader("📋 Task list")

col_status, col_type = st.columns(2)
with col_status:
    status_filter = st.radio("Show", ["Pending", "Done", "All"], horizontal=True)
with col_type:
    type_filter = st.selectbox("Type", ["All types"] + TASK_TYPES)

# Keep only the tasks that match the chosen filters
shown = [
    t for t in tasks
    if (status_filter == "All" or t["status"] == status_filter.lower())
    and (type_filter == "All types" or t["type"] == type_filter)
]

if not shown:
    st.info("No tasks here yet. Add your first one above. ☝️")
