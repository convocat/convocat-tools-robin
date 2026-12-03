"""Keep every test offline, also when a real .env is present.

app.py loads .env when test_api.py imports it, and from then on Robin would fetch the live prompts
from Langfuse (and could create missing ones). The tests compare against the texts in prompts.py,
so a prompt edited in Langfuse would make them fail for reasons that have nothing to do with the code.
"""

import os
import sys
from pathlib import Path

import pytest

os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import robin  # noqa: E402


class _OfflineLangfuse:
    """The real (tracing-disabled) client, except that Prompt Management is unreachable."""

    def __init__(self, real):
        self._real = real

    def __getattr__(self, name):
        return getattr(self._real, name)

    def get_prompt(self, *args, **kwargs):
        raise ConnectionError("offline tests: Langfuse Prompt Management is not used")

    def create_prompt(self, *args, **kwargs):
        raise ConnectionError("offline tests: Langfuse Prompt Management is not used")


@pytest.fixture(autouse=True)
def offline_prompts(monkeypatch):
    real = robin.get_client
    monkeypatch.setattr(robin, "get_client", lambda: _OfflineLangfuse(real()))
    monkeypatch.setattr(robin, "_prompts_seeded", True)
