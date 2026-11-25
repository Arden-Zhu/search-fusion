"""Ask Gemini one search term with Google Search, and save the answer, its sources and the cost.

Needs GEMINI_API_KEY in .env. Same prompt as ai_claude.py. Output: output/ai/gemini.*
Usage: python experiments/ai_gemini.py [model]

Not verified: the account has no credits, so every call ended with HTTP 402. The project uses
the web page instead, see ai_web_gemini.py.
"""

import json
import sys
import time

from ai_claude import OUT, PROMPT, TERM, to_markdown
from dotenv import load_dotenv
from google import genai

MODEL = "gemini-4-hydrogen"
USD_PER_MTOK = {"gemini-4-hydrogen": (1.50, 7.50), "gemini-2.5-flash-lite": (0.10, 0.40)}


def read(steps):
    """Answer with [n] markers, the cited sources in order, and the searches made."""
    answer, sources, queries = "", {}, []
    for step in steps:
        if step["type"] == "google_search_call":
            queries += (step.get("arguments") or {}).get("queries") or []
        if step["type"] != "model_output":
            continue
        for block in step.get("content") or []:
            if block["type"] != "text":
                continue
            text, marks = block["text"], {}
            for a in block.get("annotations") or []:
                if a["type"] != "url_citation":
                    continue
                s = sources.setdefault(
                    a["url"], {"n": len(sources) + 1, "title": a.get("title"), "quotes": []}
                )
                end = a.get("end_index") or 0
                s["quotes"].append(text[a.get("start_index") or 0 : end])
                marks.setdefault(end, []).append(s["n"])
            for end in sorted(marks, reverse=True):
                refs = "".join(f"[{n}]" for n in sorted(set(marks[end])))
                text = text[:end] + refs + text[end:]
            answer += text
    return answer.strip(), sources, queries


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    model = sys.argv[1] if len(sys.argv) > 1 else MODEL
    prompt = PROMPT.format(term=TERM)
    client = genai.Client()  # keep a reference: the SDK closes a client that is not referenced
    start = time.perf_counter()
    try:
        interaction = client.interactions.create(
            model=model,
            input=prompt,
            tools=[{"type": "google_search"}],
            store=False,
        )
    except Exception as e:  # the SDK raises several unrelated classes; show which one
        sys.exit(f"{type(e).__module__}.{type(e).__name__}: {str(e)[:1500]}")
    seconds = time.perf_counter() - start

    raw = interaction.model_dump(mode="json")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "gemini_raw.json").write_text(
        json.dumps(raw, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    answer, sources, queries = read(raw.get("steps") or [])
    usage = raw.get("usage") or {}
    result = {
        "ai": "Gemini", "term": TERM, "prompt": prompt, "model": raw.get("model"),
        "status": raw.get("status"), "seconds": round(seconds, 1), "usage": usage,
        "tokens": {"searches": len(queries)}, "queries": queries,
        "answer": answer, "sources": sources,
    }  # fmt: skip
    price_in, price_out = USD_PER_MTOK.get(model, (0, 0))
    out = (usage.get("total_output_tokens") or 0) + (usage.get("total_thought_tokens") or 0)
    tool = usage.get("total_tool_use_tokens") or 0
    result["usd"] = round(
        ((usage.get("total_input_tokens") or 0) + tool) * price_in / 1e6 + out * price_out / 1e6, 4
    )
    (OUT / "gemini.json").write_text(
        json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    (OUT / "gemini.md").write_text(to_markdown(result), encoding="utf-8")

    print(f"model {result['model']} | {result['status']} | {seconds:.0f} s")
    print("usage:", json.dumps(usage)[:700], "| token cost at paid prices about $", result["usd"])
    print("queries:", queries)
    print(f"\n{answer}\n")
    for url, s in sources.items():
        print(f"[{s['n']}] {s['title']}\n    {url[:160]}")


if __name__ == "__main__":
    main()
