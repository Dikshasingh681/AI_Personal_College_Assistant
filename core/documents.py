"""Saves uploaded files and turns them into something the AI can read."""

import base64
import io
import uuid
from pathlib import Path

import docx
import pptx
import pypdf
from PIL import Image, ImageOps

from core.config import UPLOADS_DIR
from core.database import add_document, delete_document, get_document

# Which file endings we accept, and how each one is read
FILE_TYPES = {
    "pdf": "pdf",
    "png": "image", "jpg": "image", "jpeg": "image", "webp": "image",
    "txt": "text", "md": "text", "csv": "text", "py": "text",
    "c": "text", "cpp": "text", "java": "text", "sql": "text",
    "docx": "word",
    "pptx": "powerpoint",
}

MAX_FILE_MB = 32
MAX_IMAGE_SIDE = 1600  # pixels; bigger images are made smaller before sending


class DocumentError(Exception):
    """A problem with a file that we can explain to the user in simple words."""


# ---------- Save and delete ----------
def save_upload(filename: str, data: bytes, subject: str) -> int:
    """Check a file, store it in data/uploads/ and return its document id."""
    extension = Path(filename).suffix.lower().lstrip(".")
    file_type = FILE_TYPES.get(extension)
    if file_type is None:
        raise DocumentError(f"'.{extension}' files are not supported.")
    if not data:
        raise DocumentError("This file is empty.")
    if len(data) > MAX_FILE_MB * 1024 * 1024:
        raise DocumentError(f"This file is too big. The limit is {MAX_FILE_MB} MB.")

    # Read it once now, so a broken file is refused before we save it
    if file_type == "image":
        prepare_image(data)
    elif not extract_text(data, file_type):
        raise DocumentError("No text found in this file. If it is a scan, "
                            "upload photos of the pages instead.")

    # A random name on disk, so two files called notes.pdf don't clash
    stored_name = f"{uuid.uuid4().hex}.{extension}"
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    path = UPLOADS_DIR / stored_name
    path.write_bytes(data)
    try:
        return add_document(filename, stored_name, file_type, subject)
    except Exception:
        path.unlink(missing_ok=True)  # don't leave a file nobody knows about
        raise


def delete_upload(doc_id: int) -> None:
    """Delete a document: the stored file and its database record."""
    document = get_document(doc_id)
    if document is None:
        return
    (UPLOADS_DIR / document["stored_path"]).unlink(missing_ok=True)
    delete_document(doc_id)


# ---------- Read text ----------
def extract_text(data: bytes, file_type: str) -> str:
    """Return all the text inside a PDF, text, Word or PowerPoint file."""
    readers = {
        "pdf": read_pdf,
        "text": read_text,
        "word": read_word,
        "powerpoint": read_powerpoint,
    }
    try:
        return readers[file_type](data).strip()
    except DocumentError:
        raise
    except Exception as error:  # these libraries fail in many different ways
        raise DocumentError("This file could not be opened. It may be damaged.") from error


def read_pdf(data: bytes) -> str:
    reader = pypdf.PdfReader(io.BytesIO(data))
    # Some PDFs are encrypted with an empty password; those we can still open
    if reader.is_encrypted and not reader.decrypt(""):
        raise DocumentError("This PDF has a password. Remove it and upload again.")
    pages = [page.extract_text() for page in reader.pages]
    return join_parts("Page", pages)


def read_text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")  # older Windows files


def read_word(data: bytes) -> str:
    lines = []
    for item in docx.Document(io.BytesIO(data)).iter_inner_content():
        if hasattr(item, "rows"):  # a table
            lines += table_lines(item)
        else:                      # a paragraph
            lines.append(item.text)
    return "\n".join(lines)


def read_powerpoint(data: bytes) -> str:
    slides = []
    for slide in pptx.Presentation(io.BytesIO(data)).slides:
        lines = shape_lines(slide.shapes)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                lines.append(f"Speaker notes: {notes}")
        slides.append("\n".join(lines))
    return join_parts("Slide", slides)


def shape_lines(shapes) -> list[str]:
    """Text of every box and table on a slide, including grouped ones."""
    lines = []
    for shape in shapes:
        if hasattr(shape, "shapes"):  # a group: look inside it
            lines += shape_lines(shape.shapes)
        elif shape.has_text_frame:
            lines.append(shape.text_frame.text)
        elif getattr(shape, "has_table", False):
            lines += table_lines(shape.table)
    return lines


def table_lines(table) -> list[str]:
    """One line per table row, like: Name | Marks"""
    return [" | ".join(cell.text for cell in row.cells) for row in table.rows]


def join_parts(label: str, parts: list[str]) -> str:
    """Join pages or slides, marking each one like [Page 3]. Skips empty ones."""
    return "\n\n".join(
        f"[{label} {number}]\n{text.strip()}"
        for number, text in enumerate(parts, start=1) if text.strip()
    )


# ---------- Read images ----------
def prepare_image(data: bytes) -> bytes:
    """Turn any image into an upright JPEG that isn't too large."""
    try:
        image = Image.open(io.BytesIO(data))
        image = ImageOps.exif_transpose(image)  # phone photos can be sideways
        image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))  # only ever shrinks

        # JPEG has no transparency, so put the image on a white background
        image = image.convert("RGBA")
        background = Image.new("RGB", image.size, "white")
        background.paste(image, mask=image.getchannel("A"))

        output = io.BytesIO()
        background.save(output, "JPEG", quality=85)
        return output.getvalue()
    except Exception as error:
        raise DocumentError("This image could not be opened. It may be damaged.") from error


# ---------- For the chat ----------
def to_content_block(doc_id: int) -> dict:
    """Turn a saved document into a block we can send with a chat message."""
    document = get_document(doc_id)
    if document is None:
        raise DocumentError("This document no longer exists.")
    try:
        data = (UPLOADS_DIR / document["stored_path"]).read_bytes()
    except FileNotFoundError as error:
        raise DocumentError(f"The file for '{document['filename']}' is missing. "
                            "Delete it and upload it again.") from error

    if document["file_type"] == "image":
        encoded = base64.b64encode(prepare_image(data)).decode()
        return {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}}

    text = extract_text(data, document["file_type"])
    return {"type": "text", "text": f"File: {document['filename']}\n\n{text}"}
