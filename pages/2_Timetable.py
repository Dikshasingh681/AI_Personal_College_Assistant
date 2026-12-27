"""Timetable page: your weekly class schedule."""

from datetime import date, time

import streamlit as st

from core.database import add_class, delete_class, find_clash, get_timetable, init_db

st.set_page_config(page_title="Timetable", page_icon="📅", layout="centered")

init_db()  # safe to repeat; needed if this page is opened before the chat page

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def show_class(item):
    """Show the time, subject, type and room of one class."""
    st.text(f"{item['start_time']}–{item['end_time']}  {item['subject']}")
    st.caption(item["type"])
    if item["room"]:
        st.text(f"📍 {item['room']}")


st.title("📅 My Timetable")
st.caption("Add your weekly classes once and see what's coming up each day.")

# A message saved just before the page was redrawn (see "Add a class" below)
if "timetable_message" in st.session_state:
    st.success(st.session_state.pop("timetable_message"))

classes = get_timetable()  # one query for the whole page, sorted by start time

# ---------- Today's classes ----------
today = date.today().strftime("%A")  # e.g. "Monday"
st.subheader(f"🕘 Today ({today})")
today_classes = [c for c in classes if c["day"] == today]

if today not in DAYS:
    st.success("No classes today – enjoy your day off! 🎉")
elif not today_classes:
    st.info("No classes added for today yet.")

for item in today_classes:
    with st.container(border=True):
        show_class(item)

st.divider()

# ---------- Add a class ----------
with st.expander("➕ Add a class", expanded=False):
    with st.form("add_class_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            subject = st.text_input("Subject", placeholder="e.g. DBMS")
            day = st.selectbox("Day", DAYS)
        with col2:
            room = st.text_input("Room (optional)", placeholder="e.g. Lab 2, Room 204")
            class_type = st.selectbox("Type", ["Lecture", "Lab", "Tutorial"])

        col3, col4 = st.columns(2)
        with col3:
            start_time = st.time_input("Start time", value=time(9, 0), step=900)
        with col4:
            end_time = st.time_input("End time", value=time(10, 0), step=900)

        submitted = st.form_submit_button("Add class", type="primary", use_container_width=True)

    if submitted:
        # Times are saved as text like "09:00", which also sorts correctly
        start, end = f"{start_time:%H:%M}", f"{end_time:%H:%M}"

        if not subject.strip():
            st.warning("Please enter the subject.")
        elif end_time <= start_time:
            st.warning("End time must be after the start time.")
        elif clash := find_clash(day, start, end):
            st.warning("This time is already taken. Choose another time, or delete this class first:")
            st.text(f"{clash['subject']}, {day} {clash['start_time']}–{clash['end_time']}")
        else:
            add_class(day, start, end, subject.strip(), room.strip(), class_type)
            # Redraw so the new class also shows in "Today" above. The message is
            # kept in session_state because redrawing clears the screen.
            st.session_state.timetable_message = f"Class added on {day}."
            st.rerun()

# ---------- Weekly view ----------
st.subheader("🗓️ Weekly schedule")

tabs = st.tabs([d[:3] for d in DAYS])  # Mon, Tue, Wed, ...
for tab, day_name in zip(tabs, DAYS):
    with tab:
        day_classes = [c for c in classes if c["day"] == day_name]
        if not day_classes:
            st.caption(f"No classes on {day_name} yet.")

        for item in day_classes:
            with st.container(border=True):
                col_info, col_delete = st.columns([5, 1])
                with col_info:
                    show_class(item)
                with col_delete:
                    # Ask before deleting, because the class can't be brought back
                    with st.popover("🗑️", help="Delete this class"):
                        st.write("Delete this class?")
                        if st.button("Yes, delete", key=f"delete_{item['id']}", type="primary"):
                            delete_class(item["id"])
                            st.rerun()
