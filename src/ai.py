import asyncio
import re

import aiohttp
import discord

from src.config import BOT_DISPLAY_NAME, NVIDIA_API_KEY, NVIDIA_BASE_URL, NVIDIA_MODEL, SYSTEM_INSTRUCTION
from src.discord_utils import log_event
from src.privacy import contains_pii

_MAX_AI_ATTEMPTS = 3
_ASCII_WORD_RE = re.compile(r"[A-Za-z]+")
_SCRIPT_LETTER_RE = re.compile(r"[A-Za-z\u0400-\u04FF]")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?\n])\s+")
_CODE_OR_URL_RE = re.compile(r"```.*?(?:```|$)|`[^`\n]*`|https?://\S+", re.DOTALL)
_ENGLISH_WORD_RE = re.compile(
    r"\b(?:the|is|are|to|of|and|for|with|you|your|it|this|that|can|from|will)\b", re.IGNORECASE
)

# Latin words that belong in a Mongolian answer because our own prompt uses them.
_KNOWN_ASCII_TERMS = {w.lower() for w in _ASCII_WORD_RE.findall(SYSTEM_INSTRUCTION)} | {
    BOT_DISPLAY_NAME.lower(),
    "ai",
}


class AIAnswer(str):
    """A successful provider response; ordinary strings are service notices."""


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
                # Hidden reasoning can otherwise use up max_tokens and leave message.content empty.
                "chat_template_kwargs": {"thinking": False},
                # Lowers how often the model loops; _trim_degenerate_repetition catches the rest.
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
    return (choices[0].get("message", {}).get("content") or "").strip(), choices[0].get("finish_reason")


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
        answer, finish_reason = "", None
        for _ in range(_MAX_AI_ATTEMPTS):
            raw, raw_finish = _extract_answer(await _post_nvidia(question, conversation))
            usable = _trim_degenerate_repetition(raw)
            if usable and usable == raw and not _has_script_drift(raw):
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
