"""Study Planner page: let the assistant build a study or revision plan for you."""

from datetime import date, timedelta

import streamlit as st

from core.database import get_timetable, init_db, list_documents, list_tasks
from core.documents import DocumentError, build_attachments
from core.llm import AssistantError, build_plan_request, stream_plan

st.set_page_config(page_title="Study Planner", page_icon="📝", layout="centered")

init_db()  # safe to repeat; needed if this page is opened before the chat page

MAX_EXAM_DAYS = 90  # a plan for longer than this would not fit in one reply

st.title("📝 Study Planner")
st.caption("Tell me what you need, and I'll build a plan around your classes, deadlines and notes.")

# The last generated plan is kept here so it stays on screen after reruns
if "study_plan" not in st.session_state:
    st.session_state.study_plan = None
    st.session_state.study_plan_file = None  # file name used by the download button

# ---------- 1. What kind of plan ----------
st.subheader("1️⃣ What do you need?")

plan_type = st.radio(
    "Plan type",
    ["This week's study plan", "Exam revision plan"],
    horizontal=True,
    label_visibility="collapsed",
)

exam_subjects = ""
exam_date = None
if plan_type == "Exam revision plan":
    col1, col2 = st.columns(2)
    with col1:
        exam_subjects = st.text_input("Exam subject(s)", placeholder="e.g. DBMS, OS", max_chars=100)
    with col2:
        exam_date = st.date_input("Exam date", value=date.today() + timedelta(days=14),
                                  max_value=date.today() + timedelta(days=MAX_EXAM_DAYS),
                                  format="DD/MM/YYYY")

hours_per_day = st.slider("Study hours per day", min_value=1, max_value=12, value=3)

# ---------- 2. What to use ----------
st.subheader("2️⃣ What should I look at?")

use_timetable = st.checkbox("📅 My timetable (plan around my classes)", value=True)
use_tasks = st.checkbox("✅ My pending tasks and deadlines", value=True)
file_names = {doc["id"]: doc["filename"] for doc in list_documents()}
selected_notes = st.multiselect(
    "📚 Notes to cover (optional)",
    options=list(file_names),
    format_func=file_names.get,
    placeholder="Choose files" if file_names else "No documents uploaded yet",
)

extra = st.text_area(
    "Anything else? (optional)",
    placeholder="e.g. I'm weak in normalization, I have a fest on Saturday, I study best in the morning",
    max_chars=500,
)

# ---------- 3. Generate ----------
create_plan = False
if st.button("✨ Create my plan", type="primary", use_container_width=True):
    has_saved_data = (use_timetable and get_timetable()) or (use_tasks and list_tasks("pending"))
    if exam_date is not None and not exam_subjects.strip():
        st.warning("Please enter the exam subject(s).")
    elif exam_date is not None and exam_date <= date.today():
        st.warning("The exam date should be after today.")
    elif exam_date is None and not (has_saved_data or selected_notes or extra.strip()):
        st.warning("I have nothing to plan from yet. Add tasks or classes, choose some notes, "
                   "or write what you want to study.")
    else:
        create_plan = True

st.divider()

# ---------- Result ----------
st.subheader("🗒️ Your plan")
plan_area = st.empty()  # the plan is written here, replacing the old one

if create_plan:
    # A week from today, or up to the day before the exam
    last_day = exam_date - timedelta(days=1) if exam_date else date.today() + timedelta(days=6)
    request = build_plan_request(last_day, hours_per_day, exam_subjects.strip(), exam_date,
                                 use_timetable, use_tasks, extra.strip())
    try:
        with st.spinner("Making your plan..."):
            attachments = None
            if selected_notes:
                # The subjects and your remarks help to pick the right pages
                attachments = build_attachments(selected_notes, f"{exam_subjects} {extra}")
            with plan_area.container():
                plan = st.write_stream(stream_plan(request, attachments))
        if plan:
            st.session_state.study_plan = plan
            st.session_state.study_plan_file = f"study_plan_{date.today()}.md"
        else:
            st.error("The AI sent an empty plan. Please try again.")
    except (AssistantError, DocumentError) as error:
        st.error(str(error))  # the previous plan, if any, is kept

if st.session_state.study_plan:
    plan_area.markdown(st.session_state.study_plan)
    st.download_button(
        "⬇️ Download plan",
        data=st.session_state.study_plan,
        file_name=st.session_state.study_plan_file,
        mime="text/markdown",
        on_click="ignore",  # downloading doesn't need to redraw the page
        use_container_width=True,
    )
elif not create_plan:
    plan_area.info("No plan yet. Fill in the options above and click **Create my plan**.")
