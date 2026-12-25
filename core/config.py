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

# Maximum length of one reply, in tokens (roughly 3/4 of a word each)
# Kept small because Groq limits how many tokens we can use per minute
MAX_TOKENS = 4096
