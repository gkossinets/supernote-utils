"""Tests for the transcribe command's date hint and header-date check.

The provider is replaced by a recording mock — no LLM calls.
"""

import argparse
from datetime import date
from pathlib import Path
from typing import List

import pytest
from PIL import Image

from supernote_utils.cli import transcribe as transcribe_cli
from supernote_utils.cli.main import date_hint_arg, main
from supernote_utils.cli.transcribe import default_context_path, load_context, resolve_expected_date, transcribe_file
from supernote_utils.providers.base import VisionProvider


class RecordingProvider(VisionProvider):
    """Mock provider that records prompts and returns a fixed transcription."""

    def __init__(self, response: str):
        super().__init__(temperature=1.0)
        self.response = response
        self.prompts: List[str] = []

    def transcribe_image(self, image: Image.Image, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.response

    def transcribe_images_batch(self, images: List[Image.Image], prompt: str) -> str:
        self.prompts.append(prompt)
        return self.response

    def is_available(self) -> bool:
        return True

    def get_display_name(self) -> str:
        return "RecordingProvider"


def make_args(inputs: List[Path], **overrides) -> argparse.Namespace:
    values = dict(
        input=[str(p) for p in inputs], output=None, directory=None, format="markdown",
        plain_text=False, model="mock", temperature=1.0, batch_size=5, page_separator=False,
        pdf=None, force_render=False, dpi=150, date_hint="auto", context=None, no_context=False,
    )
    values.update(overrides)
    return argparse.Namespace(**values)


@pytest.fixture(autouse=True)
def isolated_config_home(tmp_path: Path, monkeypatch) -> Path:
    """Point the default context lookup at an empty temp dir, never the real ~/.config."""
    config_home = tmp_path / "config"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config_home))
    return config_home


@pytest.fixture
def dated_png(tmp_path: Path) -> Path:
    path = tmp_path / "Pages 20260920.png"
    Image.new("RGB", (20, 20), color=(255, 255, 255)).save(path)
    return path


def use_provider(monkeypatch, response: str) -> RecordingProvider:
    provider = RecordingProvider(response)
    monkeypatch.setattr(transcribe_cli, "_build_provider", lambda args: provider)
    return provider


class TestDateHintArg:
    @pytest.mark.parametrize("value", ["auto", "off"])
    def test_keywords(self, value):
        assert date_hint_arg(value) == value

    def test_iso_date(self):
        assert date_hint_arg("2026-01-02") == "2026-01-02"

    @pytest.mark.parametrize("value", ["yesterday", "2026-13-01", "20260102"])
    def test_invalid(self, value):
        with pytest.raises(argparse.ArgumentTypeError):
            date_hint_arg(value)


class TestResolveExpectedDate:
    def test_auto_reads_filename(self):
        assert resolve_expected_date("auto", Path("Pages 20260920.note")) == date(2026, 9, 20)

    def test_auto_without_filename_date(self):
        assert resolve_expected_date("auto", Path("journal.note")) is None

    def test_off(self):
        assert resolve_expected_date("off", Path("Pages 20260920.note")) is None

    def test_explicit_date_overrides_filename(self):
        assert resolve_expected_date("2026-01-02", Path("Pages 20260920.note")) == date(2026, 1, 2)


class TestPerFileMode:
    def test_hint_from_filename_reaches_prompt(self, monkeypatch, dated_png):
        provider = use_provider(monkeypatch, "**2026-09-20 SUN 06:32**\n\nText.")
        transcribe_file(make_args([dated_png]))
        assert "2026-09-20" in provider.prompts[0]

    def test_matching_header_gives_no_warning(self, monkeypatch, dated_png, capsys):
        use_provider(monkeypatch, "**2026-09-20 SUN 06:32**\n\nText.")
        transcribe_file(make_args([dated_png]))
        assert "Warning" not in capsys.readouterr().err

    def test_mismatched_header_warns_and_keeps_output(self, monkeypatch, dated_png, capsys):
        use_provider(monkeypatch, "**2024-09-22 SUN 06:32**\n\nText.")
        transcribe_file(make_args([dated_png]))
        err = capsys.readouterr().err
        assert "Warning" in err and "2024-09-22" in err and str(dated_png) in err
        out = dated_png.with_suffix(".md").read_text(encoding="utf-8")
        assert out.startswith("**2024-09-22 SUN 06:32**")  # warned about, never rewritten

    def test_off_disables_hint_and_check(self, monkeypatch, dated_png, capsys):
        provider = use_provider(monkeypatch, "**2024-09-22 SUN 06:32**\n\nText.")
        transcribe_file(make_args([dated_png], date_hint="off"))
        assert "Date context" not in provider.prompts[0]
        assert "Warning" not in capsys.readouterr().err


class TestCombinedMode:
    def test_mismatched_header_warns(self, monkeypatch, dated_png, tmp_path, capsys):
        use_provider(monkeypatch, "2024-09-22 SUN\n\nText.")
        transcribe_file(make_args([dated_png], output=str(tmp_path / "all.md")))
        err = capsys.readouterr().err
        assert "Warning" in err and "2024-09-22" in err


class OnePagePerRequestProvider(RecordingProvider):
    DEFAULT_BATCH_SIZE = 1


class TestBatchSizeDefault:
    def test_provider_default_applies_when_flag_not_given(self):
        config = transcribe_cli._build_transcription_config(
            make_args([], batch_size=None), is_multipage=True, provider=OnePagePerRequestProvider("x")
        )
        assert config.batch_size == 1

    def test_generic_provider_default_is_five(self):
        config = transcribe_cli._build_transcription_config(
            make_args([], batch_size=None), is_multipage=True, provider=RecordingProvider("x")
        )
        assert config.batch_size == 5

    def test_explicit_flag_overrides_provider_default(self):
        config = transcribe_cli._build_transcription_config(
            make_args([], batch_size=3), is_multipage=True, provider=OnePagePerRequestProvider("x")
        )
        assert config.batch_size == 3

    def test_single_page_formats_never_batch(self):
        config = transcribe_cli._build_transcription_config(
            make_args([], batch_size=None), is_multipage=False, provider=RecordingProvider("x")
        )
        assert config.batch_size == 1


class TestDefaultContextPath:
    def test_uses_xdg_config_home(self, isolated_config_home):
        assert default_context_path() == isolated_config_home / "supernote-utils" / "context.md"

    def test_falls_back_to_dot_config(self, monkeypatch, tmp_path):
        monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path))
        assert default_context_path() == tmp_path / ".config" / "supernote-utils" / "context.md"


def write_default_context(config_home: Path, text: str) -> Path:
    path = config_home / "supernote-utils" / "context.md"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    return path


class TestLoadContext:
    def test_no_file_anywhere_gives_empty(self):
        assert load_context(None, no_context=False) == ""

    def test_default_file_is_read(self, isolated_config_home):
        write_default_context(isolated_config_home, "Names: Greg Eirich\n")
        assert load_context(None, no_context=False) == "Names: Greg Eirich"

    def test_explicit_file_overrides_default(self, isolated_config_home, tmp_path):
        write_default_context(isolated_config_home, "default")
        explicit = tmp_path / "mine.md"
        explicit.write_text("explicit", encoding="utf-8")
        assert load_context(str(explicit), no_context=False) == "explicit"

    def test_no_context_skips_default(self, isolated_config_home):
        write_default_context(isolated_config_home, "default")
        assert load_context(None, no_context=True) == ""

    def test_missing_explicit_file_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_context(str(tmp_path / "absent.md"), no_context=False)

    def test_whitespace_only_file_gives_empty(self, isolated_config_home):
        write_default_context(isolated_config_home, "  \n\n")
        assert load_context(None, no_context=False) == ""

    def test_reports_which_file_is_used(self, isolated_config_home, capsys):
        path = write_default_context(isolated_config_home, "x")
        load_context(None, no_context=False)
        assert f"Context: {path}" in capsys.readouterr().err


class TestContextReachesPrompt:
    def test_per_file_mode(self, monkeypatch, dated_png, isolated_config_home):
        write_default_context(isolated_config_home, "Prefer the spelling Akinčano.")
        provider = use_provider(monkeypatch, "Text.")
        transcribe_file(make_args([dated_png]))
        assert "Prefer the spelling Akinčano." in provider.prompts[0]

    def test_combined_mode(self, monkeypatch, dated_png, tmp_path):
        context = tmp_path / "ctx.md"
        context.write_text("Prefer the spelling Akinčano.", encoding="utf-8")
        provider = use_provider(monkeypatch, "Text.")
        transcribe_file(make_args([dated_png], output=str(tmp_path / "all.md"), context=str(context)))
        assert "Prefer the spelling Akinčano." in provider.prompts[0]

    def test_no_context_flag(self, monkeypatch, dated_png, isolated_config_home):
        write_default_context(isolated_config_home, "Prefer the spelling Akinčano.")
        provider = use_provider(monkeypatch, "Text.")
        transcribe_file(make_args([dated_png], no_context=True))
        assert "Akinčano" not in provider.prompts[0]

    def test_missing_explicit_file_exits_before_any_call(self, monkeypatch, dated_png, tmp_path, capsys):
        provider = use_provider(monkeypatch, "Text.")
        with pytest.raises(SystemExit) as exc:
            transcribe_file(make_args([dated_png], context=str(tmp_path / "absent.md")))
        assert exc.value.code == 1
        assert provider.prompts == []
        assert "absent.md" in capsys.readouterr().err


class TestContextFlags:
    def parse(self, monkeypatch, argv: List[str]) -> argparse.Namespace:
        captured = {}
        monkeypatch.setattr(transcribe_cli, "transcribe_file", lambda args: captured.setdefault("args", args))
        monkeypatch.setattr("sys.argv", ["supernote", "transcribe", "in.png", *argv])
        main()
        return captured["args"]

    def test_defaults(self, monkeypatch):
        args = self.parse(monkeypatch, [])
        assert args.context is None and args.no_context is False

    def test_context_file(self, monkeypatch):
        assert self.parse(monkeypatch, ["--context", "names.md"]).context == "names.md"

    def test_no_context(self, monkeypatch):
        assert self.parse(monkeypatch, ["--no-context"]).no_context is True

    def test_flags_are_mutually_exclusive(self, monkeypatch):
        with pytest.raises(SystemExit):
            self.parse(monkeypatch, ["--context", "names.md", "--no-context"])


def test_default_model_is_gemini_flash(monkeypatch):
    captured = {}
    monkeypatch.setattr(transcribe_cli, "transcribe_file", lambda args: captured.setdefault("args", args))
    monkeypatch.setattr("sys.argv", ["supernote", "transcribe", "in.png"])
    main()
    assert captured["args"].model == "gemini-flash"


def test_help_names_every_api_key(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["supernote", "--help"])
    with pytest.raises(SystemExit):
        main()
    out = capsys.readouterr().out
    for name in ("ANTHROPIC_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "OLLAMA_BASE_URL"):
        assert name in out


def test_temperature_help_recommends_no_other_value_for_ollama(monkeypatch, capsys):
    # 0.1, 0.5 and 1.0 made no measurable difference on the benchmark.
    monkeypatch.setattr("sys.argv", ["supernote", "transcribe", "--help"])
    with pytest.raises(SystemExit):
        main()
    assert "0.5 for Ollama" not in " ".join(capsys.readouterr().out.split())
