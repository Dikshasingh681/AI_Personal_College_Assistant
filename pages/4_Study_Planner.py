"""Study Planner page: let the assistant build a study or revision plan for you."""

from datetime import date, timedelta

import streamlit as st

st.set_page_config(page_title="Study Planner", page_icon="📝", layout="centered")

st.title("📝 Study Planner")
st.caption("Tell me what you need, and I'll build a plan around your classes, deadlines and notes.")

# The last generated plan is kept here so it stays on screen after reruns
if "study_plan" not in st.session_state:
    st.session_state.study_plan = None

# ---------- 1. What kind of plan ----------
st.subheader("1️⃣ What do you need?")

plan_type = st.radio(
    "Plan type",
    ["This week's study plan", "Exam revision plan"],
    horizontal=True,
    label_visibility="collapsed",
)

exam_date = None
if plan_type == "Exam revision plan":
    col1, col2 = st.columns(2)
    with col1:
        exam_subjects = st.text_input("Exam subject(s)", placeholder="e.g. DBMS, OS")
    with col2:
        exam_date = st.date_input("Exam date", value=date.today() + timedelta(days=14),
                                  format="DD/MM/YYYY")

hours_per_day = st.slider("Study hours per day", min_value=1, max_value=12, value=3)

# ---------- 2. What to use ----------
st.subheader("2️⃣ What should I look at?")

use_timetable = st.checkbox("📅 My timetable (plan around my classes)", value=True)
use_tasks = st.checkbox("✅ My pending tasks and deadlines", value=True)
selected_notes = st.multiselect(
    "📚 Notes to cover (optional)",
    options=[],  # filled from your uploaded documents later
    placeholder="No documents uploaded yet",
)

extra = st.text_area(
    "Anything else? (optional)",
    placeholder="e.g. I'm weak in normalization, I have a fest on Saturday, I study best in the morning",
)

# ---------- 3. Generate ----------
if st.button("✨ Create my plan", type="primary", use_container_width=True):
    if exam_date is not None and exam_date <= date.today():
        st.warning("The exam date should be after today.")
    else:
        # Asking Claude for the plan comes in Phase 6
        st.session_state.study_plan = (
            "🔧 Your plan will appear here. Generating plans with the AI will be added in Phase 6."
        )

st.divider()

# ---------- Result ----------
st.subheader("🗒️ Your plan")
if st.session_state.study_plan:
    st.markdown(st.session_state.study_plan)
else:
    st.info("No plan yet. Fill in the options above and click **Create my plan**.")
