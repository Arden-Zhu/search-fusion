"""Similar past searches: each search term gets an embedding from a local model, and SQL Server
compares the vectors. Only suggestions: the user chooses whether to look at an old result.

The model files are in data/models; nothing is downloaded. Without them there are no suggestions.
"""

import json
import os
import threading

from .config import CONFIG, ROOT
from .terms import MIN_WORDS, meaningful_words, search_form

S = CONFIG["similar"]
_model, _lock = None, threading.Lock()


def model():
    """The embedding model, loaded once, from local files only."""
    global _model
    with _lock:
        if _model is None:
            os.environ["HF_HUB_OFFLINE"] = "1"
            os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
            from fastembed import TextEmbedding

            _model = TextEmbedding(S["model"], cache_dir=str(ROOT / S["model_dir"]), local_files_only=True)
        return _model


def embed(text):
    """The term as 384 numbers, as JSON text for a VECTOR(384) column."""
    vector = next(iter(model().embed([text])))
    return json.dumps([round(float(x), 7) for x in vector])


def save_embedding(cur, term_id, text):
    """The embedding of the searched form, so that punctuation makes no difference."""
    cur.execute(
        "UPDATE search_term SET embedding = CAST(CAST(? AS NVARCHAR(MAX)) AS VECTOR(384)), embedding_model = ? "
        "WHERE term_id = ?", embed(search_form(text)), S["model"], term_id,
    )  # fmt: skip


def fill_missing(cur):
    """Terms saved without an embedding, for example before this feature, get one now."""
    for term_id, text in cur.execute(
        "SELECT term_id, term_text FROM search_term WHERE embedding IS NULL OR embedding_model <> ?", S["model"]
    ).fetchall():
        save_embedding(cur, term_id, text)


def threshold(text):
    """A text shorter than a full term is less specific and scores lower against the saved terms, so it gets
    a lower threshold. Suggestions can then appear from the second meaningful word."""
    return S["threshold"] if len(meaningful_words(text)) >= MIN_WORDS else S["threshold_short"]


def find(cur, text):
    """Past terms with a successful result that are similar enough (see threshold), most similar first."""
    fill_missing(cur)
    cur.execute(f"""
        DECLARE @v VECTOR(384) = CAST(CAST(? AS NVARCHAR(MAX)) AS VECTOR(384));
        SELECT TOP ({int(S["max_shown"])}) t.term_id, t.term_text, 1 - VECTOR_DISTANCE('cosine', t.embedding, @v) AS similarity
        FROM search_term t
        WHERE t.embedding_model = ? AND 1 - VECTOR_DISTANCE('cosine', t.embedding, @v) >= ?
          AND EXISTS (SELECT 1 FROM search s JOIN search_source x ON x.search_id = s.search_id
                      WHERE s.term_id = t.term_id AND x.status = 'done')
        ORDER BY similarity DESC""", embed(text), S["model"], threshold(text))  # fmt: skip
    return [{"term_id": r[0], "term": r[1], "similarity": round(float(r[2]), 3)} for r in cur.fetchall()]
