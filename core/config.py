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

# Which Claude model to use
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")

# Maximum length of one reply, in tokens (roughly 3/4 of a word each)
MAX_TOKENS = 64000
