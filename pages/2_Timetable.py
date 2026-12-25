"""Timetable page: your weekly class schedule."""

from datetime import date, time

import streamlit as st

st.set_page_config(page_title="Timetable", page_icon="📅", layout="centered")

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

st.title("📅 My Timetable")
st.caption("Add your weekly classes once and see what's coming up each day.")

classes = []  # filled from the database in Phase 4

# ---------- Today's classes ----------
today = date.today().strftime("%A")  # e.g. "Monday"
st.subheader(f"🕘 Today ({today})")

if today not in DAYS:
    st.success("No classes today – enjoy your day off! 🎉")
elif not classes:
    st.info("No classes added for today yet.")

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
        if not subject.strip():
            st.warning("Please enter the subject.")
        elif end_time <= start_time:
            st.warning("End time must be after the start time.")
        else:
            # Saving to the database comes in Phase 4
            st.info(
                f"🔧 {subject} ({class_type}) on {day}, "
                f"{start_time:%H:%M}–{end_time:%H:%M} – saving classes will be added in Phase 4."
            )

# ---------- Weekly view ----------
st.subheader("🗓️ Weekly schedule")

tabs = st.tabs([d[:3] for d in DAYS])  # Mon, Tue, Wed, ...
for tab, day_name in zip(tabs, DAYS):
    with tab:
        day_classes = [c for c in classes if c["day"] == day_name]
        if not day_classes:
            st.caption(f"No classes on {day_name} yet.")
