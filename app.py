"""Main page: chat with your college assistant.

Run with:  streamlit run app.py
"""

import streamlit as st

# ---------- Page setup ----------
st.set_page_config(page_title="College Assistant", page_icon="🎓", layout="centered")

st.title("🎓 College Assistant")
st.caption("Your personal helper for studies, notes, deadlines and college routine.")

# The chat history lives in session_state so it survives Streamlit reruns
if "messages" not in st.session_state:
    st.session_state.messages = []

# ---------- Sidebar ----------
with st.sidebar:
    st.header("📎 Attach notes")
    st.multiselect(
        "Choose PDFs or images to ask about",
        options=[],  # filled from your uploaded documents later
        placeholder="No documents uploaded yet",
    )
    st.caption("Upload files on the **Documents** page.")

    st.divider()
    if st.button("🗑️ New chat", use_container_width=True):
        st.session_state.messages = []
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

# ---------- Show the conversation so far ----------
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ---------- Handle a new message ----------
if prompt := st.chat_input("Ask me anything about your studies..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Placeholder reply until we connect Claude in core/llm.py
    reply = "🔧 I'm not connected to the AI yet. This is just the chat interface."
    st.session_state.messages.append({"role": "assistant", "content": reply})
    with st.chat_message("assistant"):
        st.markdown(reply)
