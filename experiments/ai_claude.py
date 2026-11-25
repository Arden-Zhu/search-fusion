"""Ask Claude one search term with web search, and save the answer, its sources and the cost.

Needs ANTHROPIC_API_KEY in .env. Each run costs money. Output: output/ai/claude.*
Usage: python experiments/ai_claude.py ["search term"]
"""

import json
import sys
import time
from pathlib import Path

import anthropic
from dotenv import load_dotenv

MODEL = "claude-sonnet-5-5"
USD_PER_MTOK = {"input": 2.00, "output": 10.00, "cache_read": 0.10, "cache_write": 2.50}
USD_PER_SEARCH = 10 / 1000
MAX_SEARCHES = 5
OUT = Path("output/ai")

TERM = "Childhood cancer early diagnosis methods"
PROMPT = (
    "{term}\n\nSearch the web and answer in at most 400 words. Cite your sources. "
    "Give the full URL of each source."
)


def ask(client, prompt):
    """Return every response of the turn: a paused turn is sent back so that it can finish."""
    messages, responses = [{"role": "user", "content": prompt}], []
    while True:
        with client.beta.messages.stream(
            model=MODEL,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            output_config={"effort": "medium"},
            # "direct" because through code execution the citations came back empty
            tools=[
                {
                    "type": "web_search_20260209",
                    "name": "web_search",
                    "max_uses": MAX_SEARCHES,
                    "allowed_callers": ["direct"],
                }
            ],
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=messages,
        ) as stream:
            response = stream.get_final_message()
        responses.append(response)
        if response.stop_reason != "pause_turn" or len(responses) == 5:
            return responses
        messages.append({"role": "assistant", "content": response.content})


def read(responses):
    """Answer with [n] markers, the cited sources in order, and the searches made."""
    answer, sources, queries = "", {}, []
    for block in (b for r in responses for b in r.content):
        if block.type == "server_tool_use" and block.name == "web_search":
            queries.append(block.input.get("query"))
        if block.type != "text":
            continue
        answer += block.text
        for c in block.citations or []:
            if c.type == "web_search_result_location":
                s = sources.setdefault(
                    c.url, {"n": len(sources) + 1, "title": c.title, "quotes": []}
                )
                if c.cited_text not in s["quotes"]:
                    s["quotes"].append(c.cited_text)
                if not answer.endswith(f"[{s['n']}]"):
                    answer += f"[{s['n']}]"
    return answer.strip(), sources, queries


def cost(responses):
    total = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "searches": 0}
    for u in (r.usage for r in responses):
        total["input"] += u.input_tokens
        total["output"] += u.output_tokens
        total["cache_read"] += u.cache_read_input_tokens or 0
        total["cache_write"] += u.cache_creation_input_tokens or 0
        if u.server_tool_use:
            total["searches"] += u.server_tool_use.web_search_requests or 0
    usd = sum(total[k] * p / 1e6 for k, p in USD_PER_MTOK.items())
    return total, usd + total["searches"] * USD_PER_SEARCH


def to_markdown(r):
    lines = [
        f"# {r.get('ai', 'Claude')}: {r['term']}", "",
        f"Model `{r['model']}`, {r['seconds']} s, about ${r['usd']}, "
        f"{r['tokens']['searches']} web search(es): {'; '.join(r['queries'])}", "",
        r["answer"], "", "## Sources", "",
    ]  # fmt: skip
    lines += [f"{s['n']}. [{s['title']}]({url})" for url, s in r["sources"].items()]
    return "\n".join(lines) + "\n"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    term = sys.argv[1] if len(sys.argv) > 1 else TERM
    start = time.perf_counter()
    try:
        responses = ask(anthropic.Anthropic(), PROMPT.format(term=term))
    except anthropic.AuthenticationError as e:
        sys.exit(f"Key rejected (401): {e.message}")
    except anthropic.PermissionDeniedError as e:
        sys.exit(f"Not allowed (403): {e.message}")
    except anthropic.RateLimitError as e:
        sys.exit(f"Rate limit (429): {e.message}")
    except anthropic.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError as e:
        sys.exit(f"Cannot connect: {e}")
    seconds = time.perf_counter() - start

    last = responses[-1]
    answer, sources, queries = read(responses)
    tokens, usd = cost(responses)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "claude_raw.json").write_text(
        "[" + ",\n".join(r.to_json() for r in responses) + "]", encoding="utf-8"
    )
    result = {
        "term": term, "prompt": PROMPT.format(term=term), "model": last.model,
        "stop_reason": last.stop_reason, "seconds": round(seconds, 1), "tokens": tokens,
        "usd": round(usd, 4), "queries": queries, "answer": answer, "sources": sources,
    }  # fmt: skip
    (OUT / "claude.json").write_text(
        json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    # not claude.md: on Windows, Claude Code would read that as a CLAUDE.md file
    (OUT / "answer_claude.md").write_text(to_markdown(result), encoding="utf-8")

    print(f"model {last.model} | stop {last.stop_reason} | {seconds:.0f} s | requests {len(responses)}")
    print(f"tokens {tokens} | about ${usd:.4f}")
    if last.stop_reason == "refusal":
        print("refused:", last.stop_details)
    print("queries:", queries)
    print(f"\n{answer}\n")
    for url, s in sources.items():
        print(f"[{s['n']}] {s['title']}\n    {url}")


if __name__ == "__main__":
    main()
