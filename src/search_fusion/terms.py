"""Search terms: the form that is saved and shown, the form that is searched, and the word count.

A term is saved as the user typed it, with straight quotes and no extra spaces. The engines and AIs
get it without quotes and other punctuation, and two terms are the same when those forms match.
"""

import re
import unicodedata

from .config import CONFIG

FILLERS = frozenset(CONFIG["terms"]["fillers"].split())
MIN_WORDS = CONFIG["terms"]["min_meaningful_words"]
WORD = re.compile(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*")
ABBREVIATION = re.compile(r"\b(?:[A-Za-z]\.){2,}")  # U.S. becomes US
STRAIGHT = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})
SYMBOLS = "&#%@"  # Unicode files them under punctuation, but they carry meaning


def clean_term(text):
    """The form that is saved and shown: as typed, with straight quotes and no extra spaces."""
    return " ".join(text.translate(STRAIGHT).split())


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


def search_form(text):
    """The form every engine and AI gets, and the one compared to find the same term.

    Quotes and other punctuation marks become spaces, except inside words and numbers.
    """
    text = ABBREVIATION.sub(lambda m: m[0].replace(".", ""), clean_term(text))
    chars = [
        " " if unicodedata.category(ch).startswith("P") and not _kept(text, i) else ch
        for i, ch in enumerate(text)
    ]
    return " ".join("".join(chars).split())


def find_term(cur, text):
    """The saved term that is the same as this text when punctuation is ignored: (term_id, text) or None."""
    wanted = search_form(text).lower()
    for term_id, saved in cur.execute("SELECT term_id, term_text FROM search_term").fetchall():
        if search_form(saved).lower() == wanted:
            return term_id, saved
    return None


def meaningful_words(text):
    """Words that count. Fillers and AND/OR/NOT do not."""
    return [w for w in WORD.findall(search_form(text)) if w.lower() not in FILLERS]


def term_problem(text):
    """Why the term cannot be searched, or None."""
    n = len(meaningful_words(text))
    if n < MIN_WORDS:
        return f"At least {MIN_WORDS} meaningful words are needed. This has {n}."
    return None
