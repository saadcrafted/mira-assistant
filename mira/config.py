"""Central settings for Mira. Every other file imports from here."""

import os
from pathlib import Path

from dotenv import load_dotenv

# The project root is the folder that contains the "mira" package folder.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Read the .env file so os.getenv() can see our keys.
load_dotenv(PROJECT_ROOT / ".env")


def get_key(name):
    """Return an API key, or stop with a clear message if it is missing."""
    value = os.getenv(name)

    if not value:
        raise RuntimeError(f"Missing {name}. Add it to your .env file.")

    return value


# ---- Models ----
CHAT_MODEL = os.getenv("MIRA_CHAT_MODEL", "gemini-3.5-flash-lite")
LIVE_MODEL = os.getenv("MIRA_LIVE_MODEL", "gemini-3.8-live")
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
EMBEDDING_DEVICE = os.getenv("MIRA_EMBED_DEVICE", "cpu")
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

# ---- Personality ----
USER_NAME = os.getenv("MIRA_USER_NAME", "Bear")
VOICE_NAME = "Kore"

# ---- Behaviour limits ----
REQUEST_TIMEOUT = 30          # seconds to wait for any web request
LLM_RETRIES = 2               # automatic retries for temporary Gemini errors
MAX_TOOL_ROUNDS = 5           # tool rounds Mira may chain in one question
HISTORY_LIMIT = 40            # messages kept in the chat history
MEMORY_RESULTS = 5            # memories returned per search
MAX_UNTRUSTED_CHARS = 4000    # longest outside text (email, web) shown to the AI

# ---- Google ----
SHEET_NAME = os.getenv("MIRA_SHEET_NAME", "Mira AI Database")

# ---- Files and folders ----
MEMORY_PATH = PROJECT_ROOT / "mira_memory"
SERVICE_ACCOUNT_FILE = PROJECT_ROOT / "service_account.json"
CLIENT_SECRET_FILE = PROJECT_ROOT / "client_secret.json"
TOKEN_FILE = PROJECT_ROOT / "token.json"
LOG_FILE = PROJECT_ROOT / "mira.log"
