"""Hangul-aware search helpers.

Korean users type three different things into a search box:

* the finished word — ``페트병``
* the initial consonants — ``ㅍㅌㅂ``
* the syllable being assembled — ``ㅍㅔㅌ``

A plain ``LIKE '%query%'`` handles only the first. This module decomposes both
the query and the candidate text into jamo so all three find the same item.
"""

from __future__ import annotations

CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
JONG = (
    "",
    "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ",
    "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ",
)

_SYLLABLE_BASE = 0xAC00
_SYLLABLE_LAST = 0xD7A3


def is_hangul_syllable(char: str) -> bool:
    return len(char) == 1 and _SYLLABLE_BASE <= ord(char) <= _SYLLABLE_LAST


def decompose(char: str) -> tuple[str, str, str]:
    """Return (initial, medial, final) jamo for one Hangul syllable."""
    if not is_hangul_syllable(char):
        raise ValueError(f"not a Hangul syllable: {char!r}")
    index = ord(char) - _SYLLABLE_BASE
    cho = index // (21 * 28)
    jung = (index % (21 * 28)) // 28
    jong = index % 28
    return CHO[cho], JUNG[jung], JONG[jong]


def flatten(text: str) -> str:
    """Decompose Hangul syllables, keep every other character as-is."""
    out: list[str] = []
    for char in text:
        if is_hangul_syllable(char):
            out.extend(decompose(char))
        else:
            out.append(char)
    return "".join(out)


def initials(text: str) -> str:
    """Initial consonants of each Hangul syllable (초성), others unchanged."""
    out: list[str] = []
    for char in text:
        if is_hangul_syllable(char):
            out.append(decompose(char)[0])
        else:
            out.append(char)
    return "".join(out)


def normalise(text: str) -> str:
    """Lower-case, collapse whitespace, drop punctuation used as decoration."""
    cleaned = "".join(char if char.isalnum() else " " for char in text.lower())
    return " ".join(cleaned.split())


def _words(text: str) -> list[str]:
    return normalise(text).split(" ")


def _jamo_query(query: str) -> str:
    """Flatten a query that is already in jamo (no syllable composition)."""
    return "".join(query.split())


def score(query: str, name: str, aliases: tuple[str, ...] = ()) -> float:
    """Return a relevance score; 0 means no match. Higher is better."""
    q = normalise(query)
    if not q:
        return 0.0

    candidates = [(name, 1.0)] + [(alias, 0.85) for alias in aliases]
    best = 0.0

    for text, weight in candidates:
        n = normalise(text)
        if not n:
            continue

        if n == q:
            best = max(best, 3.0 * weight)
            continue
        if n.startswith(q):
            best = max(best, 2.4 * weight)
            continue
        if q in n:
            best = max(best, 2.0 * weight)
            continue

        # Jamo-level matching, word by word. A match on the first word beats
        # the same match buried in a longer product name.
        q_flat = _jamo_query(q)
        if not q_flat:
            continue
        for index, word in enumerate(_words(n)):
            position = 1.0 - min(index, 3) * 0.07
            if word.startswith(q_flat):
                best = max(best, 1.6 * weight * position)
                break
            initials_word = initials(word)
            if initials_word == q_flat:
                best = max(best, 1.55 * weight * position)
                break
            if initials_word.startswith(q_flat):
                best = max(best, 1.4 * weight * position)
                break
            if q_flat in flatten(word):
                best = max(best, 1.2 * weight * position)
                break

    return best


def matches(query: str, name: str, aliases: tuple[str, ...] = ()) -> bool:
    return score(query, name, aliases) > 0
