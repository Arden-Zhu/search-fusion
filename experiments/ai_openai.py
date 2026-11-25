"""Ask ChatGPT's API one search term with web search, and save the answer, sources and cost.

Needs OPENAI_API_KEY in .env. Same prompt as ai_claude.py. Each run costs money.
Output: output/ai/chatgpt.*
"""

import json
import sys
import time

import openai
from ai_claude import OUT, PROMPT, TERM, to_markdown
from dotenv import load_dotenv

MODEL = "gpt-6.2-sol"
USD_IN, USD_CACHED, USD_OUT, USD_SEARCH = 2.00 / 1e6, 0.10 / 1e6, 10.00 / 1e6, 10 / 1000
MAX_TOOL_CALLS = 5


def read(output):
    """Answer with [n] markers, the cited sources in order, searches, and every URL consulted."""
    answer, sources, queries, consulted, searches = "", {}, [], [], 0
    for item in output:
        if item["type"] == "web_search_call":
            action = item.get("action") or {}
            if action.get("type") == "search":
                searches += 1
                queries += action.get("queries") or ([action["query"]] if action.get("query") else [])
            consulted += [s["url"] for s in action.get("sources") or [] if s.get("url")]
        if item["type"] != "message":
            continue
        for block in item["content"]:
            if block["type"] != "output_text":
                continue
            text, marks = block["text"], {}
            for a in block.get("annotations") or []:
                if a["type"] != "url_citation":
                    continue
                url = a["url"].replace("?utm_source=openai", "").replace("&utm_source=openai", "")
                s = sources.setdefault(
                    url, {"n": len(sources) + 1, "title": a.get("title"), "quotes": []}
                )
                marks[(a["start_index"], a["end_index"])] = s["n"]
            # The marked span is the model's own link text: replace it with [n]
            for (start, end), n in sorted(marks.items(), reverse=True):
                text = text[:start] + f"[{n}]" + text[end:]
            answer += text
    return answer.strip(), sources, queries, sorted(set(consulted)), searches


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    prompt = PROMPT.format(term=TERM)
    client = openai.OpenAI()
    start = time.perf_counter()
    try:
        response = client.responses.create(
            model=MODEL,
            input=prompt,
            tools=[{"type": "web_search"}],
            include=["web_search_call.action.sources"],
            reasoning={"effort": "medium"},
            max_tool_calls=MAX_TOOL_CALLS,
            max_output_tokens=16000,
            store=False,
        )
    except openai.AuthenticationError as e:
        sys.exit(f"Key rejected (401): {e.message}")
    except openai.RateLimitError as e:
        sys.exit(f"Rate limit or no credits (429): {e.message}")
    except openai.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except openai.APIConnectionError as e:
        sys.exit(f"Cannot connect: {e}")
    seconds = time.perf_counter() - start

    raw = response.model_dump(mode="json")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "chatgpt_raw.json").write_text(
        json.dumps(raw, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    answer, sources, queries, consulted, searches = read(raw["output"])
    u = raw["usage"]
    cached = (u.get("input_tokens_details") or {}).get("cached_tokens") or 0
    usd = (u["input_tokens"] - cached) * USD_IN + cached * USD_CACHED
    usd += u["output_tokens"] * USD_OUT + searches * USD_SEARCH
    result = {
        "ai": "ChatGPT", "term": TERM, "prompt": prompt, "model": raw["model"],
        "status": raw["status"], "seconds": round(seconds, 1),
        "tokens": {"input": u["input_tokens"], "cached": cached, "output": u["output_tokens"],
                   "searches": searches},
        "usd": round(usd, 4), "queries": queries, "answer": answer, "sources": sources,
        "consulted": consulted,
    }  # fmt: skip
    (OUT / "chatgpt.json").write_text(
        json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    (OUT / "chatgpt.md").write_text(to_markdown(result), encoding="utf-8")

    print(f"model {result['model']} | {result['status']} | {seconds:.0f} s")
    print(result["tokens"], f"| about ${usd:.4f}")
    print("queries:", queries, "| URLs consulted:", len(consulted))
    print(f"\n{answer}\n")
    for url, s in sources.items():
        print(f"[{s['n']}] {s['title']}\n    {url[:160]}")


if __name__ == "__main__":
    main()
