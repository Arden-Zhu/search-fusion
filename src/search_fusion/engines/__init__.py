"""The four search engines. Each one yields the pages it opened, one at a time."""

from dataclasses import dataclass, field


class EngineStopped(Exception):
    """The engine cannot go on, for example at a challenge page. Nothing is worked around."""


@dataclass
class Page:
    page_no: int
    url: str
    html: str
    png: bytes                                 # screenshot of the whole results column
    rows: list = field(default_factory=list)   # results found for the first time on this page
    no_results: bool = False                   # the engine says that nothing matches
