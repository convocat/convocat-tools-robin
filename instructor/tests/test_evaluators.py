"""The evals in EVALUATORS.md, as create_evaluators.py reads them. No Langfuse calls."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import create_evaluators  # noqa: E402


def test_the_worked_example_is_a_finished_eval():
    prompts = create_evaluators.read_evaluators()
    assert list(prompts) == ["eval: short answer"]
    variables = [m.variable for m in create_evaluators.mapping_for(prompts["eval: short answer"])]
    assert variables == ["input", "output"]


def test_empty_slots_are_never_created():
    slots = create_evaluators.empty_slots()
    assert len(slots) >= 2
    assert not set(slots) & set(create_evaluators.read_evaluators())


def test_sources_reads_the_sections_robin_got():
    mapping = create_evaluators.mapping_for("{{output}} against {{sources}}")
    assert {m.variable: m.json_path for m in mapping}["sources"] == "$.sources_given"


def test_a_kept_assignment_keeps_its_mapping():
    class Read:
        variable, source, json_path = "sources", "metadata", "$.sources_given"

    class Assignment:
        evaluator_id, variable_mapping = "abc", [Read()]

    kept = create_evaluators.keep_assignment(Assignment())
    assert kept.evaluator_id == "abc"
    assert kept.variable_mapping[0].json_path == "$.sources_given"
