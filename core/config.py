"""App settings, loaded once from the .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Project folders
BASE_DIR = Path(__file__).resolve().parent.parent   # the AI_CHATBOT folder
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "college.db"

# Read the .env file into environment variables
load_dotenv(BASE_DIR / ".env")

# Groq settings: your secret key and which AI model to use
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_VISION_MODEL = os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b")  # used when an image is attached

# Maximum length of one reply, in tokens (roughly 3/4 of a word each)
# Groq allows 8,000 tokens per minute, shared by what we send and the reply
MAX_TOKENS = 3000

# How much text we send with one question (about 4 characters per token)
MAX_INPUT_CHARS = 10000      # files + earlier messages + the question
MAX_DOCUMENT_CHARS = 6500    # the part of it that files may use
