"""Ask a GPT model deployed on Azure OpenAI one search term with web search. Stands in for Copilot.

Needs AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY and AZURE_OPENAI_DEPLOYMENT in .env.
Same prompt as ai_claude.py. Each run uses Azure credits. Output: output/ai/copilot.*
"""

import json
import os
import sys
import time

import openai
from ai_claude import OUT, PROMPT, TERM, to_markdown
from ai_openai import MAX_TOOL_CALLS, read
from dotenv import load_dotenv


def base_url(endpoint):
    """The SDK adds /responses itself, so the endpoint must end with /openai/v1/."""
    head, found, _ = endpoint.strip().partition("/openai/v1")
    if not found:
        sys.exit("AZURE_OPENAI_ENDPOINT should contain /openai/v1")
    return head + "/openai/v1/"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    prompt = PROMPT.format(term=TERM)
    client = openai.OpenAI(
        base_url=base_url(os.environ["AZURE_OPENAI_ENDPOINT"]),
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
    )
    start = time.perf_counter()
    try:
        response = client.responses.create(
            model=os.environ["AZURE_OPENAI_DEPLOYMENT"],
            input=prompt,
            tools=[{"type": "web_search"}],
            include=["web_search_call.action.sources"],
            reasoning={"effort": "medium"},
            max_tool_calls=MAX_TOOL_CALLS,
            max_output_tokens=16000,
            store=False,
        )
    except openai.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message[:800]}")
    except openai.APIConnectionError as e:
        sys.exit(f"Cannot connect: {e}")
    seconds = time.perf_counter() - start

    raw = response.model_dump(mode="json")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "copilot_raw.json").write_text(
        json.dumps(raw, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    answer, sources, queries, consulted, searches = read(raw["output"])
    u = raw["usage"]
    cached = (u.get("input_tokens_details") or {}).get("cached_tokens") or 0
    result = {
        "ai": "Copilot (Azure OpenAI)", "term": TERM, "prompt": prompt, "model": raw["model"],
        "status": raw["status"], "incomplete": raw.get("incomplete_details"),
        "seconds": round(seconds, 1), "usd": "see Azure",
        "tokens": {"input": u["input_tokens"], "cached": cached, "output": u["output_tokens"],
                   "searches": searches},
        "queries": queries, "answer": answer, "sources": sources, "consulted": consulted,
    }  # fmt: skip
    (OUT / "copilot.json").write_text(
        json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    (OUT / "copilot.md").write_text(to_markdown(result), encoding="utf-8")

    print(f"model {result['model']} | {result['status']} {result['incomplete']} | {seconds:.0f} s")
    print(result["tokens"], "| items:", [i["type"] for i in raw["output"]])
    print("queries:", queries, "| URLs consulted:", len(consulted))
    print(f"\n{answer}\n")
    for url, s in sources.items():
        print(f"[{s['n']}] {s['title']}\n    {url[:160]}")


if __name__ == "__main__":
    main()
