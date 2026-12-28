"""Tests for misc/calibrate.py, with its heavy metric libraries stubbed out."""

import importlib.util
import sys
from collections import Counter
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock

import pytest

pytest.importorskip("Levenshtein")

CALIBRATE = Path(__file__).parent.parent / "misc" / "calibrate.py"
# Slow to import, and nltk may download data; none is needed for what is tested here.
STUBBED = [
    "nltk", "nltk.translate", "nltk.translate.bleu_score",
    "sentence_transformers", "sklearn", "sklearn.metrics", "sklearn.metrics.pairwise",
]


@pytest.fixture
def calibrate(monkeypatch) -> ModuleType:
    for name in STUBBED:
        monkeypatch.setitem(sys.modules, name, MagicMock())
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec = importlib.util.spec_from_file_location("calibrate", CALIBRATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "hypothesis, expected",
    [
        ("one two three four", 0.0),
        ("one two three elephants", 25.0),  # one wrong word, however many letters differ
        ("one two four", 25.0),
        ("one two\nthree  four", 0.0),
    ],
)
def test_word_error_rate_counts_words(calibrate, hypothesis: str, expected: float):
    assert calibrate.word_error_rate("one two three four", hypothesis) == expected


def test_each_cloud_model_runs_once(calibrate, monkeypatch):
    # Current cloud models ignore temperature, so a second setting only costs more.
    monkeypatch.setattr(calibrate.OllamaProvider, "list_available_models", lambda: [])
    configs = calibrate.build_test_configs(quick=False, ollama_only=False, extra_models=[])
    counts = Counter(config["model"] for config in configs)
    assert {"gemini-flash", "gemini-pro", "claude-sonnet", "gpt"} <= set(counts)
    assert set(counts.values()) == {1}
