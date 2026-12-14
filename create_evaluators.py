"""Create your LLM-as-a-Judge evaluators in Langfuse, from the prompts in EVALUATORS.md.

    python create_evaluators.py            # create the evaluators and the rule
    python create_evaluators.py --dry-run  # only show what would be created

Every "## eval: ..." section in EVALUATORS.md with a finished prompt becomes one Boolean
evaluator, so the evaluators in Langfuse always match the file. A prompt that still says FILL IN is
an empty slot and is skipped: it never becomes an evaluator, so it never scores or costs anything.
Evaluators that already exist (same name) are left alone, so running this twice is safe.

One rule is created: "Robin – live chats", which runs the evaluators on Robin's chat turns. It
starts switched off: switch it on in Langfuse when you want your chats scored. Every judgement is a
paid model call (on the small model, a fraction of a cent each). When the rule already exists,
evals you have added to EVALUATORS.md since are added to it; nothing else about it changes.

Uses LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY and LANGFUSE_BASE_URL from .env or the environment.
The judges run on JUDGE_MODEL (default claude-haiku-5-5) through an LLM connection you add in
the Langfuse UI yourself (Settings > LLM Connections) - this script does not create one.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from langfuse import get_client  # noqa: E402
from langfuse.api.evaluation_commons.types.evaluation_rule_filter import (  # noqa: E402
    EvaluationRuleFilter_Boolean,
    EvaluationRuleFilter_StringOptions,
)
from langfuse.api.evaluation_commons.types.evaluator_output_definition import (  # noqa: E402
    EvaluatorOutputDefinition_Boolean,
)
from langfuse.api.evaluation_commons.types.prompt_variable_mapping_input import (  # noqa: E402
    PromptVariableMappingInput,
)
from langfuse.api.evaluation_rules.types.evaluation_rule_evaluator_assignment_input import (  # noqa: E402
    EvaluationRuleEvaluatorAssignmentInput,
)
from langfuse.api.evaluators.types.create_evaluator_request import CreateEvaluatorRequest_LlmAsJudge  # noqa: E402
from langfuse.api.evaluators.types.evaluator_model_config import EvaluatorModelConfig  # noqa: E402

EVALUATORS_FILE = ROOT / "EVALUATORS.md"
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "claude-haiku-5-5")
RULE_NAME = "Robin – live chats"
# A prompt that still contains this is an empty slot, not an eval.
PLACEHOLDER = "FILL IN"
# Where each prompt variable comes from, on the chat turn: (source, JSONPath or None).
# {{sources}} is the text of the document sections Robin was given, which robin.py writes into the
# turn's metadata as `sources_given` - so a judge can check the answer against exactly those.
SOURCES = {"input": ("input", None), "output": ("output", None), "sources": ("metadata", "$.sources_given")}


def read_sections() -> dict[str, str]:
    """name -> prompt, from every '## eval: ...' section that has a ``` prompt block."""
    text = EVALUATORS_FILE.read_text(encoding="utf-8")
    found = {}
    for match in re.finditer(r"^## (eval: [^\n(]+?)\s*(?:\([^)]*\))?\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S):
        name, body = match.group(1).strip(), match.group(2)
        block = re.search(r"```\n(.*?)\n```", body, re.S)
        if block:
            found[name] = block.group(1).strip()
    return found


def empty_slots() -> list[str]:
    return [name for name, prompt in read_sections().items() if PLACEHOLDER in prompt]


def read_evaluators() -> dict[str, str]:
    """name -> prompt, for the evals that are filled in. Empty slots are left out."""
    return {name: prompt for name, prompt in read_sections().items() if PLACEHOLDER not in prompt}


def variables_of(prompt: str) -> list[str]:
    seen = []
    for var in re.findall(r"\{\{\s*(\w+)\s*\}\}", prompt):
        if var not in seen:
            seen.append(var)
    return seen


def mapping_for(prompt: str) -> list[PromptVariableMappingInput]:
    unknown = [v for v in variables_of(prompt) if v not in SOURCES]
    if unknown:
        raise SystemExit(f"No data source for prompt variable(s): {', '.join(unknown)}. "
                         f"Use {{{{input}}}}, {{{{output}}}} or {{{{sources}}}}.")
    return [PromptVariableMappingInput(variable=v, source=SOURCES[v][0], json_path=SOURCES[v][1])
            for v in variables_of(prompt)]


def judge_model(langfuse) -> EvaluatorModelConfig | None:
    """A connection in the project that can serve JUDGE_MODEL, or None for the project's default.

    An evaluator names both a connection and a model, and the two have to agree: a connection to
    Anthropic cannot serve a GPT model, or the other way round. The vendor is read from JUDGE_MODEL
    rather than hardcoded, so the evaluator never asks a connection for a model it can't serve.
    """
    wanted = "anthropic" if JUDGE_MODEL.startswith("claude") else "openai"
    try:
        connections = langfuse.api.llm_connections.list(limit=50).data
    except Exception as error:
        print(f"Couldn't read the LLM connections ({error}); using the project's default evaluation model.")
        return None
    for connection in connections:
        haystack = f"{getattr(connection, 'provider', '')} {getattr(connection, 'adapter', '')}".lower()
        if wanted in haystack:
            return EvaluatorModelConfig(provider=connection.provider, model=JUDGE_MODEL)
    names = ", ".join(str(getattr(c, "provider", "?")) for c in connections) or "none at all"
    print(f"No {wanted} LLM connection in this project (found: {names}), so the judges would have "
          f"nothing to run {JUDGE_MODEL} on. Add one in Langfuse under Settings > LLM Connections, "
          f"or set JUDGE_MODEL to a model an existing connection can serve. Falling back to the "
          f"project's default evaluation model.")
    return None


def list_all(list_page) -> list:
    items, cursor = [], None
    while True:
        page = list_page(limit=100, cursor=cursor) if cursor else list_page(limit=100)
        items.extend(page.data)
        cursor = getattr(getattr(page, "meta", None), "next_cursor", None) or getattr(page, "next_cursor", None)
        if not cursor:
            return items


def build_requests(prompts: dict[str, str], model) -> dict[str, CreateEvaluatorRequest_LlmAsJudge]:
    requests = {}
    for name, prompt in prompts.items():
        requests[name] = CreateEvaluatorRequest_LlmAsJudge(
            name=name,
            description="Robin, the Nest & Co chatbot. Prompt from EVALUATORS.md.",
            prompt=prompt,
            model_config_=model,
            variable_mapping=mapping_for(prompt),
            output_definition=EvaluatorOutputDefinition_Boolean(
                score_reasoning_instructions="One sentence explaining the decision.",
                score_value_instructions="true if the answer meets the criterion, false if it doesn't.",
            ),
        )
    return requests


def keep_assignment(assignment) -> EvaluationRuleEvaluatorAssignmentInput:
    """An evaluator already in the rule, sent back unchanged when the rule gets new ones.

    Langfuse reads a rule's variable mappings in a different shape than it accepts them, so they
    are copied over field by field. One that can't be copied is left out, and the evaluator then
    uses its own mapping.
    """
    try:
        mapping = [PromptVariableMappingInput(variable=m.variable, source=m.source, json_path=m.json_path)
                   for m in assignment.variable_mapping] if assignment.variable_mapping else None
    except Exception:
        mapping = None
    return EvaluationRuleEvaluatorAssignmentInput(evaluator_id=assignment.evaluator_id, variable_mapping=mapping)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="show what would be created, change nothing")
    args = parser.parse_args()

    prompts = read_evaluators()
    for name in empty_slots():
        print(f"Not filled in yet, skipped: {name}")
    if not prompts:
        raise SystemExit("No finished eval prompts in EVALUATORS.md, so there is nothing to create.")

    if args.dry_run:
        requests = build_requests(prompts, None)
        for name, request in requests.items():
            print(f"- {name}: variables {', '.join(variables_of(request.prompt))}")
        print(f"Rule: '{RULE_NAME}' ({len(requests)} evaluators, off)")
        return

    langfuse = get_client()
    requests = build_requests(prompts, judge_model(langfuse))

    # 1. Evaluators (skip names that already exist)
    existing = {e.name: e.id for e in list_all(langfuse.api.evaluators.list)}
    ids = {}
    for name, request in requests.items():
        if name in existing:
            ids[name] = existing[name]
            print(f"Exists, left as it is: {name}")
        else:
            ids[name] = langfuse.api.evaluators.create(request=request).id
            print(f"Created evaluator: {name}")

    # 2. The rule: create it switched off, or add evals that aren't in it yet
    rules = {r.name: r for r in list_all(langfuse.api.evaluation_rules.list)}
    if RULE_NAME in rules:
        rule = rules[RULE_NAME]
        assigned = list(rule.evaluator_assignments or [])
        have = {a.evaluator_id for a in assigned}
        new = [n for n in requests if ids[n] not in have]
        if new:
            langfuse.api.evaluation_rules.update(
                rule.id,
                evaluator_assignments=[keep_assignment(a) for a in assigned]
                + [EvaluationRuleEvaluatorAssignmentInput(evaluator_id=ids[n]) for n in new],
            )
            print(f"Added to rule {RULE_NAME}: {', '.join(new)} (switched on or off as it was)")
        else:
            print(f"Exists, left as it is: rule {RULE_NAME}")
    else:
        langfuse.api.evaluation_rules.create(
            name=RULE_NAME, enabled=False, sampling=1.0,
            filter=[
                EvaluationRuleFilter_StringOptions(column="name", operator="any of", value=["Robin – chat turn"]),
                EvaluationRuleFilter_Boolean(column="isRootObservation", operator="=", value=True),
                EvaluationRuleFilter_StringOptions(column="environment", operator="any of", value=["course"]),
            ],
            evaluator_assignments=[EvaluationRuleEvaluatorAssignmentInput(evaluator_id=ids[n]) for n in requests],
        )
        print(f"Created rule: {RULE_NAME} ({len(requests)} evaluators, off: switch it on in Langfuse)")


if __name__ == "__main__":
    main()
