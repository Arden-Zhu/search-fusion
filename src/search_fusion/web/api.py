"""The JSON API that the Vue page calls."""

from flask import Blueprint, abort, g, jsonify, request

from .. import citations, similar, summary
from ..ai import Answer
from ..aisearch import save_answer
from ..config import CONFIG
from ..db import connect, insert
from ..run import SearchRefused, create_search
from ..terms import meaningful_words, search_form
from . import jobs, queries

api = Blueprint("api", __name__, url_prefix="/api")
ENGINES = CONFIG["internet"]["engines"]
AIS = CONFIG["ai"]["assistants"]


def cur():
    if "conn" not in g:
        g.conn = connect()
    return g.conn.cursor()


@api.teardown_app_request
def close(_):
    conn = g.pop("conn", None)
    if conn is not None:
        conn.close()


def found(value):
    if value is None:
        abort(404)
    return jsonify(value)


@api.get("/check")
def check():
    return jsonify(queries.check_term(cur(), request.args.get("term", "")))


@api.get("/similar")
def similar_terms():
    """Past terms like the one being typed, with their latest Internet and AI results."""
    text = search_form(request.args.get("term", ""))
    if len(meaningful_words(text)) < 2:
        return jsonify([])
    c = cur()
    try:
        found = similar.find(c, text)
    except Exception:  # no model files: no suggestions
        return jsonify([])
    for f in found:
        latest = {kind: (queries.dates(c, f["term_id"], kind) or [None])[0] for kind in ("engine", "ai")}
        f["engine"], f["ai"] = latest["engine"], latest["ai"]
    return jsonify(found)


@api.post("/searches")
def new_search():
    """Body: {"term": "...", "internet": true, "ai": true}. Starts the script; returns its id."""
    body = request.get_json(force=True)
    c = cur()
    jobs.reap(c)
    try:
        search_id = create_search(g.conn, body.get("term", ""), ENGINES if body.get("internet") else [],
                                  AIS if body.get("ai") else [])  # fmt: skip
    except SearchRefused as e:
        return jsonify({"error": str(e)}), 409 if "running" in str(e) else 400
    jobs.start(g.conn.cursor(), search_id)
    return jsonify({"search_id": search_id}), 201


@api.get("/running")
def running():
    c = cur()
    jobs.reap(c)
    return jsonify(queries.running(c))


@api.get("/searches/<int:search_id>")
def search(search_id):
    return found(queries.search(cur(), search_id))


@api.get("/searches/<int:search_id>/internet")
def internet(search_id):
    return jsonify(queries.internet(cur(), search_id))


@api.get("/searches/<int:search_id>/ai")
def ai(search_id):
    return jsonify(queries.ai(cur(), search_id))


@api.get("/searches/<int:search_id>/contribution")
def contribution(search_id):
    return found(queries.contribution(cur(), search_id))


@api.post("/searches/<int:search_id>/view")
def view(search_id):
    """The user opened a saved result: one row in search_history."""
    insert(cur(), "search_history", action="view_result", search_id=search_id)
    return jsonify({"ok": True})


@api.get("/answers/<int:answer_id>")
def answer(answer_id):
    return found(queries.answer(cur(), answer_id))


@api.post("/searches/<int:search_id>/answers")
def paste_answer(search_id):
    """Body: {"ai": "copilot", "text": "..."}: an answer the user asked for on the AI's own page.
    Saved like the others, then the summary is made again."""
    body = request.get_json(force=True)
    text = (body.get("text") or "").strip()
    c = cur()
    row = c.execute(
        "SELECT s.search_source_id, (SELECT COUNT(*) FROM ai_answer a WHERE a.search_source_id = s.search_source_id) "
        "FROM search_source s JOIN source x ON x.source_id = s.source_id WHERE s.search_id = ? AND x.name = ?",
        search_id, body.get("ai"),
    ).fetchone()  # fmt: skip
    if row is None:
        abort(404)
    if row[1]:
        return jsonify({"error": "This AI already has an answer in this search."}), 400
    if len(text.split()) < 20:
        return jsonify({"error": "Paste the whole answer: it has fewer than 20 words."}), 400
    save_answer(c, search_id, row[0], Answer(text, None, "manual", {"pasted": True}))
    c.execute(
        "UPDATE search_source SET status = 'done', error = NULL, progress = 'Pasted by the user', "
        "finished_at = SYSDATETIME() WHERE search_source_id = ?", row[0],
    )  # fmt: skip
    summary.run(g.conn, search_id, log=lambda _: None)
    citations.check(g.conn, search_id, log=lambda _: None)
    return jsonify(queries.ai(c, search_id))


@api.get("/searches/<int:search_id>/citations")
def citation_check(search_id):
    return found(queries.citations(cur(), search_id))


@api.post("/searches/<int:search_id>/summary")
def redo_summary(search_id):
    c = cur()  # opens g.conn
    summary.run(g.conn, search_id, log=lambda _: None)
    return jsonify(queries.ai(c, search_id))


@api.get("/history")
def history():
    return jsonify(queries.history(cur()))


@api.get("/activity")
def activity():
    return jsonify(queries.activity(cur()))
