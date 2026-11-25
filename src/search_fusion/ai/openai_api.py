"""ChatGPT through the OpenAI API, and "Copilot": a GPT model on Azure OpenAI, which stands in for it.

Both use the Responses API with web search. ChatGPT needs OPENAI_API_KEY; Copilot needs
AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY and AZURE_OPENAI_DEPLOYMENT in .env.
"""

import os

import openai

from ..config import CONFIG
from . import Answer

PRICE = CONFIG["prices"]["chatgpt"]


def chatgpt(prompt):
    raw = _ask(openai.OpenAI(), CONFIG["ai"]["chatgpt_model"], prompt)
    u = raw["usage"]
    cached = (u.get("input_tokens_details") or {}).get("cached_tokens") or 0
    usd = (u["input_tokens"] - cached) * PRICE["input"] / 1e6 + cached * PRICE["cached"] / 1e6
    usd += u["output_tokens"] * PRICE["output"] / 1e6 + _searches(raw) * PRICE["search"]
    text, sources = read(raw["output"])
    return Answer(text, raw["model"], "api", raw, round(usd, 4), sources)


def copilot(prompt):
    client = openai.OpenAI(base_url=azure_base_url(os.environ["AZURE_OPENAI_ENDPOINT"]),
                           api_key=os.environ["AZURE_OPENAI_API_KEY"])  # fmt: skip
    raw = _ask(client, os.environ["AZURE_OPENAI_DEPLOYMENT"], prompt)
    text, sources = read(raw["output"])
    return Answer(text, raw["model"], "api", raw, None, sources)  # paid with Azure credits


def azure_base_url(endpoint):
    """The SDK adds /responses itself, so the address must end with /openai/v1/."""
    head, found, _ = endpoint.strip().partition("/openai/v1")
    if not found:
        raise RuntimeError("AZURE_OPENAI_ENDPOINT should contain /openai/v1")
    return head + "/openai/v1/"


def _ask(client, model, prompt):
    response = client.responses.create(
        model=model,
        input=prompt,
        tools=[{"type": "web_search"}],
        include=["web_search_call.action.sources"],
        reasoning={"effort": "medium"},
        max_tool_calls=CONFIG["ai"]["max_searches"],
        max_output_tokens=16000,
        store=False,
    )
    raw = response.model_dump(mode="json")
    text, _ = read(raw["output"])
    if not text:
        raise RuntimeError(f"no text in the answer (status {raw['status']}, {raw.get('incomplete_details')})")
    return raw


def _searches(raw):
    return sum(1 for i in raw["output"] if i["type"] == "web_search_call"
               and (i.get("action") or {}).get("type") == "search")  # fmt: skip


def read(output):
    """The answer with [n] for each cited span, and the cited URLs with their titles."""
    text, numbers, titles = "", {}, {}
    for item in output:
        if item["type"] != "message":
            continue
        for block in item["content"]:
            if block["type"] != "output_text":
                continue
            part, marks = block["text"], {}
            for a in block.get("annotations") or []:
                if a["type"] != "url_citation":
                    continue
                url = a["url"].replace("?utm_source=openai", "").replace("&utm_source=openai", "")
                marks[(a["start_index"], a["end_index"])] = numbers.setdefault(url, len(numbers) + 1)
                titles.setdefault(url, a.get("title"))
            # the marked span is the model's own link text: replace it with [n]
            for (start, end), n in sorted(marks.items(), reverse=True):
                part = part[:start] + f"[{n}]" + part[end:]
            text += part
    return text.strip(), titles
