import asyncio
import re
from datetime import datetime, timedelta, timezone

import aiohttp
import discord

from src.config import BOT_DISPLAY_NAME, KNOWLEDGE_BASE, NVIDIA_API_KEY, NVIDIA_BASE_URL, NVIDIA_MODEL, SYSTEM_PROMPT
from src.discord_utils import log_event
from src.latin import has_glued_scripts, to_cyrillic
from src.privacy import contains_pii

_MAX_AI_ATTEMPTS = 3
_RATE_LIMIT_WAITS = (2, 5)  # seconds to wait when NVIDIA says too many questions came at once
_ULAANBAATAR = timezone(timedelta(hours=8))
_WEEKDAYS = ("Даваа", "Мягмар", "Лхагва", "Пүрэв", "Баасан", "Бямба", "Ням")

# Making the model read the message before it answers is what lets it understand
# Latin-script Mongolian, jokes and short follow-ups.
_READ_FIRST = (
    "\n\n(Before replying, write <meaning>what the message says in correct Cyrillic, or in English if it is written in English; "
    "what the person wants and their mood; the language to reply in</meaning>. After </meaning> write only your reply.)"
)
_ASCII_WORD_RE = re.compile(r"[A-Za-z]+")
_SCRIPT_LETTER_RE = re.compile(r"[A-Za-z\u0400-\u04FF]")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?\n])\s+")
_CODE_OR_URL_RE = re.compile(r"```.*?(?:```|$)|`[^`\n]*`|https?://\S+", re.DOTALL)
_ENGLISH_WORD_RE = re.compile(
    r"\b(?:the|is|are|to|of|and|for|with|you|your|it|this|that|can|from|will)\b", re.IGNORECASE
)

# Latin words that belong in a Mongolian answer because our own facts use them.
_KNOWN_ASCII_TERMS = {w.lower() for w in _ASCII_WORD_RE.findall(KNOWLEDGE_BASE)} | {
    BOT_DISPLAY_NAME.lower(),
    "ai",
}


class AIAnswer(str):
    """A successful provider response; ordinary strings are service notices."""


def _with_reading_help(message: str) -> str:
    """The message as the model gets it: with its Cyrillic spelling and the request to read it first."""
    spelled = to_cyrillic(message)
    hint = f"\n\n(The same message spelled in Cyrillic; ignore how English words look there: {spelled})" if spelled else ""
    return message + hint + _READ_FIRST


def _clock(today: datetime) -> str:
    """Today and tomorrow with Mongolian weekday names, which the model gets wrong when it works them out itself."""
    tomorrow = today + timedelta(days=1)
    return (
        f"{today:%Y-%m-%d %H:%M}, {_WEEKDAYS[today.weekday()]} гараг ({today:%A}), Ulaanbaatar time. "
        f"Tomorrow is {tomorrow:%Y-%m-%d}, {_WEEKDAYS[tomorrow.weekday()]} гараг ({tomorrow:%A})"
    )


def _system_prompt(guild: discord.Guild | None, notes: str = "", recent: str = "") -> str:
    place = f"Server: {guild.name} (guild ID {guild.id})" if guild else "A private chat"
    now = f"- {_clock(datetime.now(_ULAANBAATAR))}\n- {place}"
    prompt = SYSTEM_PROMPT.replace("{now}", now)
    return prompt.replace("{memory}", notes or "(nothing yet)").replace("{recent}", recent or "(none that you can see)")


def _visible_reply(text: str) -> str:
    """Drop the <meaning> part the model writes to itself; '' if it never finished it."""
    head, closed, rest = text.partition("</meaning>")
    reply = (rest if closed else head).strip()
    return "" if "<meaning>" in reply else reply


def _has_script_drift(text: str) -> bool:
    """True if a sentence outside code is romanized Mongolian rather than Cyrillic or English."""
    prose = _CODE_OR_URL_RE.sub(" ", text)
    if len({w.lower() for w in _ENGLISH_WORD_RE.findall(prose)}) >= 3:
        return False
    for sentence in _SENTENCE_SPLIT_RE.split(prose):
        if _ENGLISH_WORD_RE.search(sentence):
            continue
        letters = _SCRIPT_LETTER_RE.findall(sentence)
        known = sum(len(w) for w in _ASCII_WORD_RE.findall(sentence) if w.lower() in _KNOWN_ASCII_TERMS)
        latin = sum(c.isascii() for c in letters) - known
        total = len(letters) - known
        if total >= 16 and latin / total >= 0.8:
            return True
    return False


def _trim_degenerate_repetition(text: str) -> str:
    """Cut text where a 3-12 word phrase starts looping; '' if under 80 chars survive."""
    spans = [m.span() for m in re.finditer(r"\S+", text)]
    words = [text[start:end] for start, end in spans]
    loops = [
        i
        for n in range(3, 13)
        for i in range(len(words) - 4 * n + 1)
        if words[i : i + n] * 4 == words[i : i + 4 * n]
    ]
    if not loops:
        return text
    trimmed = text[: spans[min(loops)][0]].rstrip(" \n,;:-–—")
    return trimmed if len(trimmed) >= 80 else ""


async def _post_nvidia(messages: list[dict[str, str]]) -> dict:
    request = {
        "model": NVIDIA_MODEL,
        "messages": messages,
        "temperature": 0.5,
        "top_p": 0.8,  # Qwen's recommended setting; without it digits and letters sometimes go missing.
        "max_tokens": 2000,
        "stream": False,
        # Hidden reasoning can otherwise use up max_tokens and leave message.content empty.
        # Qwen reads "enable_thinking", Nemotron reads "thinking".
        "chat_template_kwargs": {"thinking": False, "enable_thinking": False},
    }
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        for wait in (*_RATE_LIMIT_WAITS, None):
            async with session.post(
                f"{NVIDIA_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {NVIDIA_API_KEY}"},
                json=request,
            ) as response:
                if response.status != 429 or wait is None:
                    response.raise_for_status()
                    return await response.json()
            await asyncio.sleep(wait)


def _extract_answer(data: dict) -> tuple[str, str | None]:
    choices = data.get("choices") or []
    if not choices:
        return "", None
    return _visible_reply(choices[0].get("message", {}).get("content") or ""), choices[0].get("finish_reason")


async def ask_ai(messages: list[dict[str, str]]) -> str:
    """The model's plain answer, for the bot's own work rather than a reply to someone."""
    text, _ = _extract_answer(await _post_nvidia(messages))
    return _trim_degenerate_repetition(text)


async def ask_hackathon_ai(
    question: str,
    guild: discord.Guild | None = None,
    conversation: list[dict[str, str]] | None = None,
    notes: str = "",
    recent: str = "",
) -> str:
    # Enforce this at the provider boundary, including staff-channel mentions.
    if contains_pii(question) or any(contains_pii(item.get("content", "")) for item in (conversation or [])):
        return "🛡️ Утасны дугаар, имэйл зэрэг хувийн мэдээллийг AI-д илгээхгүй байна."
    if not NVIDIA_API_KEY:
        return (
            "⚠️ AI түлхүүр (`NVIDIA_API_KEY`) тохируулаагүй байна. "
            "Мэдээллийг `#📌・welcome`, `#🛡️・rules-and-safety`, `#📅・schedule-and-judging` сувгуудаас харна уу."
        )

    messages = [
        {"role": "system", "content": _system_prompt(guild, notes, recent)},
        *(conversation or []),
        {"role": "user", "content": _with_reading_help(question)},
    ]
    try:
        answer, finish_reason = "", None
        for _ in range(_MAX_AI_ATTEMPTS):
            raw, raw_finish = _extract_answer(await _post_nvidia(messages))
            usable = _trim_degenerate_repetition(raw)
            if usable and usable == raw and not _has_script_drift(raw) and not has_glued_scripts(raw):
                answer, finish_reason = raw, raw_finish
                break
            # Kept only as a last resort in case every attempt goes wrong.
            if len(usable) > len(answer):
                answer, finish_reason = usable, raw_finish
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
