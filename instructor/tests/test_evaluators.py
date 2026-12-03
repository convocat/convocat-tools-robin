"""The judges in EVALUATORS.md, as create_evaluators.py reads them. No Langfuse calls."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import create_evaluators  # noqa: E402


def test_every_judge_in_the_rule_has_a_prompt():
    prompts = create_evaluators.read_evaluators()
    assert set(create_evaluators.LIVE_EVALS) == set(prompts)


def test_the_facts_judge_reads_the_sections_robin_got():
    prompt = create_evaluators.read_evaluators()["eval: only facts from the sources"]
    mapping = {m.variable: m for m in create_evaluators.mapping_for(prompt)}
    assert mapping["sources"].json_path == "$.sources_given"
    assert "return policy" not in prompt
