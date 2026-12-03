"""Check that your Robin is really working, end to end.

Run it after the install, and any time something looks wrong:

    .venv/Scripts/python.exe check_install.py          # Windows
    .venv/bin/python check_install.py                  # macOS / Linux

It checks, in order: Python, the packages, which keys are present (names only - it never prints a
key), that Claude and Langfuse answer, that the embeddings model loads on this computer, that the
look-up corpus is in place, and then - unless you pass --no-chat - it sends one real message
through Robin, with the look-up on, and reads the trace back out of Langfuse to confirm the whole
chain worked.

That last part is the one that matters. An answer appearing on screen only proves the model
replied; it says nothing about whether the trace arrived, whether the guardrail steps are in it, or
whether your prompts were created. This checks those.

One message costs a fraction of a cent.

    check_install.py --keys-only    only checks that .env is filled in correctly (the install's Step 5)
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

PASS, FAIL, WARN = "PASS", "FAIL", "WARN"
results: list[tuple[str, str, str]] = []


def record(status: str, name: str, detail: str = "") -> None:
    results.append((status, name, detail))
    mark = {PASS: "  ok  ", FAIL: " FAIL ", WARN: " warn "}[status]
    print(f"{mark} {name}" + (f" - {detail}" if detail else ""))


REQUIRED_KEYS = {
    "ANTHROPIC_API_KEY": "Claude, for Robin's answers and guardrails (platform.claude.com)",
    "LANGFUSE_PUBLIC_KEY": "your Langfuse project (Settings > API Keys)",
    "LANGFUSE_SECRET_KEY": "your Langfuse project (Settings > API Keys)",
}
KEY_PREFIXES = {
    "ANTHROPIC_API_KEY": "sk-ant-",
    "LANGFUSE_PUBLIC_KEY": "pk-lf-",
    "LANGFUSE_SECRET_KEY": "sk-lf-",
}
UNSAVED_HINT = ("if you did fill it in, the save did not reach this file: check that the editor's "
                "title says .env, close any other tabs, and save again")


def check_python() -> None:
    major, minor = sys.version_info[:2]
    if (major, minor) >= (3, 11):
        record(PASS, "Python version", f"{major}.{minor}")
    else:
        record(FAIL, "Python version", f"{major}.{minor}; Robin needs 3.11 or newer")


def check_packages() -> bool:
    missing = []
    for module in ("flask", "waitress", "langfuse", "anthropic", "fastembed", "dotenv"):
        try:
            __import__(module)
        except ImportError:
            missing.append(module)
    if missing:
        record(FAIL, "Packages", f"missing: {', '.join(missing)} - run pip install -r requirements.txt")
        return False
    record(PASS, "Packages", "all present")
    return True


def check_keys() -> set[str] | None:
    """Which required keys are not filled in. None means there is no .env at all."""
    from dotenv import load_dotenv

    if not (ROOT / ".env").exists():
        record(FAIL, ".env file", "not found - copy .env.example to .env and fill in your keys")
        return None
    load_dotenv(ROOT / ".env")
    record(PASS, ".env file", "found")

    # Only the shape of each key is looked at - placeholder, prefix, masked dots. Never print a value.
    public = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    secret = os.getenv("LANGFUSE_SECRET_KEY", "")
    swapped = public.startswith("sk-lf-") and secret.startswith("pk-lf-")

    missing = set()
    for name, what in REQUIRED_KEYS.items():
        value = os.getenv(name, "")
        prefix = KEY_PREFIXES[name]
        if not value or value.endswith("..."):
            record(FAIL, name, f"not filled in - needed for {what}; {UNSAVED_HINT}")
        elif swapped and name.startswith("LANGFUSE_"):
            record(FAIL, name, "the public and secret key are swapped - put the pk-lf- key after "
                               "LANGFUSE_PUBLIC_KEY= and the sk-lf- key after LANGFUSE_SECRET_KEY=")
        elif "•" in value or "*" in value:
            record(FAIL, name, "contains dots or stars: this is the masked version from the screen - "
                               "use the copy button, or create a new key and copy it straight away")
        elif not value.startswith(prefix):
            record(FAIL, name, f"should start with {prefix} - check that the right key is on this line")
        else:
            record(PASS, name, "set")  # never print the value
            continue
        missing.add(name)
    base = os.getenv("LANGFUSE_BASE_URL", "")
    record(PASS if base else WARN, "LANGFUSE_BASE_URL",
           base or "not set; the SDK will use its default. EU is https://cloud.langfuse.com")
    return missing


def check_claude() -> bool:
    import anthropic

    try:
        anthropic.Anthropic(max_retries=0).models.list(limit=1)
    except Exception as error:  # noqa: BLE001
        record(FAIL, "Claude reachable", f"{type(error).__name__}: {str(error)[:110]}")
        return False
    record(PASS, "Claude reachable", "the key works")
    return True


def check_embeddings() -> bool:
    """The look-up's embeddings model runs here, not at a provider. The first time, it downloads
    (about 90 MB) into .models/; after that it loads in a few seconds."""
    import lookup

    first_time = not lookup.MODEL_CACHE.exists()
    if first_time:
        print("        (first time: downloading the embeddings model, about 90 MB...)")
    started = time.time()
    try:
        vectors, _ = lookup.embed(lookup.LocalEmbedder(), ["hello"])
    except Exception as error:  # noqa: BLE001
        hint = " - is the internet reachable, and huggingface.co not blocked?" if first_time else ""
        record(FAIL, "Embeddings model", f"{type(error).__name__}: {str(error)[:110]}{hint}")
        return False
    record(PASS, "Embeddings model",
           f"{lookup.EMBEDDING_MODEL.split('/')[-1]}, {len(vectors[0])} numbers per text, "
           f"ready in {time.time() - started:.0f}s")
    return True


def check_langfuse() -> bool:
    from langfuse import get_client

    try:
        get_client().api.prompts.list(limit=1)
    except Exception as error:  # noqa: BLE001
        if "Unauthorized" in type(error).__name__ or "401" in str(error)[:200]:
            record(FAIL, "Langfuse reachable",
                   "Langfuse refused the keys - check that both come from the same key pair in this "
                   "project, and that LANGFUSE_BASE_URL matches the address bar in Langfuse "
                   "(EU https://cloud.langfuse.com, US https://us.cloud.langfuse.com)")
        else:
            record(FAIL, "Langfuse reachable", f"{type(error).__name__}: {str(error)[:110]}")
        return False
    record(PASS, "Langfuse reachable", "the keys work")
    return True


def check_corpus() -> None:
    import lookup

    if lookup.using_database():
        record(PASS, "Look-up store", "Postgres (DATABASE_URL is set; students don't need this)")
        return
    if not lookup.CHUNKS_FILE.exists():
        record(FAIL, "Look-up store", f"{lookup.CHUNKS_FILE.name} is missing - "
                                      "run python ingestion/ingest_source_docs.py")
        return
    status = lookup.corpus_status()
    if status.get("matches_source") is False:
        record(WARN, "Look-up store",
               "the chunks no longer match source-docs/ - re-run the ingestion to refresh them")
    else:
        record(PASS, "Look-up store",
               f"{lookup.CHUNKS_FILE.name}, corpus {status.get('corpus_version', '?')}")


def check_a_real_turn() -> None:
    """Send one message with the look-up on, then read the trace back out of Langfuse."""
    import anthropic
    from langfuse import get_client

    import lookup
    import robin

    try:
        result = robin.handle_turn(
            "How much does it cost to return something from Belgium?", [],
            client=anthropic.Anthropic(), embed_client=lookup.LocalEmbedder(),
            participant="install-check", session_id="install-check", look_up=True,
        )
    except Exception as error:  # noqa: BLE001
        record(FAIL, "Robin answers", f"{type(error).__name__}: {str(error)[:140]}")
        return

    if result.outcome == "error" or not result.answer.strip():
        record(FAIL, "Robin answers",
               f"outcome: {result.outcome} - the model call failed. Check that ROBIN_MODEL and "
               f"GUARDRAIL_MODEL in .env start with claude-, and the credit on your Anthropic account")
        return
    record(PASS, "Robin answers", f"outcome: {result.outcome}")

    found = result.summary.get("sections_found", "")
    if found.startswith("ERROR"):
        record(FAIL, "The look-up found sections", found[:160])
    else:
        record(PASS, "The look-up found sections", found[:120] or "none")

    langfuse = get_client()
    langfuse.flush()

    wanted = ["1. Input guardrail", "2. Input guardrail", "Routing", "Look-up 1", "Look-up 2",
              "3. Robin writes the answer", "4. Output guardrail"]
    names: list[str] = []
    for _ in range(15):  # Langfuse takes a few seconds to make a trace readable, step by step
        try:
            names = [o.name or "" for o in
                     langfuse.api.observations.get_many(trace_id=result.trace_id, limit=100).data]
        except Exception:  # noqa: BLE001
            names = []
        if all(any(n.startswith(w) for n in names) for w in wanted):
            break
        time.sleep(2)
    if not names:
        record(FAIL, "Trace arrived in Langfuse",
               f"trace {result.trace_id} was not readable after 30 seconds - check the Langfuse keys "
               f"and LANGFUSE_BASE_URL (EU is https://cloud.langfuse.com)")
        return
    record(PASS, "Trace arrived in Langfuse", f"id {result.trace_id}")

    found = [w for w in wanted if any(n.startswith(w) for n in names)]
    if len(found) == len(wanted):
        record(PASS, "The steps are in the trace", f"{len(names)} observations")
    else:
        record(WARN, "The steps are in the trace",
               f"found {len(found)} of {len(wanted)} expected steps; saw: {', '.join(names) or 'none'}")

    try:
        import prompts as robin_prompts

        existing = {p.name for p in langfuse.api.prompts.list(limit=100).data}
        missing = sorted(set(robin_prompts.LANGFUSE_PROMPTS) - existing)
        if missing:
            record(WARN, "Your prompts were created", f"still missing: {', '.join(missing)}")
        else:
            record(PASS, "Your prompts were created",
                   f"all {len(robin_prompts.LANGFUSE_PROMPTS)} robin/ prompts are in your project")
    except Exception as error:  # noqa: BLE001
        record(WARN, "Your prompts were created", f"could not check: {type(error).__name__}")


def quiet_first_run_warnings() -> None:
    """In a brand-new Langfuse project the SDK warns 'Prompt ... not found during refresh' for each
    robin/ prompt, just before Robin creates them. Harmless, but it looks like an error to a
    participant, so only that message is dropped; every other Langfuse warning still shows."""
    import logging

    class _DropPromptRefresh(logging.Filter):
        def filter(self, record: logging.LogRecord) -> bool:
            return "not found during refresh" not in record.getMessage()

    logging.getLogger("langfuse").addFilter(_DropPromptRefresh())


def main() -> int:
    parser = argparse.ArgumentParser(description="Check that your Robin works end to end.")
    parser.add_argument("--no-chat", action="store_true",
                        help="skip the real message and the trace check (no API cost)")
    parser.add_argument("--keys-only", action="store_true",
                        help="only check that .env is filled in correctly (no network, no download)")
    args = parser.parse_args()
    quiet_first_run_warnings()

    print("Checking your Robin install.\n")
    check_python()
    if not check_packages():
        return report()
    missing = check_keys()
    if missing is None:
        return report()
    if args.keys_only:
        return report(done="Your keys are filled in correctly. The full check comes next.")

    # Check everything that can still be checked, so one missing key doesn't hide the next
    # problem. A service whose key isn't filled in is skipped rather than reported twice.
    claude_ok = "ANTHROPIC_API_KEY" not in missing and check_claude()
    embeddings_ok = check_embeddings()
    langfuse_ok = not ({"LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"} & missing) and check_langfuse()
    check_corpus()

    if args.no_chat:
        print("\n(skipping the real message, as asked)")
    elif claude_ok and embeddings_ok and langfuse_ok:
        print("\nSending one real message and reading the trace back...")
        check_a_real_turn()
    else:
        print("\nSkipping the real message until the above is fixed - it needs Claude, Langfuse and the embeddings model.")
    return report()


def report(done: str = "Everything checks out. Your Robin works.") -> int:
    failures = [r for r in results if r[0] == FAIL]
    warnings = [r for r in results if r[0] == WARN]
    print()
    if failures:
        print(f"{len(failures)} thing(s) need fixing:")
        for _, name, detail in failures:
            print(f"  - {name}: {detail}")
        return 1
    if warnings:
        print(f"Working, with {len(warnings)} thing(s) worth a look:")
        for _, name, detail in warnings:
            print(f"  - {name}: {detail}")
        return 0
    print(done)
    return 0


if __name__ == "__main__":
    sys.exit(main())
