"""Spells Mongolian typed in Latin letters in Cyrillic, e.g. "xvn shig" -> "хүн шиг".

The model misreads Latin-script Mongolian, so it gets this spelling next to the original message.
"""
import re

_WORD_RE = re.compile(r"[a-z]+")
_CODE_OR_LINK_RE = re.compile(r"https?://\S+|```.*?```|`[^`]*`|<[^>]*>", re.DOTALL)
_ENGLISH_RE = re.compile(
    r"\b(?:the|is|are|to|of|and|for|with|you|your|it|this|that|can|from|will|what|how|when|where|why|do|does|i|my|should)\b"
)
_PAIRS = {"sh": "ш", "ch": "ч", "ts": "ц", "kh": "х", "ya": "я", "yo": "ё", "yu": "ю", "ye": "е"}
_LETTERS = dict(zip("abcdefghijklmnopqrstuwxyz", "абцдэфгхижклмнопчрстувхйз"))
# Chat shorthand, and common words whose o/u can't be told from the other vowels.
_WORDS = {
    "yg": "яг", "ym": "юм", "yum": "юм", "yu": "юу", "yaj": "яаж", "ymar": "ямар", "ymr": "ямар", "n": "нь", "ny": "нь",
    "bn": "байна", "bna": "байна", "bnu": "байна уу", "bga": "байгаа", "bgaa": "байгаа", "bh": "байх", "bhgui": "байхгүй",
    "sn": "сайн", "snu": "сайн уу", "zgr": "зүгээр", "say": "сая", "shu": "шүү", "shuu": "шүү", "shdee": "шүү дээ",
    "gj": "гэж", "gd": "гээд", "gsn": "гэсэн", "tgd": "тэгээд", "tgeed": "тэгээд", "tgvel": "тэгвэл", "tgvl": "тэгвэл",
    "chn": "чинь", "chine": "чинь", "mn": "минь", "ugui": "үгүй", "hun": "хүн", "xun": "хүн", "hunii": "хүний", "xunii": "хүний",
    "odor": "өдөр", "udur": "өдөр", "unuudur": "өнөөдөр", "onoodor": "өнөөдөр", "ogoh": "өгөх", "ogox": "өгөх", "ugch": "өгч",
    "ogch": "өгч", "ogooch": "өгөөч", "ugooch": "өгөөч", "ogooroi": "өгөөрөй", "mungu": "мөнгө", "mongo": "мөнгө",
    "tusul": "төсөл", "tosol": "төсөл", "tusluu": "төслөө", "tosloo": "төслөө", "ser": "сэр (сэрэх)",
}


def _spell(match: re.Match) -> str:
    word = match.group()
    if word in _WORDS:
        return _WORDS[word]
    # "v" is ү unless it touches a vowel: xvn, shvv, but avah, ve.
    word = re.sub(r"vv|(?<![aeiouyv])v(?![aeiouyv])", lambda m: "ү" * len(m.group()), word).replace("v", "в")
    for latin, cyrillic in (_PAIRS | _LETTERS).items():
        word = word.replace(latin, cyrillic)
    if re.search("[эүө]", word) and not re.search("[аяё]", word):
        word = word.replace("о", "ө").replace("у", "ү")
    word = re.sub(r"(?<=[аэиоуөүя])и", "й", word)
    return re.sub(r"(?<=[бвгджзклмнпрстфхцчш])й", "ы", word)


def to_cyrillic(text: str) -> str:
    """The Cyrillic spelling, or '' when the text has no Latin-script Mongolian."""
    lowered = _CODE_OR_LINK_RE.sub(" ", text.lower())
    if not _WORD_RE.search(lowered) or len(set(_ENGLISH_RE.findall(lowered))) >= 3:
        return ""
    return " ".join(_WORD_RE.sub(_spell, lowered).split())


def has_glued_scripts(text: str) -> bool:
    """True if a word slips from Cyrillic into Latin letters halfway, like "мэдээgarva": the reply came out garbled."""
    return bool(re.search(r"[\u0400-\u04FF][A-Za-z]", _CODE_OR_LINK_RE.sub(" ", text)))
