"""Documents page: upload and manage your PDFs and images."""

import streamlit as st

st.set_page_config(page_title="Documents", page_icon="📚", layout="centered")

st.title("📚 My Documents")
st.caption("Upload notes, syllabus, question papers or photos of the board, then ask about them in the chat.")

# ---------- Upload section ----------
st.subheader("⬆️ Upload a file")

with st.form("upload_form", clear_on_submit=True):
    uploaded_file = st.file_uploader(
        "Choose a PDF or image",
        type=["pdf", "png", "jpg", "jpeg", "webp"],
        help="PDFs up to 32 MB. Images: PNG, JPG or WEBP.",
    )
    subject = st.text_input("Subject", placeholder="e.g. DBMS, Operating Systems, Maths")
    submitted = st.form_submit_button("Upload", type="primary", use_container_width=True)

if submitted:
    if uploaded_file is None:
        st.warning("Please choose a file first.")
    elif not subject.strip():
        st.warning("Please enter the subject for this file.")
    else:
        # Saving to data/uploads/ and the database comes in Phase 3
        st.info(f"🔧 '{uploaded_file.name}' ({subject}) – saving files will be added in Phase 3.")

st.divider()

# ---------- Your documents ----------
st.subheader("🗂️ Your files")

documents = []  # filled from the database in Phase 3

col_search, col_filter = st.columns([2, 1])
with col_search:
    st.text_input("Search", placeholder="Search by file name", label_visibility="collapsed")
with col_filter:
    st.selectbox("Subject", ["All subjects"], label_visibility="collapsed")

if not documents:
    st.info("No files uploaded yet. Upload your first PDF or image above. ☝️")
