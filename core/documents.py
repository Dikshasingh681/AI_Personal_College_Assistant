"""Saves uploaded files and turns them into something the AI can read."""

import base64
import io
import math
import re
import uuid
from functools import lru_cache
from pathlib import Path

import docx
import pptx
import pypdf
from PIL import Image, ImageOps

from core.config import MAX_DOCUMENT_CHARS, UPLOADS_DIR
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
MAX_IMAGES = 1         # images per question, to stay within Groq's limit
PART_CHARS = 1500      # files are cut into parts of about this size

# Common words that don't help to find the right page
STOP_WORDS = set("""a about an and any are as at be by can do does explain file for from give
how i in is it its me my of on or please tell that the this to was what when where which
who why will with you your""".split())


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
def build_attachments(doc_ids: list[int], question: str, previous_question: str = "") -> dict:
    """Collect what the AI needs from the chosen files to answer a question.

    Returns {"text": ..., "images": [...], "sources": "notes.pdf (Page 2)"}.
    """
    parts, images, sources = [], [], []
    for doc_id in doc_ids:
        document = get_document(doc_id)
        if document is None:
            raise DocumentError("One of the chosen files no longer exists.")
        name = document["filename"]
        try:
            if document["file_type"] == "image":
                images.append(image_url(document["stored_path"]))
                sources.append(name)
            else:
                text = load_text(document["stored_path"], document["file_type"])
                parts += [(name, label, part) for label, part in split_parts(text)]
        except FileNotFoundError as error:
            raise DocumentError(f"The file for '{name}' is missing. "
                                "Delete it and upload it again.") from error

    if len(images) > MAX_IMAGES:
        raise DocumentError(f"Please attach only {MAX_IMAGES} image at a time.")

    chosen = choose_parts(parts, question, previous_question)
    text = "\n\n".join(f"[{name}, {label}]\n{part}" for name, label, part in chosen)
    if len(chosen) < len(parts):
        text = "(Only some parts of the files are shown here, not everything.)\n\n" + text

    # List each file once, with the pages we used
    for name in dict.fromkeys(name for name, _, _ in chosen):
        labels = dict.fromkeys(label for n, label, _ in chosen if n == name)
        sources.append(f"{name} ({', '.join(labels)})")
    return {"text": text, "images": images, "sources": "; ".join(sources)}


def image_url(stored_path: str) -> str:
    """The image written as text (base64), which is how Groq accepts it."""
    data = prepare_image((UPLOADS_DIR / stored_path).read_bytes())
    return "data:image/jpeg;base64," + base64.b64encode(data).decode()


@lru_cache(maxsize=20)
def load_text(stored_path: str, file_type: str) -> str:
    """Text of a saved file. Remembered, so big PDFs are only read once."""
    return extract_text((UPLOADS_DIR / stored_path).read_bytes(), file_type)


def split_parts(text: str) -> list[tuple[str, str]]:
    """Cut text into (label, text) parts, like ("Page 3", "...")."""
    # Splitting on the [Page 3] markers gives: before, label, text, label, text, ...
    pieces = re.split(r"^\[((?:Page|Slide) \d+)\]$", text, flags=re.MULTILINE)
    if len(pieces) > 1:
        sections = list(zip(pieces[1::2], pieces[2::2]))
        return [(label, part) for label, body in sections for part in cut(body.strip())]
    return [(f"Part {number}", part) for number, part in enumerate(cut(text), start=1)]


def cut(text: str) -> list[str]:
    """Cut long text into pieces of at most PART_CHARS, at line ends if possible."""
    pieces = []
    while len(text) > PART_CHARS:
        end = text.rfind("\n", 1, PART_CHARS)
        if end == -1:
            end = PART_CHARS
        pieces.append(text[:end])
        text = text[end:].lstrip("\n")
    if text.strip():
        pieces.append(text)
    return pieces


def choose_parts(parts: list, question: str, previous_question: str) -> list:
    """Pick the parts that best match the question and fit the size limit."""
    if sum(len(part) for _, _, part in parts) <= MAX_DOCUMENT_CHARS:
        return parts  # everything fits

    # The previous question helps with follow-ups like "give me an example"
    words = {
        word for word in re.findall(r"\w+", f"{question} {previous_question}".lower())
        if len(word) > 1 and word not in STOP_WORDS
    }
    lowered = [part.lower() for _, _, part in parts]

    scores = [0.0] * len(parts)
    for word in words:
        # \b = start of a word, so "key" finds "keys" but not "monkey"
        pattern = re.compile(r"\b" + re.escape(word))
        matches = [i for i, part in enumerate(lowered) if pattern.search(part)]
        for i in matches:
            scores[i] += math.log(1 + len(parts) / len(matches))  # rare words count more

    # If the question names a page ("explain page 3"), put that page first
    asked = {" ".join(m) for m in re.findall(r"\b(page|slide)\s+(\d+)\b", question.lower())}
    for i, (_, label, _) in enumerate(parts):
        if label.lower() in asked:
            scores[i] += 1000

    # Best score first. sorted() keeps equal ones in their original order.
    chosen, used = [], 0
    for i in sorted(range(len(parts)), key=lambda i: -scores[i]):
        size = len(parts[i][2])
        if used + size <= MAX_DOCUMENT_CHARS:
            chosen.append(i)
            used += size
    return [parts[i] for i in sorted(chosen)]  # back in reading order
