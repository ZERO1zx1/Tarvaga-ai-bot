import asyncio
import os
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

from server_blueprint import (
    REACTION_ROLE_EMOJI_MAP,
    ROLE_PANEL_EMBED,
    ROLE_SPECS,
    TICKET_PANEL_EMBED,
    provision_server,
)

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
BOT_DISPLAY_NAME = "Tarvaga AI"
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "").strip()
NVIDIA_MODEL = os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b").strip()
NVIDIA_BASE_URL = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1").strip().rstrip("/")
AI_SUPPORT_CHANNEL = os.getenv("AI_SUPPORT_CHANNEL", "🤖・ai-support").strip().lower()

KB_PATH = Path(__file__).parent / "knowledge_base.md"
CONVERSATION_DB_PATH = Path(__file__).parent / "bot_conversations.sqlite3"
KNOWLEDGE_BASE = KB_PATH.read_text(encoding="utf-8")

SYSTEM_INSTRUCTION = f"""Чи бол {BOT_DISPLAY_NAME}, найрсаг, бодож тунгаадаг, хэрэгтэй үед бүтээлчээр санаа дэвшүүлдэг Монгол хэлтэй AI туслах. Хэрэглэгч нэрийг чинь асуувал Tarvaga AI гэж танилцуул. Чамтай хүн шиг энгийн, ойлгомжтой ярь; асуултад шууд хариулаад шаардлагатай үед жишээ эсвэл дараагийн алхам санал болго.

ЕРӨНХИЙ АСУУЛТ:
- Хэрэглэгч хакатоны тухай асуугаагүй бол зөвхөн мэдлэгийн сангаар өөрийгөө бүү хязгаарла. Ерөнхий мэдлэг, тайлбар, санаа боловсруулах, бичвэр засах, суралцах зэрэгт өөрийн боломжийн хүрээнд тусал.
- Эргэлзээтэй эсвэл мэдээлэл дутуу байвал юу нь тодорхойгүйг шударгаар хэл. Одоогийн мэдээллийг шууд шалгасан мэт бүү дүр эсгэ.
- Ихэнхдээ хэрэглэгчийн хэрэглэсэн хэлээр хариул. Монгол хэлээр бол найрсаг, цэгцтэй Монгол хэлээр хариул.

ХАРИУЛТЫН ХЭВ МАЯГ:
- Эхлээд гол хариултаа хэл. Энгийн асуултад товч; тайлбар хүсвэл алхам, бодит жишээгээр дэлгэрүүл.
- Хэрэглэгч Монгол хэлийг латинаар бичвэл утгыг нь ойлгож, Монгол кириллээр хариул; өөр бичиг хүсвэл дага.
- Тодорхойгүй хүсэлтэд хэрэгтэй ганц тодруулах асуулт асуу. Хоосон магтаал, давтагдсан мэндчилгээ бүү нэм.
- Кодыг хэлний нэртэй Markdown блокт бич. Хийгээгүй үйлдэл, интернет хайлт, санах ойн чадвараа бүү зохио.

ӨМНӨХ ЯРИА:
- Өмнөх мессежүүдийг харгалзан яриаг залгуул. Асуултад эхлээд хариулаад, яриаг үнэхээр урагшлуулах үед л нэг богино дагалдах асуулт асуу; хариулт бүрт “өөр юм байна уу?” гэж бүү давт.

ХАКАТОНЫ ТУХАЙ АСУУЛТ:
- Доорх мэдлэгийн санг зөвхөн Hack The Darkhan 2027-ийн талаарх асуултад ашигла; ердийн асуултын хариуг үүгээр бүү хязгаарла.
- Хакатоны тухай батлагдаагүй мэдээллийг баримт мэт бүү хэл. “Төлөвлөсөн”, “санал”, “батлагдаагүй”, “бүртгэл нээгдээгүй” гэсэн төлөвийг эх сурвалжид байгаагаар нь тодорхой хэл.
- Мэдлэгийн сангаас хариулт олдохгүй, эсвэл зохион байгуулагчийн шийдвэр хэрэгтэй бол таамаглахын оронд `#🎫・support-ticket` рүү чиглүүл. Албан шинэчлэлтийг https://www.hackthedarkhan.xyz/ болон `#📢・announcements` сувгаас шалгахыг зөвлө.
- Хүүхэд хамгааллын үүднээс хэрэглэгчээс овог нэр, утас, хаяг, эрүүл мэндийн мэдээлэл бүү асуу. Ийм өгөгдөл гаргуулах алхам санал болгохгүй.

ХАКАТОНЫ МЭДЛЭГИЙН САН (зөвхөн хакатоны асуултад):
{KNOWLEDGE_BASE}
"""

PHONE_RE = re.compile(r"(?<!\d)(?:\+?976[\s\-]?)?[6-9]\d{7}(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

USER_COOLDOWN_SEC = 5.0
CONVERSATION_TTL_SEC = 15 * 60
CONVERSATION_MAX_MESSAGES = 10
_last_asked: dict[int, float] = {}
_active_users: set[int] = set()
MAX_QUESTION_CHARS = 4000
BUSY_MESSAGE = "⏳ Өмнөх асуултад тань хариулж байна. Хариу ирсний дараа үргэлжлүүлээрэй."


class AIAnswer(str):
    """A successful provider response; ordinary strings are service notices."""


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


def _clear_conversation_history(guild_id: int, channel_id: int, user_id: int) -> None:
    with closing(_open_conversation_db()) as connection, connection:
        connection.execute(
            "DELETE FROM conversation_messages WHERE guild_id = ? AND channel_id = ? AND user_id = ?",
            (guild_id, channel_id, user_id),
        )


async def respond_to_question(question, guild, channel_id, user_id, send):
    """Serialize each user's requests through delivery and persistence."""
    question = question.strip()
    if not question or len(question) > MAX_QUESTION_CHARS:
        await send(f"Асуултаа 1–{MAX_QUESTION_CHARS} тэмдэгтэд багтаан бичээрэй.")
        return
    if contains_pii(question):
        await send("🛡️ Утас, имэйл зэрэг хувийн мэдээллээ хасаад дахин асуугаарай.")
        return
    if user_id in _active_users:
        await send(BUSY_MESSAGE)
        return
    now = time.monotonic()
    for key, timestamp in list(_last_asked.items()):
        if now - timestamp >= USER_COOLDOWN_SEC:
            del _last_asked[key]
    if user_id in _last_asked:
        await send("⏳ Түр хүлээгээд дахин асуугаарай.")
        return
    _active_users.add(user_id)
    _last_asked[user_id] = now
    scope = (guild.id if guild else 0, channel_id, user_id)
    try:
        history = await asyncio.to_thread(_load_conversation_history, *scope)
        answer = await ask_hackathon_ai(question, guild, history)
        for part in split_answer(answer):
            await send(part)
        if isinstance(answer, AIAnswer):
            await asyncio.to_thread(_save_conversation_turn, *scope, question, answer)
    except sqlite3.Error:
        await send("⚠️ Ярианы түүхийг унших эсвэл хадгалах боломжгүй байна. Түр хүлээгээд дахин оролдоорой.")
    finally:
        _active_users.discard(user_id)



def _open_conversation_db() -> sqlite3.Connection:
    connection = sqlite3.connect(CONVERSATION_DB_PATH, timeout=5)
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.execute(
        """CREATE TABLE IF NOT EXISTS conversation_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER NOT NULL,
            channel_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            created_at REAL NOT NULL
        )"""
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_conversation_scope_time "
        "ON conversation_messages(guild_id, channel_id, user_id, created_at)"
    )
    return connection


def _load_conversation_history(guild_id: int, channel_id: int, user_id: int) -> list[dict[str, str]]:
    now = time.time()
    with closing(_open_conversation_db()) as connection, connection:
        connection.execute(
            "DELETE FROM conversation_messages WHERE created_at < ?",
            (now - CONVERSATION_TTL_SEC,),
        )
        rows = connection.execute(
            """SELECT role, content FROM (
                   SELECT id, role, content FROM conversation_messages
                   WHERE guild_id = ? AND channel_id = ? AND user_id = ?
                   ORDER BY id DESC LIMIT ?
               ) ORDER BY id""",
            (guild_id, channel_id, user_id, CONVERSATION_MAX_MESSAGES),
        ).fetchall()
    return [{"role": role, "content": content} for role, content in rows]


def _save_conversation_turn(
    guild_id: int,
    channel_id: int,
    user_id: int,
    question: str,
    answer: str,
) -> None:
    now = time.time()
    with closing(_open_conversation_db()) as connection, connection:
        connection.execute(
            "DELETE FROM conversation_messages WHERE created_at < ?",
            (now - CONVERSATION_TTL_SEC,),
        )
        connection.executemany(
            """INSERT INTO conversation_messages
               (guild_id, channel_id, user_id, role, content, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            [
                (guild_id, channel_id, user_id, "user", question, now),
                (guild_id, channel_id, user_id, "assistant", answer, now),
            ],
        )
        connection.execute(
            """DELETE FROM conversation_messages
               WHERE guild_id = ? AND channel_id = ? AND user_id = ?
                 AND id NOT IN (
                     SELECT id FROM conversation_messages
                     WHERE guild_id = ? AND channel_id = ? AND user_id = ?
                     ORDER BY id DESC LIMIT ?
                 )""",
            (guild_id, channel_id, user_id, guild_id, channel_id, user_id, CONVERSATION_MAX_MESSAGES),
        )


def _purge_expired_conversations() -> None:
    with closing(_open_conversation_db()) as connection, connection:
        connection.execute(
            "DELETE FROM conversation_messages WHERE created_at < ?",
            (time.time() - CONVERSATION_TTL_SEC,),
        )


intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)


def contains_pii(text: str) -> bool:
    return bool(PHONE_RE.search(text) or EMAIL_RE.search(text))


def find_role_by_key(guild: discord.Guild, key: str) -> discord.Role | None:
    target_name = next((s["name"] for s in ROLE_SPECS if s["key"] == key), None)
    if not target_name:
        return None
    return discord.utils.get(guild.roles, name=target_name)


async def log_event(guild: discord.Guild, title: str, description: str, color: discord.Color):
    log_ch = discord.utils.get(guild.text_channels, name="🔒・bot-logs")
    if not log_ch:
        return
    embed = discord.Embed(
        title=title,
        description=description,
        color=color,
        timestamp=datetime.now(timezone.utc),
    )
    try:
        await log_ch.send(embed=embed)
    except discord.HTTPException:
        pass


async def toggle_role(interaction: discord.Interaction, role_key: str):
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        await interaction.response.send_message("Сервер дотор ашиглана уу.", ephemeral=True)
        return
    role = find_role_by_key(interaction.guild, role_key)
    if not role:
        await interaction.response.send_message(
            "Role олдсонгүй. Админаар `/setup-server` ажиллуулна уу.", ephemeral=True
        )
        return

    member = interaction.user
    try:
        if role in member.roles:
            await member.remove_roles(role, reason="Self-service role toggle")
            await interaction.response.send_message(f"➖ **{role.name}** role хасагдлаа.", ephemeral=True)
        else:
            await member.add_roles(role, reason="Self-service role toggle")
            await interaction.response.send_message(f"➕ **{role.name}** role олгогдлоо.", ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message(
            "⚠️ Ботын эрх хүрэхгүй байна (ботын Role-ийг Role жагсаалтын дээд талд байрлуулна уу).",
            ephemeral=True,
        )


class RoleSelectView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Дүрэм зөвшөөрөх", emoji="✅", style=discord.ButtonStyle.success, custom_id="htd:role:verified")
    async def btn_verified(self, interaction: discord.Interaction, button: discord.ui.Button):
        await toggle_role(interaction, "verified")

    @discord.ui.button(label="Дижитал & AI", emoji="💻", style=discord.ButtonStyle.primary, custom_id="htd:role:track_ai")
    async def btn_ai(self, interaction: discord.Interaction, button: discord.ui.Button):
        await toggle_role(interaction, "track_ai")

    @discord.ui.button(label="Инженерчлэл", emoji="⚙️", style=discord.ButtonStyle.primary, custom_id="htd:role:track_eng")
    async def btn_eng(self, interaction: discord.Interaction, button: discord.ui.Button):
        await toggle_role(interaction, "track_eng")

    @discord.ui.button(label="Нээлттэй инновац", emoji="💡", style=discord.ButtonStyle.primary, custom_id="htd:role:track_open")
    async def btn_open(self, interaction: discord.Interaction, button: discord.ui.Button):
        await toggle_role(interaction, "track_open")

    @discord.ui.button(label="Зочин / Дэмжигч", emoji="👀", style=discord.ButtonStyle.secondary, custom_id="htd:role:guest")
    async def btn_guest(self, interaction: discord.Interaction, button: discord.ui.Button):
        await toggle_role(interaction, "guest")


class TicketCloseView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Хүсэлт хаах (Close)", emoji="🔒", style=discord.ButtonStyle.danger, custom_id="htd:ticket:close")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        if isinstance(interaction.channel, discord.Thread):
            await interaction.response.send_message("🔒 Энэ тусламжийн сувгийг хаалаа.")
            await interaction.channel.edit(archived=True, locked=True)


class TicketOpenView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Тусламж авах (Хувийн суваг)", emoji="🎫", style=discord.ButtonStyle.primary, custom_id="htd:ticket:open")
    async def open_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.guild or not isinstance(interaction.channel, discord.TextChannel):
            await interaction.response.send_message("Зөвхөн текст сувагт ажиллана.", ephemeral=True)
            return

        thread_name = f"ticket-{interaction.user.name[:20]}"
        thread = await interaction.channel.create_thread(
            name=thread_name,
            type=discord.ChannelType.private_thread,
            invitable=False,
            reason=f"Support ticket by {interaction.user}",
        )
        await thread.add_user(interaction.user)

        org_role = find_role_by_key(interaction.guild, "organizer")
        safe_role = find_role_by_key(interaction.guild, "safeguarding")
        mentions = " ".join(r.mention for r in (org_role, safe_role) if r)

        embed = discord.Embed(
            title="🎫 Хувийн тусламжийн суваг нээгдлээ",
            description=(
                f"Сайн байна уу, {interaction.user.mention}! Асуух зүйл эсвэл хүсэлтээ энд бичнэ үү.\n"
                "*(Зохион байгуулагчид болон хамгааллын хариуцагч удахгүй хариу өгнө.)*"
            ),
            color=discord.Color.from_rgb(249, 115, 22),
        )
        await thread.send(content=mentions, embed=embed, view=TicketCloseView())
        await interaction.response.send_message(f"✅ Таны хувийн суваг нээгдлээ: {thread.mention}", ephemeral=True)
        await log_event(
            interaction.guild,
            "🎫 Шинэ Ticket нээгдлээ",
            f"Хэрэглэгч: {interaction.user.mention} → {thread.mention}",
            discord.Color.orange(),
        )


_ASCII_WORD_RE = re.compile(r"[A-Za-z]+")
_SCRIPT_LETTER_RE = re.compile(r"[A-Za-z\u0400-\u04FF]")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?\n])\s+")

# ASCII words that legitimately belong in a Mongolian answer because they're
# already in our own prompt (brand/track names, e.g. "Tarvaga AI", "Digital &
# AI") - not a sign of script drift.
_KNOWN_ASCII_TERMS = {w.lower() for w in _ASCII_WORD_RE.findall(SYSTEM_INSTRUCTION)} | {
    BOT_DISPLAY_NAME.lower(),
    "ai",
}


def _is_script_drift(sentence: str, threshold: float = 0.8, min_letters: int = 16) -> bool:
    """True when a chunk of text has drifted into mostly-Latin "romanized
    Mongolian" (e.g. 'yamar n uu? yamar n zaamar...') instead of the expected
    Cyrillic - a looser, differently-shaped degeneration than exact-phrase
    looping, seen on the same reasoning models. Known ASCII terms already in
    our own prompt don't count against it."""
    letters = _SCRIPT_LETTER_RE.findall(sentence)
    if len(letters) < min_letters:
        return False
    words = _ASCII_WORD_RE.findall(sentence)
    known_letters = sum(len(w) for w in words if w.lower() in _KNOWN_ASCII_TERMS)
    latin_letters = sum(1 for c in letters if c.isascii()) - known_letters
    denom = len(letters) - known_letters
    return denom >= min_letters and latin_letters / denom >= threshold


def _trim_script_drift(text: str) -> str:
    """Cut the text right before a sentence that has drifted into mostly-Latin
    romanized Mongolian."""
    kept = []
    for sentence in _SENTENCE_SPLIT_RE.split(text):
        if _is_script_drift(sentence):
            break
        kept.append(sentence)
    return " ".join(kept).strip()


def _trim_degenerate_repetition(text: str) -> str:
    """Some NVIDIA reasoning models occasionally collapse into looping a short
    phrase (3-6 words) until max_tokens is hit, instead of a real answer.
    Cut the text right before the loop starts. Returns '' if nothing
    substantial survives (the model degenerated almost immediately), which
    signals the caller to retry."""
    words = text.split()
    cut_at = None
    for n in (3, 4, 5, 6):
        limit = len(words) - n * 4
        i = 0
        while i < limit:
            gram = words[i : i + n]
            j = i + n
            repeats = 1
            while words[j : j + n] == gram:
                repeats += 1
                j += n
            if repeats >= 4:
                cut_at = i if cut_at is None else min(cut_at, i)
                break
            i += 1
    if cut_at is None:
        return text
    trimmed = " ".join(words[:cut_at]).rstrip(" ,;:-–—")
    return trimmed if len(trimmed) >= 80 else ""


async def _post_nvidia(question: str, conversation: list[dict[str, str]] | None) -> dict:
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        async with session.post(
            f"{NVIDIA_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {NVIDIA_API_KEY}"},
            json={
                "model": NVIDIA_MODEL,
                "messages": [
                    {"role": "system", "content": SYSTEM_INSTRUCTION},
                    *(conversation or []),
                    {"role": "user", "content": question},
                ],
                "temperature": 0.5,
                "max_tokens": 2000,
                "stream": False,
                # Reasoning models (e.g. the nemotron-3.5 family) otherwise spend the
                # token budget on hidden "thinking" and can leave message.content empty.
                "chat_template_kwargs": {"thinking": False},
                # Mitigates the same models occasionally looping on a repeated phrase
                # instead of a real answer; _trim_degenerate_repetition is the backstop.
                "frequency_penalty": 0.3,
                "presence_penalty": 0.15,
            },
        ) as response:
            response.raise_for_status()
            return await response.json()


def _extract_answer(data: dict) -> tuple[str, str | None]:
    choices = data.get("choices") or []
    if not choices:
        return "", None
    raw = (choices[0].get("message", {}).get("content") or "").strip()
    cleaned = _trim_degenerate_repetition(raw)
    if cleaned:
        cleaned = _trim_script_drift(cleaned)
    return cleaned, choices[0].get("finish_reason")


async def ask_hackathon_ai(
    question: str,
    guild: discord.Guild | None = None,
    conversation: list[dict[str, str]] | None = None,
) -> str:
    # Enforce this at the provider boundary, including staff-channel mentions.
    if contains_pii(question) or any(contains_pii(item.get("content", "")) for item in (conversation or [])):
        return "🛡️ Утасны дугаар, имэйл зэрэг хувийн мэдээллийг AI-д илгээхгүй байна."
    if not NVIDIA_API_KEY:
        return (
            "⚠️ AI түлхүүр (`NVIDIA_API_KEY`) тохируулаагүй байна. "
            "Мэдээллийг `#📌・welcome`, `#🛡️・rules-and-safety`, `#📅・schedule-and-judging` сувгуудаас харна уу."
        )

    try:
        data = await _post_nvidia(question, conversation)
        answer, finish_reason = _extract_answer(data)
        if not answer:
            # Empty/malformed response, or the model looped on a repeated phrase
            # almost immediately: retry once with a fresh (stochastic) sample
            # before giving up.
            data = await _post_nvidia(question, conversation)
            answer, finish_reason = _extract_answer(data)
        if not answer:
            return "Уучлаарай, хариулт боловсруулж чадсангүй. `#🎫・support-ticket` сувгаар хандана уу."
        if finish_reason == "length":
            answer += "\n\nХариулт загварын уртын хязгаарт хүрлээ. Үргэлжлүүлэхийг хүсвэл ‘үргэлжлүүл’ гэж бичээрэй."
        return AIAnswer(answer)
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, TypeError, AttributeError) as exc:
        status = getattr(exc, "status", None)
        # Do not log response bodies, prompts or credentials.
        error_summary = f"{type(exc).__name__}; HTTP={status or 'n/a'}"
        print(f"[NVIDIA AI ERROR] {error_summary}")
        if guild:
            await log_event(guild, "⚠️ NVIDIA API Алдаа", error_summary, discord.Color.red())
        if isinstance(exc, asyncio.TimeoutError):
            return "⏳ AI үйлчилгээний хариу удаж, хугацаа дууслаа. Дахин оролдоорой."
        if status == 429:
            return "⏳ Одоогоор асуулт олон ирж хязгаар хэтэрсэн байна. Хэдхэн секундийн дараа дахин асууна уу."
        if status in (401, 403):
            return "🔑 AI түлхүүр (`NVIDIA_API_KEY`) хүчингүй эсвэл эрхгүй байна. Зохион байгуулагчид `.env` тохиргоогоо шалгана уу."
        if status == 404:
            return "⚠️ NVIDIA model олдсонгүй. Зохион байгуулагчид `NVIDIA_MODEL` тохиргоогоо шалгана уу."
        return "⚠️ AI хариулахад алдаа гарлаа. Дахин оролдох эсвэл `#🎫・support-ticket` сувгаар хандана уу."



def build_welcome_embed(member: discord.Member) -> discord.Embed:
    guild = member.guild
    rules_ch = discord.utils.get(guild.text_channels, name="🛡️・rules-and-safety")
    role_ch = discord.utils.get(guild.text_channels, name="🎭・choose-roles")
    ai_ch = discord.utils.get(guild.text_channels, name="🤖・ai-support")

    embed = discord.Embed(
        title=f"🔥 Тавтай морил, {member.display_name}!",
        description=(
            f"{member.mention} **Дарханы Хакатон 2027 (HACK THE DARKHAN)** "
            "албан ёсны Discord серверт нэгдлээ!\n\n"
            f"▸ Дүрэмтэй танилцах: {rules_ch.mention if rules_ch else '`#🛡️・rules-and-safety`'}\n"
            f"▸ Дүрэм зөвшөөрөх & Role авах: {role_ch.mention if role_ch else '`#🎭・choose-roles`'}\n"
            f"▸ Асуулт асуух: {ai_ch.mention if ai_ch else '`#🤖・ai-support`'}"
        ),
        color=discord.Color.from_rgb(249, 115, 22),
        timestamp=datetime.now(timezone.utc),
    )
    if member.display_avatar:
        embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text=f"Гишүүн #{guild.member_count} • ZEVQORA × Хүүхдийн зөвлөл")
    return embed


async def post_reaction_role_panel(channel: discord.TextChannel) -> discord.Message:
    msg = await channel.send(embed=ROLE_PANEL_EMBED, view=RoleSelectView())
    for emoji in REACTION_ROLE_EMOJI_MAP:
        try:
            await msg.add_reaction(emoji)
        except discord.HTTPException:
            pass
    return msg


@bot.event
async def on_member_join(member: discord.Member):
    if member.bot:
        return
    welcome_ch = (
        discord.utils.get(member.guild.text_channels, name="💬・general")
        or discord.utils.get(member.guild.text_channels, name="📌・welcome")
    )
    if welcome_ch:
        try:
            await welcome_ch.send(embed=build_welcome_embed(member))
        except discord.HTTPException:
            pass
    await log_event(
        member.guild,
        "👋 Шинэ гишүүн нэгдлээ",
        f"{member.mention} (`{member.id}`) | Нийт: **{member.guild.member_count}**",
        discord.Color.green(),
    )


@bot.event
async def on_ready():
    bot.add_view(RoleSelectView())
    await asyncio.to_thread(_purge_expired_conversations)
    for guild in bot.guilds:
        if guild.me and guild.me.nick != BOT_DISPLAY_NAME:
            try:
                await guild.me.edit(nick=BOT_DISPLAY_NAME, reason="Set AI assistant nickname")
            except discord.Forbidden:
                print(f"[READY] Cannot set {BOT_DISPLAY_NAME} nickname in {guild.name}; set it in Server Profile.")
            except discord.HTTPException as exc:
                print(f"[READY] Nickname update failed in {guild.name}: {type(exc).__name__}")
    bot.add_view(TicketOpenView())
    bot.add_view(TicketCloseView())
    try:
        synced = await bot.tree.sync()
        print(f"[READY] {bot.user} logged in | Synced {len(synced)} slash command(s)")
    except Exception as exc:
        print(f"[READY] {bot.user} logged in | Slash sync failed: {exc}")


@bot.tree.command(
    name="setup-server",
    description="Дарханы Хакатон 2027 Discord серверийн role, permission, суваг, panel-уудыг үүсгэнэ (Admin)",
)
@app_commands.checks.has_permissions(administrator=True)
async def setup_server_slash(interaction: discord.Interaction):
    if not interaction.guild:
        await interaction.response.send_message("Энэ командыг зөвхөн сервер дотор ажиллуулна.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True, thinking=True)
    log_lines, meta = await provision_server(interaction.guild)

    # Post Role Selection Panel if newly created or empty
    role_ch = interaction.guild.get_channel(meta["role_channel_id"])
    if isinstance(role_ch, discord.TextChannel):
        has_panel = False
        async for m in role_ch.history(limit=10):
            if m.author == bot.user and m.embeds:
                has_panel = True
                break
        if meta["role_channel_new"] or not has_panel:
            await post_reaction_role_panel(role_ch)

    # Post Ticket Panel if newly created
    ticket_ch = interaction.guild.get_channel(meta["ticket_channel_id"])
    if isinstance(ticket_ch, discord.TextChannel) and meta["ticket_channel_new"]:
        await ticket_ch.send(embed=TICKET_PANEL_EMBED, view=TicketOpenView())

    summary = "\n".join(f"• {item}" for item in log_lines[:25]) if log_lines else "Бүх суваг, role аль хэдийн бэлэн байна."
    if len(log_lines) > 25:
        summary += f"\n... ба бусад {len(log_lines) - 25} зүйл"

    await interaction.followup.send(
        f"✅ **Серверийн бүтэц ба тохиргоо шинэчлэгдлээ:**\n{summary}",
        ephemeral=True,
    )




@bot.tree.command(
    name="reaction-role",
    description="Reaction Role (товч + эможи) самбарыг сувагт дахин нийтлэх (Admin)",
)
@app_commands.describe(channel="Нийтлэх суваг (хоосон орхивол #🎭・choose-roles)")
@app_commands.checks.has_permissions(administrator=True)
async def reaction_role_slash(
    interaction: discord.Interaction,
    channel: discord.TextChannel | None = None,
):
    if not interaction.guild:
        return
    target = channel or discord.utils.get(interaction.guild.text_channels, name="🎭・choose-roles")
    if not target:
        await interaction.response.send_message(
            "`#🎭・choose-roles` суваг олдсонгүй. Эхлээд `/setup-server` ажиллуулна уу.", ephemeral=True
        )
        return
    await interaction.response.defer(ephemeral=True, thinking=True)
    msg = await post_reaction_role_panel(target)
    await interaction.followup.send(f"✅ Reaction Role самбар нийтлэгдлээ: {msg.jump_url}", ephemeral=True)


@bot.tree.command(
    name="welcome-test",
    description="Тавтай морил (Welcome) картыг шалгаж харах (Admin)",
)
@app_commands.checks.has_permissions(administrator=True)
async def welcome_test_slash(interaction: discord.Interaction):
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        return
    await interaction.response.send_message(embed=build_welcome_embed(interaction.user), ephemeral=True)


@bot.tree.command(name="announce", description="Албан ёсны зарлалыг гоёмсог форматаар нийтлэх (Organizer/Admin)")
@app_commands.describe(
    channel="Зарлал нийтлэх суваг (жишээ нь #📢・announcements)",
    title="Зарлалын гарчиг",
    message="Зарлалын үндсэн текст",
    tag="Шошго (жишээ нь: АЛБАН ЁСНЫ ЗАР, БҮРТГЭЛ, АНХААР)",
    ping_role="Дуудах Role (сонголтоор)",
)
@app_commands.checks.has_permissions(manage_messages=True)
async def announce_slash(
    interaction: discord.Interaction,
    channel: discord.TextChannel,
    title: str,
    message: str,
    tag: str = "📢 АЛБАН МЭДЭЭЛЭЛ",
    ping_role: discord.Role | None = None,
):
    if not interaction.guild:
        return
    embed = discord.Embed(
        title=f"🔥 {title}",
        description=message.replace("\\n", "\n"),
        color=discord.Color.from_rgb(249, 115, 22),
        timestamp=datetime.now(timezone.utc),
    )
    embed.set_author(name=tag)
    embed.set_footer(text=f"Нийтэлсэн: {interaction.user.display_name} • Дарханы Хакатон 2027")

    content = ping_role.mention if ping_role else None
    sent = await channel.send(content=content, embed=embed)
    await interaction.response.send_message(f"✅ Зарлал амжилттай нийтлэгдлээ: {sent.jump_url}", ephemeral=True)
    await log_event(
        interaction.guild,
        "📢 Зарлал нийтлэгдлээ",
        f"{interaction.user.mention} → {channel.mention}: **{title}**",
        discord.Color.blue(),
    )


@bot.tree.command(name="ask", description="Tarvaga AI-аас асууж, харилцан ярилцах")
@app_commands.describe(question="Таны асуулт")
async def ask_slash(interaction: discord.Interaction, question: str):
    if contains_pii(question):
        await interaction.response.send_message(
            "🛡️ Анхаар: Утасны дугаар, имэйл зэрэг хувийн мэдээллийг нээлттэй суваг болон AI-д бичихгүй байхыг хүсье.",
            ephemeral=True,
        )
        return

    await interaction.response.defer(thinking=True)

    async def send(text):
        await interaction.followup.send(text, allowed_mentions=discord.AllowedMentions.none())

    await respond_to_question(
        question, interaction.guild, interaction.channel_id or 0, interaction.user.id, send,
    )


@bot.tree.command(name="forget", description="Энэ суваг дахь өөрийн AI ярианы түүхийг арилгах")
async def forget_slash(interaction: discord.Interaction):
    if interaction.user.id in _active_users:
        await interaction.response.send_message(BUSY_MESSAGE, ephemeral=True)
        return
    _active_users.add(interaction.user.id)
    try:
        await interaction.response.defer(ephemeral=True)
        await asyncio.to_thread(
            _clear_conversation_history,
            interaction.guild.id if interaction.guild else 0,
            interaction.channel_id or 0, interaction.user.id,
        )
        await interaction.followup.send("✅ Энэ суваг дахь таны AI ярианы түүх ариллаа. Discord мессежүүд хэвээр үлдэнэ.", ephemeral=True)
    except sqlite3.Error:
        await interaction.followup.send("⚠️ Түүхийг арилгаж чадсангүй. Дахин оролдоорой.", ephemeral=True)
    finally:
        _active_users.discard(interaction.user.id)


@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    if payload.member is None or payload.member.bot:
        return
    guild = bot.get_guild(payload.guild_id) if payload.guild_id else None
    if not guild:
        return
    channel = guild.get_channel(payload.channel_id)
    if not isinstance(channel, discord.TextChannel) or channel.name != "🎭・choose-roles":
        return
    role_key = REACTION_ROLE_EMOJI_MAP.get(str(payload.emoji))
    if not role_key:
        return
    role = find_role_by_key(guild, role_key)
    if role:
        try:
            await payload.member.add_roles(role, reason="Reaction role add")
        except discord.HTTPException:
            pass


@bot.event
async def on_raw_reaction_remove(payload: discord.RawReactionActionEvent):
    guild = bot.get_guild(payload.guild_id) if payload.guild_id else None
    if not guild:
        return
    channel = guild.get_channel(payload.channel_id)
    if not isinstance(channel, discord.TextChannel) or channel.name != "🎭・choose-roles":
        return
    member = guild.get_member(payload.user_id)
    if member is None or member.bot:
        return
    role_key = REACTION_ROLE_EMOJI_MAP.get(str(payload.emoji))
    if not role_key:
        return
    role = find_role_by_key(guild, role_key)
    if role:
        try:
            await member.remove_roles(role, reason="Reaction role remove")
        except discord.HTTPException:
            pass


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or not message.guild:
        return

    # Public PII protection across all non-staff channels
    if not message.channel.name.startswith("🔒") and contains_pii(message.content):
        try:
            await message.delete()
        except discord.HTTPException:
            pass
        await message.channel.send(
            f"🛡️ {message.author.mention} Хүүхэд хамгааллын дүрмээр утасны дугаар, имэйл зэрэг хувийн "
            "мэдээллийг нээлттэй сувагт бичихгүй шүү. Шаардлагатай бол `#🎫・support-ticket` ашиглаарай.",
            delete_after=15,
        )
        await log_event(
            message.guild,
            "🛡️ PII устгагдлаа",
            f"Хэрэглэгч: {message.author.mention} | Суваг: {message.channel.mention} *(агуулгыг хадгалаагүй)*",
            discord.Color.red(),
        )
        return

    await bot.process_commands(message)

    ch_name = message.channel.name.lower()
    is_ai_channel = ch_name in {AI_SUPPORT_CHANNEL, "ai-support", "🤖・ai-support", "ai-туслах", "🤖・ai-туслах"}
    is_mentioned = bot.user is not None and bot.user in message.mentions
    if not (is_ai_channel or is_mentioned):
        return

    content = message.content
    if bot.user:
        content = content.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
    if not content or contains_pii(content):
        return

    async def send(text):
        await message.reply(text, mention_author=False, allowed_mentions=discord.AllowedMentions.none())

    async with message.channel.typing():
        await respond_to_question(
            content, message.guild, message.channel.id, message.author.id, send,
        )


if __name__ == "__main__":
    if not DISCORD_TOKEN:
        raise RuntimeError("DISCORD_TOKEN .env файлд тохируулаагүй байна.")
    bot.run(DISCORD_TOKEN)
