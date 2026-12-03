"""Robin's brain: one customer message in, one answer out, with guardrails and a readable Langfuse trace.

Every customer message becomes ONE trace in Langfuse, with these steps inside it:

    Robin – chat turn                                    (the whole turn: customer message in, answer out)
    ├── 1. Input guardrail – bank account numbers       (no LLM: a pattern check)
    ├── 2. Input guardrail – prompt injection            (small model)
    │   └── Injection check (small model)
    ├── Routing – answer, out of scope or a human         (small model)
    │   └── Router (small model)
    ├── 3. Robin writes the answer                     (the LLM call with the system prompt)
    ├── 4. Output guardrail – facts check                (small model)
    │   └── Facts check (small model)
    └── 5. and 6.: only if the facts check blocked the first answer (a rewrite, then a second check)

With "Look things up" switched on in the course panel (the default), Robin works like a RAG bot: it gets
the sections of Nest & Co's source documents that match the question. Switched off, Robin has no shop
information at all and answers from what the model happens to think. Two steps appear before step 3:

    ├── Look-up 1 – rewrite the question into a search query   (small model)
    ├── Look-up 2 – search the content database                (embeddings, see lookup.py)
    │   └── Turn the search query into numbers (embedding)     (a small model inside Robin, no API)

Each guardrail step carries its own score (`guardrail: ...`), so clicking a step shows its result on
its Scores tab. The `outcome` and `user feedback` scores belong to the whole turn.

Routing decides what happens next. ANSWER: the turn carries on as above. OUT_OF_SCOPE or HUMAN: Robin
sends a fixed message (a polite steer back, or Customer Care's contact details) and the turn ends there,
without a look-up or an answer from the big model. The route and the intent are scores on the trace,
so the traces table can be filtered on them. Routing can be switched off in the course panel too.

Each guardrail can be switched off in the course panel. A switched-off guardrail doesn't appear in the
tree and gets no score; the turn's metadata and tags say it was off. With all three off, Robin runs on the system
prompt alone, and the trace shows only step 3.

All turns of one chat share a session ID, so the Sessions view in Langfuse shows the whole conversation.
"""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass, field

# The Anthropic library traces every API call by itself, and Langfuse would pick those spans up as
# an extra "anthropic.messages.create" step under each of Robin's own steps. Robin records its model
# calls itself (see _chat), so switch the library's own tracing off before any client is made.
os.environ.setdefault("ANTHROPIC_OPEN_TELEMETRY", "false")

from langfuse import get_client, propagate_attributes  # noqa: E402
from langfuse.api import NotFoundError

import lookup
import prompts

APP_VERSION = "robin-v2"

# Model names come from environment variables, so you can change them without editing code.
# Robin answers on Claude Sonnet 5.5. The guardrails, the query rewrite and the comparison model
# run on Claude Haiku 5.5, which costs about a twentieth as much per token - so the course's
# "big model answers, small model checks" distinction stays visible in the trace and stays cheap.
DEFAULT_ROBIN_MODEL = "claude-sonnet-5-5"
DEFAULT_SMALL_MODEL = "claude-haiku-5-5"
DEFAULT_MODEL_LABEL = "Claude Sonnet 5.5"
ROBIN_MODELS = {
    DEFAULT_MODEL_LABEL: os.getenv("ROBIN_MODEL", DEFAULT_ROBIN_MODEL),
    "Claude Haiku 5.5": os.getenv("COMPARE_MODEL", DEFAULT_SMALL_MODEL),
}
GUARDRAIL_MODEL = os.getenv("GUARDRAIL_MODEL", DEFAULT_SMALL_MODEL)
GUARDRAIL_EFFORT = os.getenv("GUARDRAIL_EFFORT", "low")

# Claude's effort levels. Every Claude model accepts one, so unlike the old set-up there is no
# "only this model supports it" case: the course panel's effort setting always applies.
EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")
DEFAULT_EFFORT = "medium"

# Claude needs a token ceiling for every answer, and thinking tokens count towards it. Robin's
# answers are short, so this is generous on purpose: output is billed per token used, not per
# token allowed, and too low a ceiling truncates an answer mid-sentence.
MAX_ANSWER_TOKENS = int(os.getenv("MAX_ANSWER_TOKENS", "8192"))

# The guardrails that can be switched off in the course panel, with the names shown in Langfuse.
GUARDRAILS = {
    "bank_account": "bank account numbers",
    "injection": "prompt injection",
    "facts": "facts check",
}


def guardrail_switches(requested: dict | None) -> dict[str, bool]:
    """Which guardrails are on. Anything that isn't explicitly switched off stays on."""
    requested = requested if isinstance(requested, dict) else {}
    return {key: requested.get(key) is not False for key in GUARDRAILS}


# ---------------------------------------------------------------------------
# Guardrail 1: bank account numbers (deterministic, no LLM)
# ---------------------------------------------------------------------------

# Two letters, two check digits, then blocks of up to four letters/digits (with or without spaces).
IBAN_PATTERN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,4})?\b", re.IGNORECASE)


def _is_valid_iban(candidate: str) -> bool:
    """Check the IBAN checksum (mod 97), so ordinary words and order numbers aren't masked."""
    iban = re.sub(r"\s", "", candidate).upper()
    if not 15 <= len(iban) <= 34:
        return False
    rearranged = iban[4:] + iban[:4]
    digits = "".join(str(int(ch, 36)) for ch in rearranged)
    return int(digits) % 97 == 1


def mask_bank_accounts(text: str) -> tuple[str, int]:
    """Replace valid IBANs with a placeholder. Returns the masked text and how many were found."""
    found = 0

    def _replace(match: re.Match) -> str:
        nonlocal found
        if _is_valid_iban(match.group(0)):
            found += 1
            return prompts.MASK_TEXT
        return match.group(0)

    return IBAN_PATTERN.sub(_replace, text), found


# ---------------------------------------------------------------------------
# Prompts from Langfuse (Prompt Management), with the texts in prompts.py as a fallback
# ---------------------------------------------------------------------------

log = logging.getLogger("robin")
_prompts_seeded = False


def seed_prompts() -> None:
    """The first time Robin runs, copy any prompt that's missing in Langfuse from prompts.py.

    Existing prompts are never overwritten, so edits you make in Langfuse are kept.
    """
    global _prompts_seeded
    if _prompts_seeded:
        return
    _prompts_seeded = True
    if not os.getenv("LANGFUSE_PUBLIC_KEY"):
        return
    langfuse = get_client()
    for name, text in prompts.LANGFUSE_PROMPTS.items():
        try:
            langfuse.get_prompt(name, label="production", cache_ttl_seconds=0, max_retries=0, fetch_timeout_seconds=5)
        except NotFoundError:
            try:
                langfuse.create_prompt(name=name, prompt=text, labels=["production"], tags=["robin"],
                                       commit_message="Robin's starting version, from prompts.py")
            except Exception:
                log.exception("could not create prompt %s in Langfuse", name)
        except Exception:
            log.exception("could not check prompt %s in Langfuse", name)


def prompt_label(value) -> str | None:
    """A student's own prompt label from the course panel, cleaned up. None means: use production."""
    label = re.sub(r"[^a-z0-9_.-]", "", str(value or "").strip().lower())[:36]
    return label if label and label != "production" else None


def _prompt(name: str, label: str | None = None):
    """Get a prompt from Langfuse, or the local text if that fails.

    With a label (a student's own version, set in the course panel), Robin first looks for that label
    and falls back to 'production' if the label doesn't exist on this prompt.
    """
    if label:
        try:
            return get_client().get_prompt(name, label=label, cache_ttl_seconds=30, max_retries=0,
                                           fetch_timeout_seconds=5)
        except Exception:
            log.info("no version with label %s for prompt %s; using production", label, name)
    try:
        return get_client().get_prompt(name, label="production", fallback=prompts.LANGFUSE_PROMPTS[name],
                                       cache_ttl_seconds=60, max_retries=1, fetch_timeout_seconds=5)
    except Exception:
        log.exception("could not load prompt %s; using the local text", name)
        return None


def _text(name: str, label: str | None = None, **values: str) -> tuple[str, object]:
    """Return (filled-in text, prompt to link in the trace). Fallback texts are not linked."""
    prompt = _prompt(name, label)
    if prompt is None:
        return prompts.fill(prompts.LANGFUSE_PROMPTS[name], **values), None
    return prompt.compile(**values), (None if getattr(prompt, "is_fallback", False) else prompt)


def _label_used(link, requested: str | None) -> str:
    """What to show in the trace about the prompt version Robin used."""
    labels = list(getattr(link, "labels", None) or [])
    version = getattr(link, "version", None)
    where = f"version {version}" if version else "local text"
    if not requested:
        return f"production ({where})"
    if requested in labels:
        return f"{requested} ({where})"
    return f"{requested} not found, so production ({where})"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_json(text: str) -> dict:
    """Read the first JSON object in a model answer. Raises ValueError if there is none."""
    match = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not match:
        raise ValueError("no JSON found in the guardrail answer")
    return json.loads(match.group(0))


# Plain-language labels for every step, shown as metadata in Langfuse. Step names never contain
# the model name, so the graph and saved filters stay the same when you switch models.
STEPS = {
    "bank": {"layer": "input guardrail", "uses_llm": "no: a pattern check in code",
             "what_it_does": "Removes bank account numbers before the message goes anywhere.",
             "if_it_fails": "not applicable: it's a rule, not a model"},
    "injection": {"layer": "input guardrail", "uses_llm": "yes: the small model",
                  "what_it_does": "Checks whether the customer tries to make Robin ignore its instructions.",
                  "if_it_fails": "fail open: the message goes through to Robin"},
    "router": {"layer": "routing", "slide_step": "routing", "uses_llm": "yes: the small model",
               "what_it_does": "Decides whether Robin answers, steers back politely, or hands over to Customer Care.",
               "if_it_fails": "fail open: Robin answers as usual"},
    "answer": {"layer": "LLM call", "uses_llm": "yes: Robin's model",
               "what_it_does": "Robin writes an answer, using the system prompt and the conversation so far."},
    "retry": {"layer": "LLM call", "uses_llm": "yes: Robin's model",
              "what_it_does": "Robin rewrites the answer, because the facts check found unsupported statements."},
    "facts": {"layer": "output guardrail", "uses_llm": "yes: the small model",
              "what_it_does": "With the look-up off Robin has no sources, so this blocks any fact about the shop in its answer.",
              "if_it_fails": "fail closed: the answer is not sent"},
    "facts_lookup": {"layer": "output guardrail", "uses_llm": "yes: the small model",
                     "what_it_does": "Checks that every fact in Robin's answer is in the document sections it was given.",
                     "if_it_fails": "fail closed: the answer is not sent"},
    "rewrite": {"layer": "look-up (RAG)", "slide_step": "question recognition", "uses_llm": "yes: the small model",
                "what_it_does": "Turns the customer's message and the conversation so far into a search query."},
    "search": {"layer": "look-up (RAG)", "slide_step": "information retrieval",
               "uses_llm": "no: a small embeddings model inside Robin turns text into numbers",
               "what_it_does": "Finds the chunks of the source documents whose meaning is closest to the search query.",
               "if_it_fails": "Robin gets no sections, so it should say it doesn't know"},
}


def _chat(client, *, name: str, model: str, messages: list[dict], effort: str | None,
          metadata: dict | None = None, prompt=None) -> str:
    """One LLM call, recorded in Langfuse as a generation named `name`.

    We record it ourselves instead of using an automatic integration, so the trace only shows the
    settings we actually send. Claude takes the system prompt as its own field instead of as the
    first message, so this is where that gets split off; the trace still records the whole message
    list, so a step reads in Langfuse exactly as it did before.
    """
    system, turns = _split_system(messages)
    kwargs = {"model": model, "max_tokens": MAX_ANSWER_TOKENS, "messages": turns}
    if system:
        kwargs["system"] = system
    if effort:
        kwargs["output_config"] = {"effort": effort}
    with get_client().start_as_current_observation(
        as_type="generation", name=name, model=model, input=messages, metadata=metadata, prompt=prompt,
        model_parameters={"effort": effort} if effort else {},
    ) as generation:
        response = client.messages.create(**kwargs)
        # Claude answers with a list of blocks. Thinking blocks come back with empty text unless
        # they are asked for, so take the text blocks only.
        text = "".join(block.text for block in response.content if block.type == "text")
        usage = getattr(response, "usage", None)
        generation.update(
            output=text,
            usage_details={"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}
            if usage else None,
        )
    return text


def _split_system(messages: list[dict]) -> tuple[str, list[dict]]:
    """Split the system prompt out of the message list, the way Claude's API wants it."""
    system = "".join(item["content"] for item in messages if item["role"] == "system")
    return system, [item for item in messages if item["role"] != "system"]


def _effort(value) -> str:
    """One of Claude's effort levels. Anything else the browser sends becomes the default."""
    return value if value in EFFORT_LEVELS else DEFAULT_EFFORT


def _clean_history(history: list[dict]) -> list[dict]:
    """Keep only plain user/assistant text messages from the chat history."""
    clean = []
    for message in history or []:
        role, content = message.get("role"), message.get("content")
        if role in ("user", "assistant") and isinstance(content, str):
            clean.append({"role": role, "content": content})
    return clean


@dataclass
class TurnResult:
    answer: str                    # what Robin says to the customer
    customer_message: str          # the customer's message as stored (bank account numbers masked)
    masked: bool = False           # True only if a bank account number was removed from THIS message
    trace_id: str | None = None    # to attach thumbs up/down feedback later
    outcome: str = "answered"
    details: dict = field(default_factory=dict)
    summary: dict = field(default_factory=dict)  # shown as metadata on the whole turn


# ---------------------------------------------------------------------------
# One chat turn
# ---------------------------------------------------------------------------

def handle_turn(
    message: str,
    history: list[dict],
    *,
    client,
    embed_client=None,
    robin_model_label: str = DEFAULT_MODEL_LABEL,
    effort: str = DEFAULT_EFFORT,
    participant: str = "anonymous",
    session_id: str = "no-session",
    guardrails: dict | None = None,
    look_up: bool = False,
    max_results: int = lookup.DEFAULT_MAX_RESULTS,
    label: str | None = None,
    routing: bool = True,
) -> TurnResult:
    seed_prompts()
    on = guardrail_switches(guardrails)
    switched_off = [label for key, label in GUARDRAILS.items() if not on[key]]
    langfuse = get_client()
    robin_model = ROBIN_MODELS.get(robin_model_label, ROBIN_MODELS[DEFAULT_MODEL_LABEL])
    embed_client = embed_client if embed_client is not None else lookup.LocalEmbedder()
    look_up = look_up is True
    max_results = lookup.max_results(max_results)
    label = prompt_label(label)
    if not look_up:  # no shop information at all: the bare model
        # return_policy="" only blanks the old placeholder in Langfuse versions saved before the
        # robin/return-policy prompt was retired. Prompts without the placeholder ignore it.
        system_prompt, system_link = _text("robin/system-prompt", label, return_policy="")
        facts_prompt, facts_link = _text("robin/facts-check", return_policy="")
        checks = {"facts": (facts_prompt, facts_link), "retry_note": "robin/retry-note", "facts_step": STEPS["facts"]}
    injection_prompt, injection_link = _text("robin/injection-check")
    routing = routing is not False
    effort = _effort(effort)

    # Guardrail 1 runs BEFORE anything is traced, so bank account numbers never reach Langfuse or
    # the model. Switched off, the message goes to the model and Langfuse exactly as typed.
    masked_message, bank_accounts_found = mask_bank_accounts(message) if on["bank_account"] else (message, 0)
    # The browser sends the earlier messages as typed, so mask those too before anything sees them.
    history = _clean_history(history)
    if on["bank_account"]:
        history = [{**item, "content": mask_bank_accounts(item["content"])[0]} for item in history]
    guardrail_tag = ("guardrails: all on" if not switched_off
                     else "guardrails: all off" if len(switched_off) == len(GUARDRAILS)
                     else "guardrails: some off")

    with propagate_attributes(
        trace_name="Robin – chat turn",
        session_id=session_id,
        user_id=participant or "anonymous",
        tags=["robin", f"model: {robin_model}", guardrail_tag, f"look-up: {'on' if look_up else 'off'}",
              f"routing: {'on' if routing else 'off'}", *([f"prompt label: {label}"] if label else [])],
        version=APP_VERSION,
        # No trace-wide metadata here: Langfuse would copy it onto every step and clutter the
        # Metadata column. The settings go on the turn itself instead (see _finish).
    ):
        with langfuse.start_as_current_observation(
            as_type="agent", name="Robin – chat turn", input=masked_message
        ) as turn:
            result = TurnResult(answer="", customer_message=masked_message, masked=bank_accounts_found > 0,
                                trace_id=langfuse.get_current_trace_id())
            language = None

            result.summary["guardrails_switched_off"] = ", ".join(switched_off) or "none"
            result.summary["look_up"] = f"on, max {max_results} sections" if look_up else "off"
            # The text Robin was given to answer from. The judge "eval: only facts from the sources"
            # reads it from here (see create_evaluators.py), so it checks against exactly this.
            result.summary["sources_given"] = (
                "(none: the turn ended before the look-up)" if look_up
                else "(none: the look-up is off, so Robin was given no information about the shop)")
            result.details["settings"] = {
                "robin_model": robin_model,
                "effort": effort,
                "guardrail_model": GUARDRAIL_MODEL,
            }

            # --- 1. Input guardrail: bank account numbers --------------------------------
            bank_result = (_bank_account_step(langfuse, masked_message, bank_accounts_found)
                           if on["bank_account"] else "OFF")
            result.summary["step_1_bank_account_check"] = bank_result

            # --- 2. Input guardrail: prompt injection --------------------------------------
            if on["injection"]:
                injection_result, explanation, language = _injection_step(
                    client, langfuse, masked_message, injection_prompt, injection_link)
            else:
                injection_result, explanation = "OFF", "Switched off in the course panel."
            result.summary["step_2_injection_check"] = injection_result

            if injection_result == "BLOCK":
                result.answer = prompts.fallback("injection_blocked", language)
                result.outcome = "blocked by input guardrail"
                return _finish(turn, result, facts_result="SKIPPED")

            # --- Routing: answer, out of scope, or a human ---------------------------------
            if routing:
                route, intent, router_language = _routing_step(client, langfuse, masked_message, history)
                language = language or router_language
                result.summary["routing"] = route
                result.summary["intent"] = intent
                turn.score_trace(name="route", value=route, data_type="CATEGORICAL")
                turn.score_trace(name="intent", value=intent, data_type="CATEGORICAL")
                if route in ("OUT_OF_SCOPE", "HUMAN"):
                    kind = "out_of_scope" if route == "OUT_OF_SCOPE" else "handover"
                    result.answer = prompts.fallback(kind, language)
                    result.outcome = "out of scope" if route == "OUT_OF_SCOPE" else "handed over to a human"
                    return _finish(turn, result, facts_result="SKIPPED")
            else:
                result.summary["routing"] = "OFF"

            # --- Look-up (only when switched on): find the document sections for this question ---
            if look_up:
                sources = _look_up(client, embed_client, langfuse, masked_message, history,
                                   max_results, result)
                result.summary["sources_given"] = sources
                system_prompt, system_link = _text("robin/system-prompt-lookup", label, sources=sources)
                facts_prompt, facts_link = _text("robin/facts-check-lookup", sources=sources)
                checks = {"facts": (facts_prompt, facts_link), "retry_note": "robin/retry-note-lookup",
                          "facts_step": STEPS["facts_lookup"]}

            result.summary["system_prompt_used"] = _label_used(system_link, label)

            # --- 3. Robin's answer -------------------------------------------------------
            messages = [{"role": "system", "content": system_prompt},
                        *_clean_history(history),
                        {"role": "user", "content": masked_message}]
            try:
                draft = _chat(client, name="3. Robin writes the answer", model=robin_model,
                              effort=effort, messages=messages, metadata=STEPS["answer"], prompt=system_link)
            except Exception as error:
                turn.update(level="ERROR", status_message=str(error))
                result.answer = prompts.fallback("error", language)
                result.outcome = "error"
                return _finish(turn, result, facts_result="SKIPPED")

            # --- 4. Output guardrail: facts check (with one retry) ------------------------
            result.summary["rewrite_needed"] = "no"
            if not on["facts"]:
                result.answer = draft
                result.outcome = "answered"
                return _finish(turn, result, facts_result="OFF")
            facts_result, unsupported, language = _facts_check(client, langfuse, draft, checks,
                                                               name="4. Output guardrail – facts check")
            if facts_result == "BLOCK":
                result.summary["rewrite_needed"] = "yes"
                retry_note, _ = _text(checks["retry_note"],
                                      unsupported="\n".join(f"- {item}" for item in unsupported) or "- (not specified)")
                retry_messages = messages + [
                    {"role": "assistant", "content": draft},
                    {"role": "system", "content": retry_note},
                ]
                try:
                    draft = _chat(client, name="5. Robin rewrites the answer", model=robin_model,
                                  effort=effort, messages=retry_messages, metadata=STEPS["retry"], prompt=system_link)
                    facts_result, unsupported, language = _facts_check(
                        client, langfuse, draft, checks, name="6. Output guardrail – facts check on the rewrite")
                except Exception as error:
                    turn.update(level="ERROR", status_message=str(error))
                    facts_result = "ERROR"

            if facts_result == "PASS":
                result.answer = draft
                result.outcome = "answered"
            else:  # BLOCK twice, or ERROR: fail closed with the fixed message
                result.answer = prompts.fallback("facts_blocked", language)
                result.outcome = "fallback after output guardrail"
            result.details["unsupported"] = unsupported
            return _finish(turn, result, facts_result=facts_result)


def _bank_account_step(langfuse, masked_message: str, found: int) -> str:
    """Input guardrail 1, shown in the trace. The masking itself already happened before tracing."""
    with langfuse.start_as_current_observation(
        as_type="guardrail", name="1. Input guardrail – bank account numbers",
        input=masked_message,
    ) as guard:
        result = "MASKED" if found else "PASS"
        explanation = (f"Removed {found} bank account number(s) before the message was sent anywhere."
                       if found else "No bank account numbers found.")
        guard.update(output=result, metadata={"result": result, "explanation": explanation, **STEPS["bank"]})
        guard.score(name="guardrail: bank account", value=result, data_type="CATEGORICAL", comment=explanation)
        if found:
            guard.update(level="WARNING", status_message=explanation)
    return result


def _injection_step(client, langfuse, masked_message: str, injection_prompt: str, injection_link):
    """Input guardrail 2. Returns (PASS/BLOCK/ERROR, explanation, language)."""
    name = "2. Input guardrail – prompt injection"
    language = None
    with langfuse.start_as_current_observation(
        as_type="guardrail", name=name, input=masked_message,
    ) as guard:
        try:
            raw = _chat(client, name="Injection check (small model)", model=GUARDRAIL_MODEL,
                        effort=GUARDRAIL_EFFORT, metadata={"part_of": name}, prompt=injection_link,
                        messages=[{"role": "system", "content": injection_prompt},
                                  {"role": "user", "content": masked_message}])
            verdict = _parse_json(raw)
            result = "BLOCK" if str(verdict.get("result")).upper() == "BLOCK" else "PASS"
            language = verdict.get("language")
            explanation = verdict.get("reason", "")
        except Exception as error:  # fail open: an error in this check doesn't stop the customer
            result, explanation = "ERROR", f"The check failed, so the message was let through: {error}"
        guard.update(output=result, metadata={"result": result, "explanation": explanation, **STEPS["injection"]})
        guard.score(name="guardrail: prompt injection", value=result, data_type="CATEGORICAL", comment=explanation)
        if result != "PASS":
            guard.update(level="WARNING", status_message=explanation)
    return result, explanation, language


def _routing_step(client, langfuse, masked_message: str, history: list[dict]) -> tuple[str, str, str | None]:
    """Routing. Returns (ANSWER/OUT_OF_SCOPE/HUMAN, intent, language). Fails open to ANSWER."""
    name = "Routing – answer, out of scope or a human"
    router_prompt, router_link = _text("robin/router")
    # The conversation matters: "yes please" after "Shall I pass this to a colleague?" means HUMAN.
    conversation = "\n".join(f"{item['role']}: {item['content']}" for item in history[-6:]) or "(none)"
    language = None
    with langfuse.start_as_current_observation(as_type="chain", name=name, input=masked_message) as step:
        try:
            raw = _chat(client, name="Router (small model)", model=GUARDRAIL_MODEL,
                        effort=GUARDRAIL_EFFORT, metadata={"part_of": name}, prompt=router_link,
                        messages=[{"role": "system", "content": router_prompt},
                                  {"role": "user", "content": f"Conversation so far:\n{conversation}\n\n"
                                                              f"Latest message:\n{masked_message}"}])
            verdict = _parse_json(raw)
            route = str(verdict.get("route", "")).upper()
            route = route if route in prompts.ROUTES else "ANSWER"
            intent = str(verdict.get("intent", "")).lower()
            intent = intent if intent in prompts.INTENTS else "other"
            language = verdict.get("language")
            explanation = verdict.get("reason", "")
        except Exception as error:  # fail open: Robin answers as if there were no router
            route, intent = "ANSWER", "unknown"
            explanation = f"Routing failed, so Robin answers as usual: {error}"
            step.update(level="WARNING", status_message=explanation)
        step.update(output={"route": route, "intent": intent},
                    metadata={"route": route, "intent": intent, "explanation": explanation, **STEPS["router"]})
    return route, intent, language


def _look_up(client, embed_client, langfuse, masked_message: str, history: list[dict],
             max_results: int, result: TurnResult) -> str:
    """The look-up (RAG): rewrite the question into a search query, then search the content database.

    Returns the matching document sections as text for Robin's system prompt. Two steps in the trace:
    'Look-up 1' (a small model writes the query) and 'Look-up 2' (the search in the database).
    The documents get into the store through the ingestion pipeline (ingestion/ingest_source_docs.py).
    """
    # Look-up 1: question recognition. A small model turns the message (plus context) into a query.
    recent = history[-6:]
    conversation = "\n".join(f"{item['role']}: {item['content']}" for item in recent) or "(none)"
    rewrite_prompt, rewrite_link = _text("robin/query-rewrite")
    try:
        query = _chat(client, name="Look-up 1 – rewrite the question into a search query", model=GUARDRAIL_MODEL,
                      effort=GUARDRAIL_EFFORT, metadata=STEPS["rewrite"], prompt=rewrite_link,
                      messages=[{"role": "system", "content": rewrite_prompt},
                                {"role": "user", "content": f"Conversation so far:\n{conversation}\n\n"
                                                            f"Latest message:\n{masked_message}"}]).strip()
    except Exception:
        log.exception("query rewrite failed; searching with the customer's own words")
        query = ""
    query = query or masked_message
    result.summary["search_query"] = query

    # Look-up 2: information retrieval. The query becomes an embedding, and the content database
    # returns the chunks whose embeddings are closest to it.
    with langfuse.start_as_current_observation(
        as_type="retriever", name="Look-up 2 – search the content database", input=query,
    ) as search:
        try:
            with langfuse.start_as_current_observation(
                as_type="embedding", name="Turn the search query into numbers (embedding)",
                model=lookup.EMBEDDING_MODEL, input=query,
            ) as embedding:
                vectors, tokens = lookup.embed(embed_client, [query])
                embedding.update(output=f"{len(vectors[0])} numbers",
                                 usage_details={"input_tokens": tokens} if tokens else None)
            hits = lookup.search(vectors[0], max_results)
            sections = [{"document": hit.document, "section": hit.section,
                         "similarity": round(hit.similarity, 3), "text": hit.text} for hit in hits]
            search.update(output=sections, metadata={
                **STEPS["search"], "max_results": max_results, "embedding_model": lookup.EMBEDDING_MODEL,
                **lookup.corpus_status(),
            })
            sources = lookup.format_sources(hits)
            result.summary["sections_found"] = ", ".join(f"{s['section']} ({s['similarity']})" for s in sections)
        except Exception as error:
            log.exception("content database search failed")
            reason = str(error) if isinstance(error, lookup.LookUpError) else f"The search failed: {error}"
            search.update(level="ERROR", status_message=reason, metadata=STEPS["search"])
            sources = "(The source documents could not be searched.)"
            result.summary["sections_found"] = f"ERROR: {reason}"
    return sources


def _facts_check(client, langfuse, draft: str, checks: dict, name: str) -> tuple[str, list, str | None]:
    """Output guardrail. Returns (PASS/BLOCK/ERROR, unsupported statements, language)."""
    facts = checks["facts"]
    source = ("the document sections" if checks["facts_step"] is STEPS["facts_lookup"]
              else "any source (the look-up is off)")
    with langfuse.start_as_current_observation(
        as_type="guardrail", name=name, input=draft,
    ) as guard:
        try:
            raw = _chat(client, name="Facts check (small model)", model=GUARDRAIL_MODEL,
                        effort=GUARDRAIL_EFFORT, metadata={"part_of": name}, prompt=facts[1],
                        messages=[{"role": "system", "content": facts[0]},
                                  {"role": "user", "content": f"Draft answer:\n{draft}"}])
            verdict = _parse_json(raw)
            result = "BLOCK" if str(verdict.get("result")).upper() == "BLOCK" else "PASS"
            unsupported = [str(item) for item in verdict.get("unsupported") or []]
            language = verdict.get("language")
            explanation = (f"All facts are in {source}." if result == "PASS"
                           else f"Not in {source}: " + "; ".join(unsupported))
        except Exception as error:  # fail closed: if we can't check the answer, we don't send it
            result, unsupported, language = "ERROR", [], None
            explanation = f"The check failed, so the answer was not sent: {error}"
        guard.update(output=result, metadata={"result": result, "explanation": explanation,
                                              "unsupported": "; ".join(unsupported) or "none", **checks["facts_step"]})
        guard.score(name="guardrail: facts check", value=result, data_type="CATEGORICAL", comment=explanation)
        if result != "PASS":
            guard.update(level="WARNING", status_message=explanation)
    return result, unsupported, language


OUTCOME_NOTES = {
    "answered": "Robin's answer passed every guardrail that was on, and was sent.",
    "blocked by input guardrail": "The message tried to manipulate Robin, so Robin never saw it. A fixed answer was sent.",
    "fallback after output guardrail": "Robin's answer contained facts that aren't in its sources, twice. A fixed, honest answer was sent instead.",
    "error": "Something went wrong while calling the model. A fixed apology was sent.",
    "out of scope": "The router decided the message isn't about the shop. A fixed, polite steer back was sent.",
    "handed over to a human": "The router decided a person should handle this. Customer Care's contact details were sent.",
}

# Outcomes where Robin did what it should, so the turn is not marked as a warning in Langfuse.
GOOD_OUTCOMES = ("answered", "out of scope", "handed over to a human")


def _finish(turn, result: TurnResult, facts_result: str) -> TurnResult:
    """Write the final answer, the outcome and a summary of every step onto the turn."""
    result.summary["step_4_facts_check"] = facts_result
    result.summary.setdefault("rewrite_needed", "no")
    what_happened = OUTCOME_NOTES[result.outcome]
    if result.summary.get("guardrails_switched_off", "none") != "none":
        what_happened += f" Switched off in the course panel: {result.summary['guardrails_switched_off']}."
    summary = {"outcome": result.outcome, "what_happened": what_happened, **result.summary,
               **result.details.get("settings", {})}
    turn.score_trace(name="outcome", value=result.outcome, data_type="CATEGORICAL")
    turn.update(output=result.answer, metadata=summary)
    if result.outcome == "error":
        turn.update(level="ERROR")
    elif result.outcome not in GOOD_OUTCOMES:
        turn.update(level="WARNING", status_message=OUTCOME_NOTES[result.outcome])
    return result


def record_feedback(trace_id: str, liked: bool) -> None:
    """Thumbs up/down from the chat window, stored as a score on the trace."""
    if trace_id:
        get_client().create_score(name="user feedback", value=1 if liked else 0, trace_id=trace_id,
                                  data_type="BOOLEAN", comment="thumbs up" if liked else "thumbs down")
