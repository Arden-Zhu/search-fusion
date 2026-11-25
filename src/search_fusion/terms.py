"""Search terms: how they are saved and searched, and how many meaningful words they have."""

import re
import unicodedata

from .config import CONFIG

FILLERS = frozenset(CONFIG["terms"]["fillers"].split())
MIN_WORDS = CONFIG["terms"]["min_meaningful_words"]
WORD = re.compile(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*")
ABBREVIATION = re.compile(r"\b(?:[A-Za-z]\.){2,}")  # U.S. becomes US
APOSTROPHES = str.maketrans({"’": "'", "‘": "'"})
SYMBOLS = "&#%@"  # Unicode files them under punctuation, but they carry meaning


def _kept(text, i):
    """Is the punctuation mark at text[i] part of a word or a number?"""
    ch, before, after = text[i], text[i - 1 : i], text[i + 1 : i + 2]
    if ch in SYMBOLS:
        return True
    if ch in "-'":  # non-Hodgkin, COVID-19, children's
        return before.isalnum() and after.isalnum()
    if ch in ".,":  # 2.5, 10,000
        return before.isdigit() and after.isdigit()
    return False


def clean_term(text):
    """The form that is saved and searched by every engine and AI.

    Quotes and other punctuation marks become spaces, except inside words and numbers. Extra
    spaces are removed.
    """
    text = ABBREVIATION.sub(lambda m: m[0].replace(".", ""), text.translate(APOSTROPHES))
    chars = [
        " " if unicodedata.category(ch).startswith("P") and not _kept(text, i) else ch
        for i, ch in enumerate(text)
    ]
    return " ".join("".join(chars).split())


def meaningful_words(text):
    """Words that count. Fillers and AND/OR/NOT do not."""
    return [w for w in WORD.findall(clean_term(text)) if w.lower() not in FILLERS]


def term_problem(text):
    """Why the term cannot be searched, or None."""
    n = len(meaningful_words(text))
    if n < MIN_WORDS:
        return f"At least {MIN_WORDS} meaningful words are needed. This has {n}."
    return None
