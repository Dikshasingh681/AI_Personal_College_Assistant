"""Documents page: upload and manage your PDFs, images and other notes."""

import streamlit as st

from core.database import init_db, list_documents
from core.documents import FILE_TYPES, MAX_FILE_MB, DocumentError, delete_upload, save_upload

st.set_page_config(page_title="Documents", page_icon="📚", layout="centered")

init_db()  # safe to repeat; needed if this page is opened before the chat page

ICONS = {"pdf": "📕", "image": "🖼️", "text": "📄", "word": "📘", "powerpoint": "📙"}

st.title("📚 My Documents")
st.caption("Upload notes, syllabus, slides, question papers or photos of the board.")

# ---------- Upload section ----------
st.subheader("⬆️ Upload a file")

with st.form("upload_form", clear_on_submit=True):
    uploaded_file = st.file_uploader(
        "Choose a file",
        type=list(FILE_TYPES),
        help=f"PDF, images (PNG, JPG, WEBP), text and code files, Word (.docx) and "
             f"PowerPoint (.pptx), up to {MAX_FILE_MB} MB. "
             "Old .doc files: open in Word and 'Save As' .docx first.",
    )
    subject = st.text_input("Subject", placeholder="e.g. DBMS, Operating Systems, Maths")
    submitted = st.form_submit_button("⬆️ Upload", type="primary", use_container_width=True)

if submitted:
    if uploaded_file is None:
        st.warning("Please choose a file first.")
    elif not subject.strip():
        st.warning("Please enter the subject, then choose the file again.")
    else:
        try:
            with st.spinner("Reading your file..."):
                save_upload(uploaded_file.name, uploaded_file.getvalue(), subject.strip())
            st.success(f"'{uploaded_file.name}' is saved.")
        except DocumentError as error:
            st.error(str(error))

st.divider()

# ---------- Your documents ----------
st.subheader("🗂️ Your files")

documents = list_documents()

col_search, col_filter = st.columns([2, 1])
with col_search:
    search = st.text_input("Search", placeholder="Search by file name", label_visibility="collapsed")
with col_filter:
    subjects = sorted({doc["subject"] for doc in documents})
    chosen_subject = st.selectbox("Subject", ["All subjects"] + subjects, label_visibility="collapsed")

# Keep only the files that match the search box and the chosen subject
shown = [
    doc for doc in documents
    if search.strip().lower() in doc["filename"].lower()
    and chosen_subject in ("All subjects", doc["subject"])
]

if not documents:
    st.info("No files uploaded yet. Upload your first file above. ☝️")
elif not shown:
    st.info("No files match your search.")

for doc in shown:
    with st.container(border=True):
        col_info, col_delete = st.columns([5, 1])
        with col_info:
            st.text(f"{ICONS[doc['file_type']]} {doc['filename']}")
            st.caption(f"{doc['subject']} · uploaded {doc['uploaded_at'][:10]}")
        with col_delete:
            # Ask before deleting, because the file can't be brought back
            with st.popover("🗑️", help="Delete this file"):
                st.write("Delete this file?")
                if st.button("Yes, delete", key=f"delete_{doc['id']}", type="primary"):
                    delete_upload(doc["id"])
                    st.rerun()
