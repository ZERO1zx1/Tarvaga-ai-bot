import asyncio
import sqlite3
import time

from src.ai import AIAnswer, ask_ai, ask_hackathon_ai
from src.config import MEMORY_DB_PATH
from src.conversations import load_history, save_turn
from src.privacy import contains_pii
from src.server_memory import ServerMemory

USER_COOLDOWN_SEC = 5.0
MAX_QUESTION_CHARS = 4000
BUSY_MESSAGE = "⏳ Өмнөх асуултад тань хариулж байна. Хариу ирсний дараа үргэлжлүүлээрэй."
_last_asked: dict[int, float] = {}
active_users: set[int] = set()
server_memory = ServerMemory(MEMORY_DB_PATH, ask_ai)


def split_answer(text: str, limit: int = 1900) -> list[str]:
    parts = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit + 1)
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit + 1)
        if cut < limit // 2:
            cut = limit
        parts.append(text[:cut])
        text = text[cut:]
    if text:
        parts.append(text)
    return parts


async def respond_to_question(question, guild, channel_id, user_id, send, recent=""):
    """Serialize each user's requests through delivery and persistence."""
    question = question.strip()
    if not question or len(question) > MAX_QUESTION_CHARS:
        await send(f"Асуултаа 1–{MAX_QUESTION_CHARS} тэмдэгтэд багтаан бичээрэй.")
        return
    if contains_pii(question):
        await send("🛡️ Утас, имэйл зэрэг хувийн мэдээллээ хасаад дахин асуугаарай.")
        return
    if user_id in active_users:
        await send(BUSY_MESSAGE)
        return
    now = time.monotonic()
    for key, timestamp in list(_last_asked.items()):
        if now - timestamp >= USER_COOLDOWN_SEC:
            del _last_asked[key]
    if user_id in _last_asked:
        await send("⏳ Түр хүлээгээд дахин асуугаарай.")
        return
    active_users.add(user_id)
    _last_asked[user_id] = now
    scope = (guild.id if guild else 0, channel_id, user_id)
    try:
        history = await asyncio.to_thread(load_history, *scope)
        notes = await server_memory.notes_for(guild)
        answer = await ask_hackathon_ai(question, guild, history, notes, recent)
        for part in split_answer(answer):
            await send(part)
        if isinstance(answer, AIAnswer):
            await asyncio.to_thread(save_turn, *scope, question, answer)
    except sqlite3.Error:
        await send("⚠️ Ярианы түүхийг унших эсвэл хадгалах боломжгүй байна. Түр хүлээгээд дахин оролдоорой.")
    finally:
        active_users.discard(user_id)
