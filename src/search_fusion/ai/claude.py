"""Claude through the Anthropic API, with its web search tool. Needs ANTHROPIC_API_KEY in .env."""

import json

import anthropic

from ..config import CONFIG
from . import Answer

PRICE = CONFIG["prices"]["claude"]


def ask(prompt):
    responses = _turn(anthropic.Anthropic(), prompt)
    last = responses[-1]
    if last.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined to answer: {last.stop_details}")
    text, sources = read(responses)
    if not text:
        raise RuntimeError(f"Claude gave no text (stop reason: {last.stop_reason})")
    return Answer(text, last.model, "api", [json.loads(r.to_json()) for r in responses], cost(responses), sources)


def _turn(client, prompt):
    """Every response of the turn: a paused turn is sent back so that it can finish."""
    messages, responses = [{"role": "user", "content": prompt}], []
    while True:
        with client.beta.messages.stream(
            model=CONFIG["ai"]["claude_model"],
            max_tokens=16000,
            thinking={"type": "adaptive"},
            output_config={"effort": "medium"},
            # "direct": through code execution the citations came back empty
            tools=[{"type": "web_search_20260209", "name": "web_search",
                    "max_uses": CONFIG["ai"]["max_searches"], "allowed_callers": ["direct"]}],
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=messages,
        ) as stream:  # fmt: skip
            response = stream.get_final_message()
        responses.append(response)
        if response.stop_reason != "pause_turn" or len(responses) == 5:
            return responses
        messages.append({"role": "assistant", "content": response.content})


def read(responses):
    """The answer with [n] after each cited sentence, and the cited URLs with their titles."""
    text, numbers, titles = "", {}, {}
    for block in (b for r in responses for b in r.content):
        if block.type != "text":
            continue
        text += block.text
        for c in block.citations or []:
            if c.type == "web_search_result_location":
                n = numbers.setdefault(c.url, len(numbers) + 1)
                titles.setdefault(c.url, c.title)
                if not text.endswith(f"[{n}]"):
                    text += f"[{n}]"
    return text.strip(), titles


def cost(responses):
    usd = 0.0
    for u in (r.usage for r in responses):
        usd += u.input_tokens * PRICE["input"] / 1e6 + u.output_tokens * PRICE["output"] / 1e6
        usd += (u.cache_read_input_tokens or 0) * PRICE["cache_read"] / 1e6
        usd += (u.cache_creation_input_tokens or 0) * PRICE["cache_write"] / 1e6
        if u.server_tool_use:
            usd += (u.server_tool_use.web_search_requests or 0) * PRICE["search"]
    return round(usd, 4)
