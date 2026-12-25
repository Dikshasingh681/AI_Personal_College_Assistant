"""Documents page: upload and manage your PDFs and images."""

import streamlit as st

st.set_page_config(page_title="Documents", page_icon="📚", layout="centered")

st.title("📚 My Documents")
st.caption("Upload notes, syllabus, slides, question papers or photos of the board, then ask about them in the chat.")

# File types the page accepts, grouped by how they are read later
PDF_TYPES = ["pdf"]
IMAGE_TYPES = ["png", "jpg", "jpeg", "webp"]
TEXT_TYPES = ["txt", "md", "csv", "py", "c", "cpp", "java", "sql"]
OFFICE_TYPES = ["docx", "pptx"]  # Word and PowerPoint

# ---------- Upload section ----------
st.subheader("⬆️ Upload a file")

with st.form("upload_form", clear_on_submit=True):
    uploaded_file = st.file_uploader(
        "Choose a file",
        type=PDF_TYPES + IMAGE_TYPES + TEXT_TYPES + OFFICE_TYPES,
        help="PDF (up to 32 MB), images (PNG, JPG, WEBP), text and code files "
             "(TXT, MD, CSV, PY, C, CPP, JAVA, SQL), Word (.docx) and PowerPoint (.pptx). "
             "Old .doc files: open in Word and 'Save As' .docx first.",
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
    st.info("No files uploaded yet. Upload your first file above. ☝️")
