import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
BOT_DISPLAY_NAME = "Tarvaga AI"
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "").strip()
NVIDIA_MODEL = os.getenv("NVIDIA_MODEL", "qwen/qwen4-35b-a3b").strip()
NVIDIA_BASE_URL = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1").strip().rstrip("/")
AI_SUPPORT_CHANNEL = os.getenv("AI_SUPPORT_CHANNEL", "🤖・ai-support").strip().lower()

KB_PATH = DATA_DIR / "knowledge_base.md"
CONVERSATION_DB_PATH = DATA_DIR / "bot_conversations.sqlite3"
# Railway replaces the code folder on every deploy; an attached volume keeps its files.
MEMORY_DB_PATH = Path(os.getenv("RAILWAY_VOLUME_MOUNT_PATH") or DATA_DIR) / "server_memory.sqlite3"
KNOWLEDGE_BASE = KB_PATH.read_text(encoding="utf-8")

# data/system_prompt.txt holds the bot's personality; {now}, {memory} and {recent} are filled in for every message.
SYSTEM_PROMPT = (
    (DATA_DIR / "system_prompt.txt").read_text(encoding="utf-8")
    .replace("{facts}", KNOWLEDGE_BASE)
    .replace("{model}", NVIDIA_MODEL)
)
