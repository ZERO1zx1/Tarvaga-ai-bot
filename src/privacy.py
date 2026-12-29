import re

PHONE_RE = re.compile(r"(?<!\d)(?:\+?976[\s\-]?)?[6-9]\d{7}(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def contains_pii(text: str) -> bool:
    return bool(PHONE_RE.search(text) or EMAIL_RE.search(text))
