"""The four AI assistants. Each one gets the same prompt and returns an Answer."""

import re
from dataclasses import dataclass, field

from ..config import CONFIG


@dataclass
class Answer:
    text: str
    model: str | None
    method: str                                   # api, web or manual
    raw: object = None                            # what the API or page returned, kept as JSON
    cost_usd: float | None = None
    sources: dict = field(default_factory=dict)   # URL marked as a citation by the API: its title


def prompt(term):
    """The prompt every AI gets for this term."""
    return CONFIG["ai"]["prompt"].format(term=term, words=CONFIG["ai"]["answer_words"])


URL_IN_TEXT = re.compile(r"https?://[^\s<>\"'\]\)]+")


def urls_in_text(text):
    """Full URLs written in the answer, without the punctuation that ends a sentence."""
    found = []
    for u in URL_IN_TEXT.findall(text):
        u = u.rstrip(".,;:!?*")
        if u not in found:
            found.append(u)
    return found
