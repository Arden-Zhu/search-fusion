"""Can a local embedding model find similar past search terms? Uses fastembed, no API key.

The first run downloads the model to output/models. Later runs need no network:
python experiments/embed_test.py offline
"""

import os
import sys
import time

os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
OFFLINE = "offline" in sys.argv
if OFFLINE:
    os.environ["HF_HUB_OFFLINE"] = "1"

import numpy as np  # noqa: E402
from fastembed import TextEmbedding  # noqa: E402

MODEL = "BAAI/bge-small-en-v1.5"

SAVED = [  # the five terms in the outline
    'Childhood cancer morbidity rate "ethnicity or race"',
    "Childhood cancer early diagnosis methods",
    "Childhood cancer immunotherapy success rate",
    "Childhood cancer treatment best hospitals USA",
    'Childhood cancer treatment best hospitals Europe Asia "Latin countries"',
]

# (new term, index of the saved term it matches)
SAME = [  # same meaning, other words: should be suggested
    ("Pediatric cancer incidence by racial and ethnic group", 0),
    ("Techniques to detect pediatric cancer early", 1),
    ("How effective is immunotherapy for children with cancer", 2),
    ("Top American hospitals treating pediatric cancer patients", 3),
    ("Leading pediatric oncology hospitals Europe Asia Latin America", 4),
]
NEAR = [  # close, but a different question: old results would be wrong
    ("Childhood cancer immunotherapy side effects list", 2),
    ("Childhood leukemia chemotherapy success rate statistics", 2),
    ("Adult cancer early diagnosis methods", 1),
    ("Childhood diabetes early diagnosis methods", 1),
    ("Childhood cancer treatment best hospitals Canada", 3),
]
UNRELATED = [
    ("Best pizza restaurants New York City", None),
    ("Python web scraping tutorial beginners guide", None),
    ("Electric car battery life comparison", None),
    ("Average home mortgage interest rate history", None),
    ("World Cup soccer final match results", None),
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    start = time.perf_counter()
    model = TextEmbedding(MODEL, cache_dir="output/models", local_files_only=OFFLINE)
    print(f"model loaded in {time.perf_counter() - start:.1f} s, offline={OFFLINE}")

    def embed(texts):
        v = np.array(list(model.embed(texts)))
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    saved = embed(SAVED)
    print("numbers per term:", saved.shape[1])
    start = time.perf_counter()
    embed([SAME[0][0]])
    print(f"one term: {(time.perf_counter() - start) * 1000:.0f} ms\n")

    print("The five saved terms against each other (cosine similarity):")
    for row in saved @ saved.T:
        print("  ", " ".join(f"{x:.2f}" for x in row))

    for name, group in (("SAME MEANING", SAME), ("CLOSE BUT DIFFERENT", NEAR), ("UNRELATED", UNRELATED)):
        scores = embed([t for t, _ in group]) @ saved.T
        print(f"\n{name}: best match scores {scores.max(axis=1).min():.2f} to {scores.max(axis=1).max():.2f}")
        for (term, want), row in zip(group, scores):
            best = int(row.argmax())
            mark = "" if want is None else ("ok " if best == want else "WRONG ")
            print(f"  {row[best]:.2f} {mark}{term!r} -> {SAVED[best]!r} (2nd {np.sort(row)[-2]:.2f})")


if __name__ == "__main__":
    main()
