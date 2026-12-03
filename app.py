"""Robin's API: the chat widget (public/index.html) sends each message here.

The conversation lives in the browser, not on the server, and every request ends by flushing its
traces to Langfuse, so a turn is complete in Langfuse by the time the answer reaches the widget.

Claude writes the answers and runs the guardrails. Claude has no embeddings model, so for the
look-up (RAG) a small open embeddings model runs inside Robin itself: no second API, no extra key.
See lookup.py.
"""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # for local runs; on Render, keys come from the service's environment variables
os.environ.setdefault("LANGFUSE_TRACING_ENVIRONMENT", "course")

from flask import Flask, jsonify, request, send_file  # noqa: E402
from langfuse import get_client  # noqa: E402
from anthropic import Anthropic  # noqa: E402

import help_pages  # noqa: E402
import lookup  # noqa: E402
import robin  # noqa: E402

app = Flask(__name__)
log = logging.getLogger("robin")

chat_client = Anthropic()             # Robin's answers and the guardrails
embed_client = lookup.LocalEmbedder()  # embeddings for the look-up, on this machine (loads on first use)
COURSE_PASSCODE = os.getenv("COURSE_PASSCODE", "")
MAX_MESSAGES = int(os.getenv("MAX_MESSAGES_PER_CHAT", "40"))
MAX_MESSAGE_LENGTH = 2000
MAX_HISTORY_ITEMS = 2 * MAX_MESSAGES + 1
INDEX_HTML = Path(__file__).parent / "public" / "index.html"
CHUNKS_HTML = Path(__file__).parent / "public" / "chunks.html"


def _error(code: str, status: int):
    return jsonify({"error": code}), status


@app.post("/api/chat")
def chat():
    try:
        data = request.get_json(silent=True) or {}
        message = str(data.get("message") or "").strip()
        name = str(data.get("name") or "").strip()[:60]
        history = data.get("history") or []

        if COURSE_PASSCODE and data.get("passcode") != COURSE_PASSCODE:
            return _error("passcode", 403)
        if not name:
            return _error("name", 400)
        if not message or len(message) > MAX_MESSAGE_LENGTH:
            return _error("message", 400)
        if not isinstance(history, list) or len(history) > MAX_HISTORY_ITEMS:
            return _error("limit", 400)
        if sum(1 for item in history if isinstance(item, dict) and item.get("role") == "user") >= MAX_MESSAGES:
            return _error("limit", 400)

        result = robin.handle_turn(
            message,
            [item for item in history if isinstance(item, dict)],
            client=chat_client,
            embed_client=embed_client,
            robin_model_label=str(data.get("model") or robin.DEFAULT_MODEL_LABEL),
            effort=str(data.get("effort") or robin.DEFAULT_EFFORT),
            participant=name,
            session_id=str(data.get("session_id") or "no-session")[:100],
            guardrails=data.get("guardrails"),  # e.g. {"facts": false}; anything missing stays on
            look_up=data.get("look_up") is True,  # off unless the course panel switches it on
            max_results=data.get("max_results"),
            label=data.get("prompt_label"),  # a student's own version of the system prompt; empty = production
            routing=data.get("routing") is not False,  # on unless the course panel switches it off
        )
        return jsonify({
            "answer": result.answer,
            "customer_message": result.customer_message,
            "masked": result.masked,
            "trace_id": result.trace_id,
            "outcome": result.outcome,
        })
    except Exception:
        log.exception("chat request failed")
        return _error("generic", 500)
    finally:
        get_client().flush()  # send the trace now, so it is never lost when the process stops


@app.post("/api/feedback")
def feedback():
    try:
        data = request.get_json(silent=True) or {}
        trace_id = str(data.get("trace_id") or "")
        if trace_id:
            robin.record_feedback(trace_id, bool(data.get("liked")))
        return jsonify({"ok": True})
    except Exception:
        log.exception("feedback request failed")
        return _error("generic", 500)
    finally:
        get_client().flush()


@app.post("/api/chunks")
def chunks():
    """The chunks in the content database, for the 'Content database' page (behind the passcode)."""
    data = request.get_json(silent=True) or {}
    if COURSE_PASSCODE and data.get("passcode") != COURSE_PASSCODE:
        return _error("passcode", 403)
    try:
        return jsonify({"chunks": robin.lookup.list_chunks()})
    except robin.lookup.LookUpError as error:
        return jsonify({"error": "no_database", "message": str(error)}), 503
    except Exception:
        log.exception("listing the chunks failed")
        return _error("generic", 500)


@app.get("/chunks")
@app.get("/chunks.html")
def chunks_page():
    return send_file(CHUNKS_HTML)


@app.get("/help")
def help_index():
    return help_pages.index()


@app.get("/help/<slug>")
def help_page(slug):
    page = help_pages.render(slug)
    return page if page else ("Not found", 404)


@app.get("/")
def index():
    # The demo shop page with the chat widget, pre-built and committed.
    if INDEX_HTML.exists():
        return send_file(INDEX_HTML)
    return "Robin's API is running. The chat page is in public/index.html.", 200


if __name__ == "__main__":
    # On Render (and locally), `python app.py` starts a production web server.
    from waitress import serve

    serve(app, host="0.0.0.0", port=int(os.getenv("PORT", "3000")), threads=8)
