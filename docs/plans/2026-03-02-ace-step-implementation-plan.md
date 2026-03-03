# ACE-Step Music Automation - Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a CLI tool (`ace-music`) that automates local music generation using ACE-Step 1.5 on a MacBook M4, including lyrics formatting, zero-shot voice cloning, and commercial mastering via Matchering 2.0.

**Architecture:** A Python CLI (Typer) orchestrates 9 modules: config loader, lyrics formatter, prompt builder, ACE-Step HTTP client, server manager, reference library, mastering pipeline, output manager, and voice validator. The CLI sends JSON payloads to a locally-running ACE-Step API server, collects FLAC outputs, and post-processes them through Matchering with genre-matched references.

**Tech Stack:** Python 3.12, uv, Typer, httpx, Pydantic, Matchering 2.0, Demucs (optional), soundfile, Rich, python-dotenv, tomli.

**PRD Reference:** `docs/plans/2026-03-02-ace-step-automation-prd.md`

---

## Task 1: Project Scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `src/workflow_ace_step/__init__.py`
- Create: `.env.example`
- Create: `config.toml.example`
- Create: `.gitignore`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`
- Create: `references/_default/.gitkeep`
- Create: `voice_samples/.gitkeep`
- Create: `output/.gitkeep`

**Step 1: Create pyproject.toml**

```toml
[project]
name = "workflow-ace-step"
version = "0.1.0"
description = "Automacao local de geracao musical com ACE-Step 1.5"
requires-python = ">=3.12,<3.13"
readme = "README.md"

[project.scripts]
ace-music = "workflow_ace_step.cli:app"

[project.dependencies]
typer = ">=0.12"
httpx = ">=0.27"
python-dotenv = ">=1.0"
tomli = ">=2.0"
soundfile = ">=0.12"
pydub = ">=0.25"
matchering = ">=2.0"
rich = ">=13.0"
pydantic = ">=2.0"
numpy = ">=1.26"

[project.optional-dependencies]
stems = [
    "demucs>=4.0",
]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "ruff>=0.5",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/workflow_ace_step"]

[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"

[tool.ruff]
target-version = "py312"
line-length = 100
```

**Step 2: Create .gitignore**

```
.env
output/
voice_samples/*.wav
voice_samples/*.flac
references/**/*.flac
references/**/*.wav
references/**/*.mp3
!references/_default/.gitkeep
__pycache__/
*.pyc
.venv/
dist/
*.egg-info/
.ruff_cache/
.pytest_cache/
```

**Step 3: Create .env.example**

```env
# === ACE-Step Server ===
ACESTEP_DIR=/path/to/ACE-Step-1.5
ACESTEP_PORT=8001
ACESTEP_HOST=127.0.0.1
ACESTEP_API_KEY=local-dev-key
LM_MODEL_PATH=acestep-5Hz-lm-4B
LANGUAGE=en

# === Workflow ===
DEFAULT_VARIATIONS=3
DEFAULT_AUDIO_FORMAT=flac
REFERENCE_LIBRARY_DIR=./references
OUTPUT_DIR=./output
VOICE_SAMPLES_DIR=./voice_samples
```

**Step 4: Create config.toml.example**

```toml
[server]
acestep_dir = "/path/to/ACE-Step-1.5"
port = 8001
host = "127.0.0.1"
api_key = "local-dev-key"
lm_model = "acestep-5Hz-lm-4B"

[workflow]
default_variations = 3
audio_format = "flac"

[mastering]
vocal_boost_db = 2.0
format = "pcm24"

[paths]
references = "./references"
output = "./output"
voice_samples = "./voice_samples"

[performance]
lm_batch_chunk_size = 256
generation_timeout = 600
server_startup_timeout = 120
polling_interval = 2.0
```

**Step 5: Create directory structure with placeholder files**

```bash
mkdir -p src/workflow_ace_step tests/fixtures references/_default voice_samples output
touch src/workflow_ace_step/__init__.py tests/__init__.py tests/conftest.py
touch references/_default/.gitkeep voice_samples/.gitkeep output/.gitkeep
```

**Step 6: Create src/workflow_ace_step/__init__.py**

```python
"""Workflow ACE-Step: Automacao local de geracao musical."""

__version__ = "0.1.0"
```

**Step 7: Install dependencies and verify**

Run: `uv sync --extra dev`
Expected: All dependencies installed, no errors.

**Step 8: Verify project is importable**

Run: `uv run python -c "import workflow_ace_step; print(workflow_ace_step.__version__)"`
Expected: `0.1.0`

**Step 9: Commit**

```bash
git init
git add .
git commit -m "chore: scaffold project structure with pyproject.toml and config templates"
```

---

## Task 2: Data Models (models.py)

**Files:**
- Create: `src/workflow_ace_step/models.py`
- Create: `tests/test_models.py`

**Step 1: Write the failing tests**

Create `tests/test_models.py`:

```python
"""Tests for data models."""

from pathlib import Path

from workflow_ace_step.models import (
    FormattedLyrics,
    GenerationRequest,
    GenerationResult,
    MasteringResult,
    Section,
    ServerStatus,
    StemPaths,
    ValidationResult,
    VoiceValidationResult,
)


def test_section_creation():
    section = Section(tag="Verse 1", content="Line one\nLine two", line_number=1)
    assert section.tag == "Verse 1"
    assert section.content == "Line one\nLine two"
    assert section.line_number == 1


def test_formatted_lyrics_creation():
    result = FormattedLyrics(
        formatted_text="[Verse 1]\nHello world",
        sections=[Section(tag="Verse 1", content="Hello world", line_number=1)],
        warnings=[],
        has_existing_tags=False,
    )
    assert result.formatted_text == "[Verse 1]\nHello world"
    assert len(result.sections) == 1
    assert result.has_existing_tags is False


def test_validation_result():
    result = ValidationResult(is_valid=True, errors=[], warnings=["Short lyrics"])
    assert result.is_valid is True
    assert len(result.warnings) == 1


def test_generation_request_defaults():
    req = GenerationRequest(
        style_description="pop",
        formatted_lyrics="[Verse 1]\nTest",
        voice_sample_path=Path("/tmp/voice.wav"),
    )
    assert req.num_variations == 3
    assert req.enable_stems is False
    assert req.reference_audio_path is None


def test_generation_result():
    result = GenerationResult(
        audio_path=Path("/tmp/out.flac"),
        generation_time_seconds=42.5,
        seed_used=123,
        model_metadata={"model": "4B"},
    )
    assert result.seed_used == 123


def test_server_status():
    status = ServerStatus(
        is_running=True,
        pid=1234,
        port=8001,
        model_loaded="acestep-5Hz-lm-4B",
        memory_usage_mb=6000.0,
    )
    assert status.is_running is True
    assert status.pid == 1234


def test_mastering_result():
    result = MasteringResult(
        output_path=Path("/tmp/master.flac"),
        reference_used=Path("/tmp/ref.flac"),
        stems_used=False,
        vocal_boost_db=None,
        processing_time_seconds=5.2,
    )
    assert result.stems_used is False


def test_stem_paths():
    stems = StemPaths(
        vocals=Path("/tmp/vocals.flac"),
        drums=Path("/tmp/drums.flac"),
        bass=Path("/tmp/bass.flac"),
        other=Path("/tmp/other.flac"),
    )
    assert stems.vocals == Path("/tmp/vocals.flac")


def test_voice_validation_result():
    result = VoiceValidationResult(
        is_valid=True,
        warnings=["Stereo file, will convert to mono"],
        errors=[],
        suggested_actions=["Convert to mono"],
        sample_rate=44100,
        channels=2,
        duration_seconds=15.0,
    )
    assert result.is_valid is True
    assert result.duration_seconds == 15.0
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_models.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'workflow_ace_step.models'`

**Step 3: Write the implementation**

Create `src/workflow_ace_step/models.py`:

```python
"""Data models for the workflow-ace-step pipeline."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Section:
    """A detected section in formatted lyrics."""

    tag: str
    content: str
    line_number: int


@dataclass
class FormattedLyrics:
    """Result of lyrics formatting."""

    formatted_text: str
    sections: list[Section]
    warnings: list[str]
    has_existing_tags: bool


@dataclass
class ValidationResult:
    """Result of lyrics validation."""

    is_valid: bool
    errors: list[str]
    warnings: list[str]


@dataclass
class GenerationRequest:
    """Input request for music generation."""

    style_description: str
    formatted_lyrics: str
    voice_sample_path: Path
    reference_audio_path: Path | None = None
    num_variations: int = 3
    enable_stems: bool = False


@dataclass
class GenerationResult:
    """Result of a single music generation."""

    audio_path: Path
    generation_time_seconds: float
    seed_used: int
    model_metadata: dict = field(default_factory=dict)


@dataclass
class ServerStatus:
    """Status of the ACE-Step server."""

    is_running: bool
    pid: int | None = None
    port: int = 8001
    model_loaded: str | None = None
    memory_usage_mb: float | None = None


@dataclass
class MasteringResult:
    """Result of the mastering pipeline."""

    output_path: Path
    reference_used: Path
    stems_used: bool
    vocal_boost_db: float | None
    processing_time_seconds: float


@dataclass
class StemPaths:
    """Paths to separated audio stems."""

    vocals: Path
    drums: Path
    bass: Path
    other: Path


@dataclass
class VoiceValidationResult:
    """Result of voice sample validation."""

    is_valid: bool
    warnings: list[str]
    errors: list[str]
    suggested_actions: list[str]
    sample_rate: int | None = None
    channels: int | None = None
    duration_seconds: float | None = None
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_models.py -v`
Expected: All 9 tests PASS.

**Step 5: Commit**

```bash
git add src/workflow_ace_step/models.py tests/test_models.py
git commit -m "feat: add data models for all pipeline components"
```

---

## Task 3: Config Module (config.py)

**Files:**
- Create: `src/workflow_ace_step/config.py`
- Create: `tests/test_config.py`

**Step 1: Write the failing tests**

Create `tests/test_config.py`:

```python
"""Tests for configuration loading and validation."""

from pathlib import Path

import pytest

from workflow_ace_step.config import WorkflowConfig


def test_default_values():
    config = WorkflowConfig(acestep_dir=Path("/tmp/ACE-Step-1.5"))
    assert config.acestep_port == 8001
    assert config.acestep_host == "127.0.0.1"
    assert config.lm_model_path == "acestep-5Hz-lm-4B"
    assert config.default_variations == 3
    assert config.default_audio_format == "flac"
    assert config.generation_timeout_s == 600
    assert config.lm_batch_chunk_size == 256


def test_validate_missing_acestep_dir():
    config = WorkflowConfig(acestep_dir=Path("/nonexistent/path"))
    errors = config.validate()
    assert any("acestep_dir" in e.lower() for e in errors)


def test_validate_invalid_port():
    config = WorkflowConfig(acestep_dir=Path("/tmp"), acestep_port=99999)
    errors = config.validate()
    assert any("port" in e.lower() for e in errors)


def test_validate_invalid_variations():
    config = WorkflowConfig(acestep_dir=Path("/tmp"), default_variations=0)
    errors = config.validate()
    assert any("variation" in e.lower() for e in errors)


def test_validate_valid_config(tmp_path):
    acestep_dir = tmp_path / "ACE-Step-1.5"
    acestep_dir.mkdir()
    config = WorkflowConfig(acestep_dir=acestep_dir)
    errors = config.validate()
    assert errors == []


def test_load_from_env(tmp_path, monkeypatch):
    acestep_dir = tmp_path / "ACE-Step-1.5"
    acestep_dir.mkdir()
    monkeypatch.setenv("ACESTEP_DIR", str(acestep_dir))
    monkeypatch.setenv("ACESTEP_PORT", "9001")
    monkeypatch.setenv("DEFAULT_VARIATIONS", "5")
    monkeypatch.setenv("LM_MODEL_PATH", "acestep-5Hz-lm-1.7B")

    config = WorkflowConfig.from_env()
    assert config.acestep_dir == acestep_dir
    assert config.acestep_port == 9001
    assert config.default_variations == 5
    assert config.lm_model_path == "acestep-5Hz-lm-1.7B"


def test_load_from_toml(tmp_path):
    acestep_dir = tmp_path / "ACE-Step-1.5"
    acestep_dir.mkdir()
    toml_content = f"""
[server]
acestep_dir = "{acestep_dir}"
port = 9002
lm_model = "acestep-5Hz-lm-0.6B"

[workflow]
default_variations = 2

[performance]
generation_timeout = 300
"""
    toml_file = tmp_path / "config.toml"
    toml_file.write_text(toml_content)

    config = WorkflowConfig.from_toml(toml_file)
    assert config.acestep_dir == acestep_dir
    assert config.acestep_port == 9002
    assert config.default_variations == 2
    assert config.lm_model_path == "acestep-5Hz-lm-0.6B"
    assert config.generation_timeout_s == 300


def test_base_url_property():
    config = WorkflowConfig(acestep_dir=Path("/tmp"))
    assert config.base_url == "http://127.0.0.1:8001"


def test_env_overrides_toml(tmp_path, monkeypatch):
    acestep_dir = tmp_path / "ACE-Step-1.5"
    acestep_dir.mkdir()
    toml_content = f"""
[server]
acestep_dir = "{acestep_dir}"
port = 9002
"""
    toml_file = tmp_path / "config.toml"
    toml_file.write_text(toml_content)
    monkeypatch.setenv("ACESTEP_PORT", "7777")

    config = WorkflowConfig.from_toml(toml_file)
    config_env = WorkflowConfig.from_env()
    # env should have port 7777, toml should have 9002
    assert config.acestep_port == 9002
    assert config_env.acestep_port == 7777
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write the implementation**

Create `src/workflow_ace_step/config.py`:

```python
"""Configuration loading and validation for workflow-ace-step."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import tomli


@dataclass
class WorkflowConfig:
    """Central configuration for the ace-music workflow."""

    # Server
    acestep_dir: Path
    acestep_port: int = 8001
    acestep_host: str = "127.0.0.1"
    acestep_api_key: str = "local-dev-key"
    lm_model_path: str = "acestep-5Hz-lm-4B"
    language: str = "en"

    # Workflow
    default_variations: int = 3
    default_audio_format: str = "flac"
    reference_library_dir: Path = field(default_factory=lambda: Path("./references"))
    output_dir: Path = field(default_factory=lambda: Path("./output"))
    voice_samples_dir: Path = field(default_factory=lambda: Path("./voice_samples"))

    # Mastering
    default_vocal_boost_db: float = 2.0
    mastering_format: str = "pcm24"

    # Performance
    lm_batch_chunk_size: int = 256
    generation_timeout_s: int = 600
    server_startup_timeout_s: int = 120
    polling_interval_s: float = 2.0

    @property
    def base_url(self) -> str:
        return f"http://{self.acestep_host}:{self.acestep_port}"

    def validate(self) -> list[str]:
        """Return list of validation errors. Empty list means valid."""
        errors: list[str] = []

        if not self.acestep_dir.exists():
            errors.append(f"acestep_dir does not exist: {self.acestep_dir}")

        if not (1 <= self.acestep_port <= 65535):
            errors.append(f"Invalid port number: {self.acestep_port}")

        if self.default_variations < 1:
            errors.append(f"default_variations must be >= 1, got {self.default_variations}")

        if self.generation_timeout_s < 10:
            errors.append(f"generation_timeout too low: {self.generation_timeout_s}")

        return errors

    @classmethod
    def from_env(cls) -> WorkflowConfig:
        """Load configuration from environment variables."""
        acestep_dir = os.environ.get("ACESTEP_DIR", "")

        return cls(
            acestep_dir=Path(acestep_dir) if acestep_dir else Path("."),
            acestep_port=int(os.environ.get("ACESTEP_PORT", "8001")),
            acestep_host=os.environ.get("ACESTEP_HOST", "127.0.0.1"),
            acestep_api_key=os.environ.get("ACESTEP_API_KEY", "local-dev-key"),
            lm_model_path=os.environ.get("LM_MODEL_PATH", "acestep-5Hz-lm-4B"),
            language=os.environ.get("LANGUAGE", "en"),
            default_variations=int(os.environ.get("DEFAULT_VARIATIONS", "3")),
            default_audio_format=os.environ.get("DEFAULT_AUDIO_FORMAT", "flac"),
            reference_library_dir=Path(
                os.environ.get("REFERENCE_LIBRARY_DIR", "./references")
            ),
            output_dir=Path(os.environ.get("OUTPUT_DIR", "./output")),
            voice_samples_dir=Path(os.environ.get("VOICE_SAMPLES_DIR", "./voice_samples")),
        )

    @classmethod
    def from_toml(cls, path: Path) -> WorkflowConfig:
        """Load configuration from a TOML file."""
        with open(path, "rb") as f:
            data = tomli.load(f)

        server = data.get("server", {})
        workflow = data.get("workflow", {})
        mastering = data.get("mastering", {})
        paths = data.get("paths", {})
        performance = data.get("performance", {})

        kwargs: dict = {}

        if "acestep_dir" in server:
            kwargs["acestep_dir"] = Path(server["acestep_dir"])
        else:
            kwargs["acestep_dir"] = Path(".")

        if "port" in server:
            kwargs["acestep_port"] = server["port"]
        if "host" in server:
            kwargs["acestep_host"] = server["host"]
        if "api_key" in server:
            kwargs["acestep_api_key"] = server["api_key"]
        if "lm_model" in server:
            kwargs["lm_model_path"] = server["lm_model"]

        if "default_variations" in workflow:
            kwargs["default_variations"] = workflow["default_variations"]
        if "audio_format" in workflow:
            kwargs["default_audio_format"] = workflow["audio_format"]

        if "vocal_boost_db" in mastering:
            kwargs["default_vocal_boost_db"] = mastering["vocal_boost_db"]
        if "format" in mastering:
            kwargs["mastering_format"] = mastering["format"]

        if "references" in paths:
            kwargs["reference_library_dir"] = Path(paths["references"])
        if "output" in paths:
            kwargs["output_dir"] = Path(paths["output"])
        if "voice_samples" in paths:
            kwargs["voice_samples_dir"] = Path(paths["voice_samples"])

        if "lm_batch_chunk_size" in performance:
            kwargs["lm_batch_chunk_size"] = performance["lm_batch_chunk_size"]
        if "generation_timeout" in performance:
            kwargs["generation_timeout_s"] = performance["generation_timeout"]
        if "server_startup_timeout" in performance:
            kwargs["server_startup_timeout_s"] = performance["server_startup_timeout"]
        if "polling_interval" in performance:
            kwargs["polling_interval_s"] = performance["polling_interval"]

        return cls(**kwargs)
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_config.py -v`
Expected: All 9 tests PASS.

**Step 5: Commit**

```bash
git add src/workflow_ace_step/config.py tests/test_config.py
git commit -m "feat: add config module with env and TOML loading"
```

---

## Task 4: Lyrics Formatter (lyrics_formatter.py)

**Files:**
- Create: `src/workflow_ace_step/lyrics_formatter.py`
- Create: `tests/test_lyrics_formatter.py`
- Create: `tests/fixtures/lyrics_with_tags.txt`
- Create: `tests/fixtures/lyrics_without_tags.txt`
- Create: `tests/fixtures/lyrics_minimal.txt`

**Step 1: Create test fixtures**

Create `tests/fixtures/lyrics_with_tags.txt`:

```
[Verse 1]
Walking down the street at night
City lights are burning bright

[Chorus]
We are the ones who dream
Nothing is what it seems

[Verse 2]
Shadows dancing on the wall
Can you hear the midnight call

[Chorus]
We are the ones who dream
Nothing is what it seems

[Outro]
Fading away into the light
```

Create `tests/fixtures/lyrics_without_tags.txt`:

```
Caminhando pela rua a noite
Luzes da cidade brilhando forte

Somos nos que sonhamos
Nada e o que parece ser

Sombras dancando na parede
Voce escuta o chamado da meia-noite

Somos nos que sonhamos
Nada e o que parece ser

Desaparecendo na luz
```

Create `tests/fixtures/lyrics_minimal.txt`:

```
Hello world
Goodbye moon
```

**Step 2: Write the failing tests**

Create `tests/test_lyrics_formatter.py`:

```python
"""Tests for the lyrics formatter module."""

from pathlib import Path

import pytest

from workflow_ace_step.lyrics_formatter import LyricsFormatter

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def formatter():
    return LyricsFormatter()


class TestDetectExistingTags:
    def test_detects_tags_present(self, formatter):
        text = "[Verse 1]\nHello world\n\n[Chorus]\nLa la la"
        result = formatter.format(text)
        assert result.has_existing_tags is True

    def test_detects_no_tags(self, formatter):
        text = "Hello world\n\nLa la la"
        result = formatter.format(text)
        assert result.has_existing_tags is False

    def test_preserves_existing_tags(self, formatter):
        text = (FIXTURES / "lyrics_with_tags.txt").read_text()
        result = formatter.format(text)
        assert "[Verse 1]" in result.formatted_text
        assert "[Chorus]" in result.formatted_text
        assert "[Outro]" in result.formatted_text
        assert result.has_existing_tags is True


class TestAutoInsertTags:
    def test_inserts_verse_chorus_alternating(self, formatter):
        text = "Block one line one\nBlock one line two\n\nBlock two line one\nBlock two line two\n\nBlock three\n\nBlock four"
        result = formatter.format(text)
        assert "[Verse 1]" in result.formatted_text
        assert "[Chorus]" in result.formatted_text

    def test_detects_repeated_block_as_chorus(self, formatter):
        text = "Verse text here\nMore verse\n\nRepeated block\n\nDifferent verse\nMore lines\n\nRepeated block"
        result = formatter.format(text)
        # The repeated block should be tagged as Chorus
        chorus_count = result.formatted_text.count("[Chorus]")
        assert chorus_count >= 1

    def test_short_last_block_becomes_outro(self, formatter):
        text = "First verse line one\nFirst verse line two\n\nChorus goes here\nChorus line two\n\nSecond verse\nMore second verse\n\nBye"
        result = formatter.format(text)
        assert "[Outro]" in result.formatted_text

    def test_formats_untagged_file(self, formatter):
        text = (FIXTURES / "lyrics_without_tags.txt").read_text()
        result = formatter.format(text)
        assert "[Verse" in result.formatted_text
        assert "[Chorus]" in result.formatted_text


class TestValidation:
    def test_valid_lyrics(self, formatter):
        text = "[Verse 1]\nHello\n\n[Chorus]\nWorld"
        result = formatter.validate(text)
        assert result.is_valid is True
        assert result.errors == []

    def test_missing_chorus(self, formatter):
        text = "[Verse 1]\nHello world"
        result = formatter.validate(text)
        assert result.is_valid is False
        assert any("chorus" in e.lower() for e in result.errors)

    def test_missing_verse(self, formatter):
        text = "[Chorus]\nHello world"
        result = formatter.validate(text)
        assert result.is_valid is False
        assert any("verse" in e.lower() for e in result.errors)


class TestSanitization:
    def test_removes_emojis(self, formatter):
        text = "[Verse 1]\nHello world 🎵🎶\n\n[Chorus]\nSinging 🎤"
        result = formatter.format(text)
        assert "🎵" not in result.formatted_text
        assert "🎶" not in result.formatted_text
        assert "Hello world" in result.formatted_text

    def test_normalizes_line_endings(self, formatter):
        text = "[Verse 1]\r\nHello\r\n\r\n[Chorus]\r\nWorld"
        result = formatter.format(text)
        assert "\r" not in result.formatted_text


class TestInlineVocalTags:
    def test_preserves_vocal_modifiers(self, formatter):
        text = "[Verse 1]\n[whispered] Secret words\n\n[Chorus]\n[powerful belting] Loud and clear"
        result = formatter.format(text)
        assert "[whispered]" in result.formatted_text
        assert "[powerful belting]" in result.formatted_text


class TestSections:
    def test_parses_sections(self, formatter):
        text = "[Verse 1]\nLine one\nLine two\n\n[Chorus]\nChorus line"
        result = formatter.format(text)
        assert len(result.sections) == 2
        assert result.sections[0].tag == "Verse 1"
        assert result.sections[1].tag == "Chorus"


class TestEmptyInput:
    def test_empty_string(self, formatter):
        result = formatter.format("")
        assert result.formatted_text == ""
        assert len(result.warnings) > 0

    def test_whitespace_only(self, formatter):
        result = formatter.format("   \n\n   ")
        assert result.formatted_text == ""


class TestMinimalInput:
    def test_minimal_lyrics(self, formatter):
        text = (FIXTURES / "lyrics_minimal.txt").read_text()
        result = formatter.format(text)
        assert len(result.warnings) > 0  # Should warn about short lyrics
```

**Step 2b: Run tests to verify they fail**

Run: `uv run pytest tests/test_lyrics_formatter.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write the implementation**

Create `src/workflow_ace_step/lyrics_formatter.py`:

```python
"""Lyrics formatting and validation for ACE-Step."""

from __future__ import annotations

import re
from collections import Counter

from workflow_ace_step.models import FormattedLyrics, Section, ValidationResult

# Structural tags that define song sections
STRUCTURAL_TAGS = {
    "Intro", "Verse", "Verse 1", "Verse 2", "Verse 3", "Verse 4",
    "Pre-Chorus", "Chorus", "Bridge", "Outro",
    "Instrumental", "Break", "Hook",
}

# Inline vocal modifier tags (preserved as-is, not treated as structural)
VOCAL_TAGS = {
    "whispered", "falsetto", "raspy vocal", "powerful belting",
    "spoken word", "ad-lib",
}

ALL_KNOWN_TAGS = STRUCTURAL_TAGS | VOCAL_TAGS

TAG_PATTERN = re.compile(r"^\[([^\]]+)\]\s*$", re.MULTILINE)
INLINE_TAG_PATTERN = re.compile(r"\[([^\]]+)\]")
EMOJI_PATTERN = re.compile(
    "["
    "\U0001f600-\U0001f64f"
    "\U0001f300-\U0001f5ff"
    "\U0001f680-\U0001f6ff"
    "\U0001f1e0-\U0001f1ff"
    "\U00002702-\U000027b0"
    "\U0001f900-\U0001f9ff"
    "\U0001fa00-\U0001fa6f"
    "\U0001fa70-\U0001faff"
    "\U00002600-\U000026ff"
    "\U0000fe0f"
    "]+",
    flags=re.UNICODE,
)


class LyricsFormatter:
    """Formats raw lyrics text with structural tags for ACE-Step."""

    def format(self, raw_text: str, language: str = "auto") -> FormattedLyrics:
        """Format raw lyrics, inserting structural tags if missing."""
        warnings: list[str] = []

        # Sanitize
        text = self._sanitize(raw_text)

        if not text.strip():
            return FormattedLyrics(
                formatted_text="",
                sections=[],
                warnings=["Empty lyrics input. Will generate instrumental."],
                has_existing_tags=False,
            )

        has_tags = self._has_structural_tags(text)

        if has_tags:
            formatted = text
        else:
            formatted = self._auto_insert_tags(text, warnings)

        sections = self._parse_sections(formatted)

        if len(text.strip().splitlines()) < 4:
            warnings.append("Very short lyrics (< 4 lines). Quality may be affected.")

        return FormattedLyrics(
            formatted_text=formatted,
            sections=sections,
            warnings=warnings,
            has_existing_tags=has_tags,
        )

    def validate(self, formatted_text: str) -> ValidationResult:
        """Validate that formatted lyrics meet minimum requirements."""
        errors: list[str] = []
        warnings: list[str] = []

        if not formatted_text.strip():
            return ValidationResult(is_valid=True, errors=[], warnings=["Empty lyrics"])

        tags_found = [m.group(1) for m in TAG_PATTERN.finditer(formatted_text)]

        has_verse = any(t.startswith("Verse") for t in tags_found)
        has_chorus = any(t == "Chorus" for t in tags_found)

        if not has_verse:
            errors.append("No [Verse] tag found. At least one verse is required.")
        if not has_chorus:
            errors.append("No [Chorus] tag found. At least one chorus is required.")

        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
        )

    def _sanitize(self, text: str) -> str:
        """Remove emojis, normalize line endings."""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = EMOJI_PATTERN.sub("", text)
        # Clean up extra spaces left by emoji removal
        text = re.sub(r" +", " ", text)
        # Strip trailing spaces per line
        lines = [line.rstrip() for line in text.split("\n")]
        return "\n".join(lines)

    def _has_structural_tags(self, text: str) -> bool:
        """Check if text already contains structural section tags."""
        for match in TAG_PATTERN.finditer(text):
            tag = match.group(1)
            # Check against known structural tags (case-insensitive prefix match)
            for known in STRUCTURAL_TAGS:
                if tag.lower().startswith(known.lower()):
                    return True
        return False

    def _auto_insert_tags(self, text: str, warnings: list[str]) -> str:
        """Insert [Verse N], [Chorus], [Outro] tags into untagged lyrics."""
        blocks = self._split_into_blocks(text)

        if not blocks:
            return text

        # Detect repeated blocks (likely chorus)
        block_texts = [b.strip() for b in blocks]
        counts = Counter(block_texts)
        repeated = {txt for txt, count in counts.items() if count >= 2}

        tagged_blocks: list[str] = []
        verse_num = 1

        for i, block in enumerate(block_texts):
            is_last = i == len(block_texts) - 1
            line_count = len(block.strip().splitlines())

            if block in repeated:
                tagged_blocks.append(f"[Chorus]\n{block}")
            elif is_last and line_count <= 2:
                tagged_blocks.append(f"[Outro]\n{block}")
            else:
                tagged_blocks.append(f"[Verse {verse_num}]\n{block}")
                verse_num += 1

        result = "\n\n".join(tagged_blocks)

        # Ensure at least one chorus exists even without repeats
        if "[Chorus]" not in result and len(block_texts) >= 2:
            # Make the second block a chorus
            tagged_blocks_fixed: list[str] = []
            verse_num = 1
            for i, block in enumerate(block_texts):
                is_last = i == len(block_texts) - 1
                line_count = len(block.strip().splitlines())

                if i == 1:
                    tagged_blocks_fixed.append(f"[Chorus]\n{block}")
                elif is_last and line_count <= 2 and i > 1:
                    tagged_blocks_fixed.append(f"[Outro]\n{block}")
                else:
                    tagged_blocks_fixed.append(f"[Verse {verse_num}]\n{block}")
                    verse_num += 1

            result = "\n\n".join(tagged_blocks_fixed)

        warnings.append("Auto-inserted structural tags. Review for accuracy.")
        return result

    def _split_into_blocks(self, text: str) -> list[str]:
        """Split text into blocks separated by blank lines."""
        blocks = re.split(r"\n\s*\n", text.strip())
        return [b.strip() for b in blocks if b.strip()]

    def _parse_sections(self, text: str) -> list[Section]:
        """Parse formatted text into Section objects."""
        sections: list[Section] = []
        lines = text.split("\n")
        current_tag: str | None = None
        current_content_lines: list[str] = []
        current_line_number = 0

        for i, line in enumerate(lines):
            tag_match = TAG_PATTERN.match(line + "\n")
            if tag_match:
                tag_text = tag_match.group(1)
                # Only treat as section header if it's a structural tag
                is_structural = any(
                    tag_text.lower().startswith(t.lower()) for t in STRUCTURAL_TAGS
                )
                if is_structural:
                    if current_tag is not None:
                        sections.append(Section(
                            tag=current_tag,
                            content="\n".join(current_content_lines).strip(),
                            line_number=current_line_number,
                        ))
                    current_tag = tag_text
                    current_content_lines = []
                    current_line_number = i + 1
                else:
                    current_content_lines.append(line)
            else:
                current_content_lines.append(line)

        if current_tag is not None:
            sections.append(Section(
                tag=current_tag,
                content="\n".join(current_content_lines).strip(),
                line_number=current_line_number,
            ))

        return sections
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_lyrics_formatter.py -v`
Expected: All tests PASS.

**Step 5: Commit**

```bash
git add src/workflow_ace_step/lyrics_formatter.py tests/test_lyrics_formatter.py tests/fixtures/
git commit -m "feat: add lyrics formatter with auto-tagging and validation"
```

---

## Task 5: Prompt Builder (prompt_builder.py)

**Files:**
- Create: `src/workflow_ace_step/prompt_builder.py`
- Create: `tests/test_prompt_builder.py`

**Step 1: Write the failing tests**

Create `tests/test_prompt_builder.py`:

```python
"""Tests for the prompt builder module."""

from pathlib import Path

import pytest

from workflow_ace_step.models import GenerationRequest
from workflow_ace_step.prompt_builder import PromptBuilder


@pytest.fixture
def builder():
    return PromptBuilder()


@pytest.fixture
def sample_request(tmp_path):
    voice = tmp_path / "voice.wav"
    voice.touch()
    return GenerationRequest(
        style_description="pop, uplifting, bright, synth pads",
        formatted_lyrics="[Verse 1]\nHello world\n\n[Chorus]\nLa la la",
        voice_sample_path=voice,
        num_variations=3,
    )


class TestBuildPayloads:
    def test_returns_correct_number_of_payloads(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        assert len(payloads) == 3

    def test_always_sets_text2music(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["task_type"] == "text2music"

    def test_always_sets_flac_format(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["audio_format"] == "flac"

    def test_always_enables_cot_caption(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["use_cot_caption"] is True

    def test_always_enables_cot_metas(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["use_cot_metas"] is True

    def test_generates_unique_seeds(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        seeds = [p["seeds"][0] for p in payloads]
        assert len(set(seeds)) == 3  # All unique

    def test_includes_reference_audio_path(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["reference_audio"] == str(sample_request.voice_sample_path.resolve())

    def test_caption_from_style(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["caption"] == "pop, uplifting, bright, synth pads"

    def test_lyrics_included(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert "[Verse 1]" in p["lyrics"]
            assert "[Chorus]" in p["lyrics"]

    def test_instrumental_false_by_default(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["instrumental"] is False

    def test_batch_chunk_size(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["lm_batch_chunk_size"] == 256


class TestInstrumentalMode:
    def test_empty_lyrics_sets_instrumental(self, builder, tmp_path):
        voice = tmp_path / "voice.wav"
        voice.touch()
        request = GenerationRequest(
            style_description="jazz, smooth",
            formatted_lyrics="",
            voice_sample_path=voice,
        )
        payloads = builder.build_payloads(request)
        for p in payloads:
            assert p["instrumental"] is True


class TestSeedReproducibility:
    def test_explicit_seeds(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request, seeds=[42, 137, 256])
        assert payloads[0]["seeds"] == [42]
        assert payloads[1]["seeds"] == [137]
        assert payloads[2]["seeds"] == [256]

    def test_seeds_count_must_match_variations(self, builder, sample_request):
        with pytest.raises(ValueError, match="seeds"):
            builder.build_payloads(sample_request, seeds=[42])
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_prompt_builder.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write the implementation**

Create `src/workflow_ace_step/prompt_builder.py`:

```python
"""Prompt builder for ACE-Step API payloads."""

from __future__ import annotations

import random

from workflow_ace_step.models import GenerationRequest


class PromptBuilder:
    """Builds JSON payloads for the ACE-Step generation API."""

    def __init__(self, lm_batch_chunk_size: int = 256):
        self.lm_batch_chunk_size = lm_batch_chunk_size

    def build_payloads(
        self,
        request: GenerationRequest,
        seeds: list[int] | None = None,
    ) -> list[dict]:
        """
        Build N payloads (one per variation) with distinct seeds.

        Args:
            request: The generation request with all inputs.
            seeds: Optional explicit seeds. Must match num_variations if provided.

        Returns:
            List of payload dicts ready for the ACE-Step API.
        """
        if seeds is not None and len(seeds) != request.num_variations:
            raise ValueError(
                f"Number of seeds ({len(seeds)}) must match "
                f"num_variations ({request.num_variations})"
            )

        if seeds is None:
            seeds = self._generate_unique_seeds(request.num_variations)

        is_instrumental = not request.formatted_lyrics.strip()

        payloads = []
        for seed in seeds:
            payload = {
                "task_type": "text2music",
                "caption": request.style_description,
                "lyrics": request.formatted_lyrics,
                "reference_audio": str(request.voice_sample_path.resolve()),
                "audio_format": "flac",
                "use_cot_metas": True,
                "use_cot_caption": True,
                "instrumental": is_instrumental,
                "constrained_decoding_debug": False,
                "seeds": [seed],
                "lm_batch_chunk_size": self.lm_batch_chunk_size,
            }
            payloads.append(payload)

        return payloads

    def _generate_unique_seeds(self, count: int) -> list[int]:
        """Generate N unique random seeds."""
        seeds: set[int] = set()
        while len(seeds) < count:
            seeds.add(random.randint(0, 2**31 - 1))
        return sorted(seeds)
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_prompt_builder.py -v`
Expected: All tests PASS.

**Step 5: Commit**

```bash
git add src/workflow_ace_step/prompt_builder.py tests/test_prompt_builder.py
git commit -m "feat: add prompt builder with payload construction and seed management"
```

---

## Task 6: Reference Library (reference_library.py)

**Files:**
- Create: `src/workflow_ace_step/reference_library.py`
- Create: `tests/test_reference_library.py`

**Step 1: Write the failing tests**

Create `tests/test_reference_library.py`:

```python
"""Tests for the reference library module."""

from pathlib import Path

import pytest

from workflow_ace_step.reference_library import ReferenceLibrary


@pytest.fixture
def library_dir(tmp_path):
    # Create genre directories with dummy files
    pop_dir = tmp_path / "pop"
    pop_dir.mkdir()
    (pop_dir / "track_a.flac").write_bytes(b"fake-flac-a")
    (pop_dir / "track_b.flac").write_bytes(b"fake-flac-b")

    rock_dir = tmp_path / "rock"
    rock_dir.mkdir()
    (rock_dir / "rock_track.flac").write_bytes(b"fake-flac-r")

    default_dir = tmp_path / "_default"
    default_dir.mkdir()
    (default_dir / "general.flac").write_bytes(b"fake-flac-d")

    return tmp_path


@pytest.fixture
def library(library_dir):
    return ReferenceLibrary(library_dir)


@pytest.fixture
def empty_library(tmp_path):
    return ReferenceLibrary(tmp_path)


class TestFindReference:
    def test_finds_exact_genre(self, library):
        ref = library.find_reference("pop")
        assert ref is not None
        assert ref.parent.name == "pop"
        assert ref.suffix == ".flac"

    def test_finds_fuzzy_genre(self, library):
        ref = library.find_reference("tropical pop")
        assert ref is not None
        assert ref.parent.name == "pop"

    def test_finds_indie_rock(self, library):
        ref = library.find_reference("indie rock")
        assert ref is not None
        assert ref.parent.name == "rock"

    def test_falls_back_to_default(self, library):
        ref = library.find_reference("reggae")
        assert ref is not None
        assert ref.parent.name == "_default"

    def test_returns_none_when_empty(self, empty_library):
        ref = empty_library.find_reference("pop")
        assert ref is None


class TestListGenres:
    def test_lists_genres(self, library):
        genres = library.list_genres()
        names = [g["genre"] for g in genres]
        assert "pop" in names
        assert "rock" in names

    def test_includes_counts(self, library):
        genres = library.list_genres()
        pop = next(g for g in genres if g["genre"] == "pop")
        assert pop["count"] == 2

    def test_excludes_default(self, library):
        genres = library.list_genres()
        names = [g["genre"] for g in genres]
        assert "_default" not in names


class TestAddReference:
    def test_adds_to_existing_genre(self, library, library_dir, tmp_path):
        src = tmp_path / "new_track.flac"
        src.write_bytes(b"new-flac")
        result = library.add_reference("pop", src)
        assert result.parent.name == "pop"
        assert result.exists()

    def test_creates_new_genre_dir(self, library, library_dir, tmp_path):
        src = tmp_path / "jazz_track.flac"
        src.write_bytes(b"jazz-flac")
        result = library.add_reference("jazz", src)
        assert result.parent.name == "jazz"
        assert result.exists()
        assert (library_dir / "jazz").is_dir()

    def test_raises_on_missing_source(self, library):
        with pytest.raises(FileNotFoundError):
            library.add_reference("pop", Path("/nonexistent.flac"))


class TestValidateLibrary:
    def test_valid_library(self, library):
        status = library.validate_library()
        assert status["is_valid"] is True
        assert status["total_references"] >= 3

    def test_empty_library(self, empty_library):
        status = empty_library.validate_library()
        assert status["total_references"] == 0
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_reference_library.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write the implementation**

Create `src/workflow_ace_step/reference_library.py`:

```python
"""Reference library management for mastering references by genre."""

from __future__ import annotations

import random
import shutil
from pathlib import Path

GENRE_ALIASES: dict[str, list[str]] = {
    "pop": ["pop", "synthpop", "indie pop", "dance pop", "tropical pop", "k-pop"],
    "rock": ["rock", "indie rock", "alternative", "punk", "grunge", "post-rock"],
    "electronic": ["electronic", "edm", "house", "techno", "trance", "dubstep", "synthwave", "lo-fi"],
    "hiphop": ["hip-hop", "hip hop", "hiphop", "rap", "trap", "boom bap"],
    "jazz": ["jazz", "smooth jazz", "bebop", "fusion", "bossa nova"],
    "metal": ["metal", "heavy metal", "death metal", "black metal", "metalcore", "progressive metal"],
    "sertanejo": ["sertanejo", "sertanejo universitario", "country brasileiro"],
    "mpb": ["mpb", "musica popular brasileira", "bossa", "samba", "forro"],
    "classical": ["classical", "orchestral", "chamber", "symphony"],
    "rnb": ["r&b", "rnb", "soul", "neo-soul", "funk"],
}

AUDIO_EXTENSIONS = {".flac", ".wav", ".mp3", ".aiff", ".ogg"}


class ReferenceLibrary:
    """Manages mastering reference tracks organized by genre."""

    def __init__(self, library_dir: Path):
        self.library_dir = library_dir

    def find_reference(self, genre: str) -> Path | None:
        """
        Find a reference track for the given genre.

        Search order:
        1. Exact genre directory name match
        2. Fuzzy match via GENRE_ALIASES
        3. Fallback to _default/
        4. None if nothing found
        """
        # 1. Exact match
        ref = self._pick_from_dir(self.library_dir / genre.lower().replace(" ", ""))
        if ref:
            return ref

        # 2. Fuzzy match via aliases
        resolved_genre = self._resolve_genre(genre)
        if resolved_genre:
            ref = self._pick_from_dir(self.library_dir / resolved_genre)
            if ref:
                return ref

        # 3. Fallback to _default
        ref = self._pick_from_dir(self.library_dir / "_default")
        if ref:
            return ref

        return None

    def list_genres(self) -> list[dict]:
        """List all genres with file counts. Excludes _default."""
        genres = []
        if not self.library_dir.exists():
            return genres

        for d in sorted(self.library_dir.iterdir()):
            if d.is_dir() and d.name != "_default" and not d.name.startswith("."):
                files = self._list_audio_files(d)
                if files:
                    genres.append({"genre": d.name, "count": len(files)})

        return genres

    def add_reference(self, genre: str, audio_path: Path) -> Path:
        """Copy an audio file into the genre directory."""
        if not audio_path.exists():
            raise FileNotFoundError(f"Source file not found: {audio_path}")

        genre_dir = self.library_dir / genre.lower().replace(" ", "")
        genre_dir.mkdir(parents=True, exist_ok=True)

        dest = genre_dir / audio_path.name
        shutil.copy2(audio_path, dest)
        return dest

    def validate_library(self) -> dict:
        """Validate the library structure and return status."""
        total = 0
        genres_found = []
        issues: list[str] = []

        if not self.library_dir.exists():
            return {
                "is_valid": False,
                "total_references": 0,
                "genres": [],
                "issues": ["Library directory does not exist"],
            }

        for d in self.library_dir.iterdir():
            if d.is_dir() and not d.name.startswith("."):
                files = self._list_audio_files(d)
                total += len(files)
                if files and d.name != "_default":
                    genres_found.append(d.name)

        return {
            "is_valid": len(issues) == 0,
            "total_references": total,
            "genres": genres_found,
            "issues": issues,
        }

    def _resolve_genre(self, query: str) -> str | None:
        """Resolve a genre query to a canonical genre directory name."""
        query_lower = query.lower()
        for canonical, aliases in GENRE_ALIASES.items():
            for alias in aliases:
                if alias in query_lower or query_lower in alias:
                    return canonical
        return None

    def _pick_from_dir(self, directory: Path) -> Path | None:
        """Pick a random audio file from a directory."""
        files = self._list_audio_files(directory)
        if not files:
            return None
        return random.choice(files)

    def _list_audio_files(self, directory: Path) -> list[Path]:
        """List all audio files in a directory."""
        if not directory.exists():
            return []
        return [f for f in directory.iterdir() if f.suffix.lower() in AUDIO_EXTENSIONS]
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_reference_library.py -v`
Expected: All tests PASS.

**Step 5: Commit**

```bash
git add src/workflow_ace_step/reference_library.py tests/test_reference_library.py
git commit -m "feat: add reference library with fuzzy genre matching and fallback"
```

---

## Task 7: Voice Validator (voice_validator.py)

**Files:**
- Create: `src/workflow_ace_step/voice_validator.py`
- Create: `tests/test_voice_validator.py`
- Create: `tests/conftest.py` (update with audio fixtures)

**Step 1: Update conftest.py with audio fixture helpers**

Update `tests/conftest.py`:

```python
"""Shared test fixtures."""

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf


@pytest.fixture
def make_wav(tmp_path):
    """Factory fixture to create WAV files for testing."""

    def _make(
        filename: str = "test.wav",
        duration_s: float = 10.0,
        sample_rate: int = 44100,
        channels: int = 1,
        silent: bool = False,
    ) -> Path:
        samples = int(duration_s * sample_rate)
        if silent:
            data = np.zeros((samples, channels) if channels > 1 else samples)
        else:
            t = np.linspace(0, duration_s, samples, endpoint=False)
            tone = 0.5 * np.sin(2 * np.pi * 440 * t)
            if channels > 1:
                data = np.column_stack([tone] * channels)
            else:
                data = tone

        path = tmp_path / filename
        sf.write(str(path), data, sample_rate)
        return path

    return _make
```

**Step 2: Write the failing tests**

Create `tests/test_voice_validator.py`:

```python
"""Tests for voice sample validation."""

from pathlib import Path

import pytest

from workflow_ace_step.voice_validator import VoiceValidator


@pytest.fixture
def validator():
    return VoiceValidator()


class TestValidation:
    def test_valid_mono_wav(self, validator, make_wav):
        path = make_wav("voice.wav", duration_s=10.0, channels=1)
        result = validator.validate(path)
        assert result.is_valid is True
        assert result.errors == []
        assert result.sample_rate == 44100
        assert result.channels == 1

    def test_valid_stereo_wav(self, validator, make_wav):
        path = make_wav("voice.wav", duration_s=10.0, channels=2)
        result = validator.validate(path)
        assert result.is_valid is True
        assert any("stereo" in w.lower() or "mono" in w.lower() for w in result.warnings)
        assert result.channels == 2

    def test_too_short(self, validator, make_wav):
        path = make_wav("short.wav", duration_s=2.0)
        result = validator.validate(path)
        assert any("short" in w.lower() or "duration" in w.lower() for w in result.warnings)

    def test_too_long(self, validator, make_wav):
        path = make_wav("long.wav", duration_s=60.0)
        result = validator.validate(path)
        assert any("long" in w.lower() or "duration" in w.lower() for w in result.warnings)

    def test_mostly_silent(self, validator, make_wav):
        path = make_wav("silent.wav", duration_s=10.0, silent=True)
        result = validator.validate(path)
        assert any("silent" in w.lower() or "silence" in w.lower() for w in result.warnings)

    def test_file_not_found(self, validator):
        result = validator.validate(Path("/nonexistent/voice.wav"))
        assert result.is_valid is False
        assert len(result.errors) > 0

    def test_invalid_extension(self, validator, tmp_path):
        bad = tmp_path / "voice.mp4"
        bad.write_bytes(b"not audio")
        result = validator.validate(bad)
        assert result.is_valid is False


class TestPreprocess:
    def test_stereo_to_mono(self, validator, make_wav):
        path = make_wav("stereo.wav", channels=2)
        processed = validator.preprocess(path)
        assert processed.exists()
        import soundfile as sf
        info = sf.info(str(processed))
        assert info.channels == 1

    def test_already_mono_no_change(self, validator, make_wav):
        path = make_wav("mono.wav", channels=1)
        processed = validator.preprocess(path)
        assert processed.exists()
```

**Step 3: Run tests to verify they fail**

Run: `uv run pytest tests/test_voice_validator.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 4: Write the implementation**

Create `src/workflow_ace_step/voice_validator.py`:

```python
"""Voice sample validation and preprocessing."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from workflow_ace_step.models import VoiceValidationResult

VALID_EXTENSIONS = {".wav", ".flac"}
MIN_DURATION = 5.0
MAX_DURATION = 30.0
MIN_SAMPLE_RATE = 16000
SILENCE_THRESHOLD = 0.01  # RMS below this is considered silence
MAX_SILENCE_RATIO = 0.7   # Warn if > 70% silence


class VoiceValidator:
    """Validates and preprocesses voice samples for ACE-Step."""

    def validate(self, audio_path: Path) -> VoiceValidationResult:
        """Validate a voice sample file."""
        errors: list[str] = []
        warnings: list[str] = []
        actions: list[str] = []

        if not audio_path.exists():
            return VoiceValidationResult(
                is_valid=False,
                warnings=[],
                errors=[f"File not found: {audio_path}"],
                suggested_actions=["Provide a valid file path"],
            )

        if audio_path.suffix.lower() not in VALID_EXTENSIONS:
            return VoiceValidationResult(
                is_valid=False,
                warnings=[],
                errors=[f"Unsupported format: {audio_path.suffix}. Use .wav or .flac"],
                suggested_actions=["Convert to WAV or FLAC format"],
            )

        try:
            info = sf.info(str(audio_path))
        except Exception as e:
            return VoiceValidationResult(
                is_valid=False,
                warnings=[],
                errors=[f"Cannot read audio file: {e}"],
                suggested_actions=["Ensure file is a valid audio file"],
            )

        sample_rate = info.samplerate
        channels = info.channels
        duration = info.duration

        # Check channels
        if channels > 1:
            warnings.append(f"Stereo file ({channels} channels). Will convert to mono.")
            actions.append("Convert to mono")

        # Check sample rate
        if sample_rate < MIN_SAMPLE_RATE:
            warnings.append(
                f"Low sample rate: {sample_rate}Hz. Minimum recommended: {MIN_SAMPLE_RATE}Hz."
            )
            actions.append(f"Resample to {MIN_SAMPLE_RATE}Hz or higher")

        # Check duration
        if duration < MIN_DURATION:
            warnings.append(
                f"Short duration: {duration:.1f}s. Recommended: {MIN_DURATION}-{MAX_DURATION}s."
            )
        elif duration > MAX_DURATION:
            warnings.append(
                f"Long duration: {duration:.1f}s. Recommended: {MIN_DURATION}-{MAX_DURATION}s."
            )

        # Check for silence
        try:
            data, _ = sf.read(str(audio_path), dtype="float32")
            if data.ndim > 1:
                data = np.mean(data, axis=1)

            # Calculate RMS in windows
            window_size = int(sample_rate * 0.1)  # 100ms windows
            if len(data) > window_size:
                num_windows = len(data) // window_size
                silent_windows = 0
                for i in range(num_windows):
                    window = data[i * window_size : (i + 1) * window_size]
                    rms = np.sqrt(np.mean(window ** 2))
                    if rms < SILENCE_THRESHOLD:
                        silent_windows += 1

                silence_ratio = silent_windows / num_windows
                if silence_ratio > MAX_SILENCE_RATIO:
                    warnings.append(
                        f"File is {silence_ratio:.0%} silence. "
                        "Voice sample should contain mostly vocal content."
                    )
        except Exception:
            pass  # Non-blocking: just skip silence analysis

        return VoiceValidationResult(
            is_valid=True,
            warnings=warnings,
            errors=errors,
            suggested_actions=actions,
            sample_rate=sample_rate,
            channels=channels,
            duration_seconds=duration,
        )

    def preprocess(self, audio_path: Path, output_dir: Path | None = None) -> Path:
        """
        Preprocess voice sample: convert to mono, ensure proper format.

        Returns path to processed file (may be same as input if no changes needed).
        """
        if output_dir is None:
            output_dir = audio_path.parent

        data, sample_rate = sf.read(str(audio_path), dtype="float32")
        needs_processing = False

        # Convert stereo to mono
        if data.ndim > 1:
            data = np.mean(data, axis=1)
            needs_processing = True

        if not needs_processing:
            return audio_path

        output_path = output_dir / f"{audio_path.stem}_processed.wav"
        sf.write(str(output_path), data, sample_rate)
        return output_path
```

**Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/test_voice_validator.py -v`
Expected: All tests PASS.

**Step 6: Commit**

```bash
git add src/workflow_ace_step/voice_validator.py tests/test_voice_validator.py tests/conftest.py
git commit -m "feat: add voice validator with preprocessing and silence detection"
```

---

## Task 8: Output Manager (output_manager.py)

**Files:**
- Create: `src/workflow_ace_step/output_manager.py`
- Create: `tests/test_output_manager.py`

**Step 1: Write the failing tests**

Create `tests/test_output_manager.py`:

```python
"""Tests for output manager."""

import json
from pathlib import Path

import pytest

from workflow_ace_step.models import GenerationResult, MasteringResult
from workflow_ace_step.output_manager import OutputManager


@pytest.fixture
def manager(tmp_path):
    return OutputManager(output_dir=tmp_path)


class TestCreateSession:
    def test_creates_directory_structure(self, manager):
        session = manager.create_session("my_song")
        assert session.exists()
        assert (session / "raw").is_dir()
        assert (session / "master").is_dir()

    def test_unique_timestamps(self, manager):
        s1 = manager.create_session("song")
        s2 = manager.create_session("song")
        assert s1 != s2

    def test_project_name_in_path(self, manager):
        session = manager.create_session("summer_vibes")
        assert "summer_vibes" in str(session)


class TestSaveMetadata:
    def test_saves_valid_json(self, manager):
        session = manager.create_session("test_song")
        gen_results = [
            GenerationResult(
                audio_path=Path("/tmp/raw1.flac"),
                generation_time_seconds=45.0,
                seed_used=42,
            ),
        ]
        master_results = [
            MasteringResult(
                output_path=Path("/tmp/master1.flac"),
                reference_used=Path("/tmp/ref.flac"),
                stems_used=False,
                vocal_boost_db=None,
                processing_time_seconds=5.0,
            ),
        ]
        metadata_path = manager.save_metadata(
            session_dir=session,
            project_name="test_song",
            style_description="pop",
            lyrics="[Verse 1]\nHello",
            voice_sample=Path("/tmp/voice.wav"),
            generation_results=gen_results,
            mastering_results=master_results,
        )
        assert metadata_path.exists()
        data = json.loads(metadata_path.read_text())
        assert data["project_name"] == "test_song"
        assert data["inputs"]["style_description"] == "pop"
        assert len(data["generation"]["variations"]) == 1

    def test_metadata_has_system_info(self, manager):
        session = manager.create_session("test")
        metadata_path = manager.save_metadata(
            session_dir=session,
            project_name="test",
            style_description="rock",
            lyrics="",
            voice_sample=Path("/tmp/v.wav"),
            generation_results=[],
            mastering_results=[],
        )
        data = json.loads(metadata_path.read_text())
        assert "system" in data
        assert "platform" in data["system"]


class TestSanitizeProjectName:
    def test_replaces_spaces(self, manager):
        name = manager._sanitize_name("my cool song")
        assert " " not in name

    def test_removes_special_chars(self, manager):
        name = manager._sanitize_name("song@#$%!")
        assert "@" not in name

    def test_lowercases(self, manager):
        name = manager._sanitize_name("My Song")
        assert name == name.lower()
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_output_manager.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write the implementation**

Create `src/workflow_ace_step/output_manager.py`:

```python
"""Output directory and metadata management."""

from __future__ import annotations

import json
import platform
import re
import sys
from datetime import datetime
from pathlib import Path

from workflow_ace_step.models import GenerationResult, MasteringResult


class OutputManager:
    """Manages output directory structure and metadata."""

    def __init__(self, output_dir: Path):
        self.output_dir = output_dir

    def create_session(self, project_name: str) -> Path:
        """Create a new output session directory with timestamp."""
        safe_name = self._sanitize_name(project_name)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")
        session_dir = self.output_dir / safe_name / timestamp

        session_dir.mkdir(parents=True, exist_ok=True)
        (session_dir / "raw").mkdir(exist_ok=True)
        (session_dir / "master").mkdir(exist_ok=True)

        return session_dir

    def save_metadata(
        self,
        session_dir: Path,
        project_name: str,
        style_description: str,
        lyrics: str,
        voice_sample: Path,
        generation_results: list[GenerationResult],
        mastering_results: list[MasteringResult],
        stems_enabled: bool = False,
    ) -> Path:
        """Save generation metadata as JSON."""
        metadata = {
            "version": "1.0",
            "created_at": datetime.now().isoformat(),
            "project_name": project_name,
            "inputs": {
                "style_description": style_description,
                "voice_sample": str(voice_sample),
                "language": "auto",
            },
            "generation": {
                "model": "ACE-Step 1.5",
                "task_type": "text2music",
                "audio_format": "flac",
                "use_cot_caption": True,
                "use_cot_metas": True,
                "variations": [
                    {
                        "seed": r.seed_used,
                        "generation_time_s": r.generation_time_seconds,
                        "file": str(r.audio_path),
                    }
                    for r in generation_results
                ],
            },
            "mastering": {
                "engine": "matchering-2.0",
                "stems_enabled": stems_enabled,
                "outputs": [
                    {
                        "file": str(r.output_path),
                        "reference_used": str(r.reference_used),
                        "vocal_boost_db": r.vocal_boost_db,
                        "processing_time_s": r.processing_time_seconds,
                    }
                    for r in mastering_results
                ],
            },
            "formatted_lyrics": lyrics,
            "system": {
                "platform": sys.platform,
                "python_version": platform.python_version(),
                "machine": platform.machine(),
            },
        }

        metadata_path = session_dir / "metadata.json"
        metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False))
        return metadata_path

    def _sanitize_name(self, name: str) -> str:
        """Sanitize project name for use as directory name."""
        name = name.lower().strip()
        name = re.sub(r"[^\w\s-]", "", name)
        name = re.sub(r"[\s]+", "_", name)
        return name or "untitled"
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_output_manager.py -v`
Expected: All tests PASS.

**Step 5: Commit**

```bash
git add src/workflow_ace_step/output_manager.py tests/test_output_manager.py
git commit -m "feat: add output manager with session creation and metadata"
```

---

## Task 9: ACE Client (ace_client.py)

**Files:**
- Create: `src/workflow_ace_step/ace_client.py`
- Create: `tests/test_ace_client.py`

**Step 1: Write the failing tests**

Create `tests/test_ace_client.py`:

```python
"""Tests for ACE-Step API client."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from workflow_ace_step.ace_client import ACEClient
from workflow_ace_step.models import ServerStatus


@pytest.fixture
def client():
    return ACEClient(base_url="http://localhost:8001")


class TestHealthCheck:
    @pytest.mark.asyncio
    async def test_healthy_server(self, client):
        mock_response = httpx.Response(200, json={"status": "ok"})
        with patch.object(client._client, "get", new_callable=AsyncMock, return_value=mock_response):
            status = await client.health_check()
            assert status.is_running is True

    @pytest.mark.asyncio
    async def test_unreachable_server(self, client):
        with patch.object(
            client._client, "get",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectError("Connection refused"),
        ):
            status = await client.health_check()
            assert status.is_running is False


class TestGenerate:
    @pytest.mark.asyncio
    async def test_successful_generation(self, client, tmp_path):
        output_file = tmp_path / "output.flac"
        output_file.write_bytes(b"fake-flac")

        mock_response = httpx.Response(
            200,
            json={
                "audio_path": str(output_file),
                "seed": 42,
                "generation_time": 30.5,
            },
        )
        with patch.object(
            client._client, "post",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            result = await client.generate({"task_type": "text2music", "seeds": [42]})
            assert result.seed_used == 42
            assert result.generation_time_seconds == 30.5

    @pytest.mark.asyncio
    async def test_server_error(self, client):
        mock_response = httpx.Response(500, json={"error": "OOM"})
        with patch.object(
            client._client, "post",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            with pytest.raises(RuntimeError, match="generation failed"):
                await client.generate({"task_type": "text2music", "seeds": [42]})


class TestGenerateBatch:
    @pytest.mark.asyncio
    async def test_batch_sequential(self, client, tmp_path):
        files = []
        for i in range(3):
            f = tmp_path / f"output_{i}.flac"
            f.write_bytes(b"fake-flac")
            files.append(f)

        responses = [
            httpx.Response(200, json={"audio_path": str(f), "seed": i * 10, "generation_time": 30.0})
            for i, f in enumerate(files)
        ]
        call_count = 0

        async def mock_post(*args, **kwargs):
            nonlocal call_count
            resp = responses[call_count]
            call_count += 1
            return resp

        with patch.object(client._client, "post", side_effect=mock_post):
            payloads = [{"task_type": "text2music", "seeds": [i * 10]} for i in range(3)]
            results = await client.generate_batch(payloads)
            assert len(results) == 3
            assert call_count == 3


class TestClose:
    @pytest.mark.asyncio
    async def test_close(self, client):
        with patch.object(client._client, "aclose", new_callable=AsyncMock):
            await client.close()
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_ace_client.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write the implementation**

Create `src/workflow_ace_step/ace_client.py`:

```python
"""HTTP client for the ACE-Step local API server."""

from __future__ import annotations

import time
from pathlib import Path

import httpx

from workflow_ace_step.models import GenerationResult, ServerStatus


class ACEClient:
    """Async client for communicating with the ACE-Step REST API."""

    def __init__(
        self,
        base_url: str = "http://localhost:8001",
        api_key: str | None = None,
        timeout: float = 600.0,
    ):
        headers = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            headers=headers,
        )

    async def health_check(self) -> ServerStatus:
        """Check if the ACE-Step server is running and responsive."""
        try:
            response = await self._client.get("/health")
            if response.status_code == 200:
                data = response.json()
                return ServerStatus(
                    is_running=True,
                    model_loaded=data.get("model"),
                    port=int(str(self._client.base_url).split(":")[-1].rstrip("/")),
                )
            return ServerStatus(is_running=False)
        except (httpx.ConnectError, httpx.TimeoutException):
            return ServerStatus(is_running=False)

    async def generate(self, payload: dict) -> GenerationResult:
        """
        Send a generation request to the ACE-Step API.

        Args:
            payload: JSON payload with generation parameters.

        Returns:
            GenerationResult with audio path and metadata.

        Raises:
            RuntimeError: If generation fails.
        """
        start = time.monotonic()
        response = await self._client.post("/generate", json=payload)

        if response.status_code != 200:
            error_detail = ""
            try:
                error_detail = response.json().get("error", response.text)
            except Exception:
                error_detail = response.text
            raise RuntimeError(f"ACE-Step generation failed (HTTP {response.status_code}): {error_detail}")

        data = response.json()
        elapsed = time.monotonic() - start

        return GenerationResult(
            audio_path=Path(data["audio_path"]),
            generation_time_seconds=data.get("generation_time", elapsed),
            seed_used=data.get("seed", payload.get("seeds", [0])[0]),
            model_metadata=data,
        )

    async def generate_batch(self, payloads: list[dict]) -> list[GenerationResult]:
        """Generate multiple variations sequentially."""
        results = []
        for payload in payloads:
            result = await self.generate(payload)
            results.append(result)
        return results

    async def close(self) -> None:
        """Close the HTTP client."""
        await self._client.aclose()
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_ace_client.py -v`
Expected: All tests PASS.

**Step 5: Commit**

```bash
git add src/workflow_ace_step/ace_client.py tests/test_ace_client.py
git commit -m "feat: add async ACE-Step API client with batch generation"
```

---

## Task 10: Server Manager (server_manager.py)

**Files:**
- Create: `src/workflow_ace_step/server_manager.py`
- Create: `tests/test_server_manager.py`

**Step 1: Write the failing tests**

Create `tests/test_server_manager.py`:

```python
"""Tests for the ACE-Step server manager."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from workflow_ace_step.models import ServerStatus
from workflow_ace_step.server_manager import ServerManager


@pytest.fixture
def manager(tmp_path):
    acestep_dir = tmp_path / "ACE-Step-1.5"
    acestep_dir.mkdir()
    return ServerManager(
        acestep_dir=acestep_dir,
        port=8001,
        host="127.0.0.1",
        lm_model_path="acestep-5Hz-lm-4B",
        api_key="test-key",
    )


class TestStatus:
    @pytest.mark.asyncio
    async def test_status_when_not_running(self, manager):
        with patch.object(manager, "_check_health", new_callable=AsyncMock, return_value=False):
            status = await manager.status()
            assert status.is_running is False

    @pytest.mark.asyncio
    async def test_status_when_running(self, manager):
        manager._process = MagicMock()
        manager._process.pid = 1234
        manager._process.returncode = None
        with patch.object(manager, "_check_health", new_callable=AsyncMock, return_value=True):
            status = await manager.status()
            assert status.is_running is True
            assert status.pid == 1234


class TestPortCheck:
    def test_port_in_valid_range(self, manager):
        assert 1 <= manager.port <= 65535

    def test_build_env(self, manager):
        env = manager._build_env()
        assert env["LM_MODEL_PATH"] == "acestep-5Hz-lm-4B"
        assert env["PORT"] == "8001"
        assert env["ACESTEP_API_KEY"] == "test-key"
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_server_manager.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write the implementation**

Create `src/workflow_ace_step/server_manager.py`:

```python
"""ACE-Step server lifecycle management."""

from __future__ import annotations

import asyncio
import os
import signal
from pathlib import Path

import httpx

from workflow_ace_step.models import ServerStatus


class ServerManager:
    """Manages the ACE-Step API server process."""

    def __init__(
        self,
        acestep_dir: Path,
        port: int = 8001,
        host: str = "127.0.0.1",
        lm_model_path: str = "acestep-5Hz-lm-4B",
        api_key: str = "local-dev-key",
        startup_timeout: int = 120,
    ):
        self.acestep_dir = acestep_dir
        self.port = port
        self.host = host
        self.lm_model_path = lm_model_path
        self.api_key = api_key
        self.startup_timeout = startup_timeout
        self._process: asyncio.subprocess.Process | None = None

    async def start(self) -> bool:
        """
        Start the ACE-Step API server.

        Returns True if server started successfully.
        """
        if await self._check_health():
            return True  # Already running

        env = self._build_env()

        self._process = await asyncio.create_subprocess_exec(
            "uv", "run", "acestep-api",
            cwd=str(self.acestep_dir),
            env={**os.environ, **env},
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        # Poll for health
        for _ in range(self.startup_timeout):
            if await self._check_health():
                return True
            await asyncio.sleep(1.0)

        return False

    async def stop(self) -> bool:
        """Stop the server gracefully."""
        if self._process is None:
            return True

        try:
            self._process.send_signal(signal.SIGTERM)
            try:
                await asyncio.wait_for(self._process.wait(), timeout=10.0)
            except asyncio.TimeoutError:
                self._process.kill()
                await self._process.wait()
        except ProcessLookupError:
            pass

        self._process = None
        return True

    async def status(self) -> ServerStatus:
        """Get current server status."""
        is_healthy = await self._check_health()
        pid = None
        if self._process and self._process.returncode is None:
            pid = self._process.pid

        return ServerStatus(
            is_running=is_healthy,
            pid=pid,
            port=self.port,
            model_loaded=self.lm_model_path if is_healthy else None,
        )

    async def ensure_running(self) -> bool:
        """Start server if not already running."""
        if await self._check_health():
            return True
        return await self.start()

    async def _check_health(self) -> bool:
        """Check if server responds to health check."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"http://{self.host}:{self.port}/health")
                return response.status_code == 200
        except (httpx.ConnectError, httpx.TimeoutException):
            return False

    def _build_env(self) -> dict[str, str]:
        """Build environment variables for the server process."""
        return {
            "LM_MODEL_PATH": self.lm_model_path,
            "PORT": str(self.port),
            "SERVER_NAME": self.host,
            "ACESTEP_API_KEY": self.api_key,
            "LANGUAGE": "en",
        }
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_server_manager.py -v`
Expected: All tests PASS.

**Step 5: Commit**

```bash
git add src/workflow_ace_step/server_manager.py tests/test_server_manager.py
git commit -m "feat: add server manager for ACE-Step lifecycle control"
```

---

## Task 11: Mastering Pipeline (mastering.py)

**Files:**
- Create: `src/workflow_ace_step/mastering.py`
- Create: `tests/test_mastering.py`

**Step 1: Write the failing tests**

Create `tests/test_mastering.py`:

```python
"""Tests for the mastering pipeline."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
import soundfile as sf

from workflow_ace_step.mastering import MasteringPipeline
from workflow_ace_step.reference_library import ReferenceLibrary


@pytest.fixture
def ref_library(tmp_path):
    pop_dir = tmp_path / "refs" / "pop"
    pop_dir.mkdir(parents=True)
    ref_file = pop_dir / "ref.flac"
    # Create a valid FLAC reference (sine wave)
    sr = 44100
    t = np.linspace(0, 5.0, int(sr * 5.0), endpoint=False)
    data = 0.5 * np.sin(2 * np.pi * 440 * t)
    sf.write(str(ref_file), data, sr)

    return ReferenceLibrary(tmp_path / "refs")


@pytest.fixture
def pipeline(ref_library):
    return MasteringPipeline(reference_library=ref_library)


@pytest.fixture
def target_flac(tmp_path):
    """Create a valid target FLAC file."""
    sr = 44100
    t = np.linspace(0, 5.0, int(sr * 5.0), endpoint=False)
    data = 0.3 * np.sin(2 * np.pi * 330 * t)
    path = tmp_path / "target.flac"
    sf.write(str(path), data, sr)
    return path


class TestMasteringPipeline:
    def test_master_with_matchering(self, pipeline, target_flac, tmp_path):
        output = tmp_path / "master.flac"
        with patch("workflow_ace_step.mastering.mg") as mock_mg:
            result = pipeline.master(
                target_path=target_flac,
                genre="pop",
                output_path=output,
            )
            assert mock_mg.process.called
            assert result.stems_used is False

    def test_master_with_override_reference(self, pipeline, target_flac, tmp_path):
        ref_override = tmp_path / "my_ref.flac"
        sr = 44100
        t = np.linspace(0, 3.0, int(sr * 3.0), endpoint=False)
        sf.write(str(ref_override), 0.5 * np.sin(2 * np.pi * 440 * t), sr)

        output = tmp_path / "master.flac"
        with patch("workflow_ace_step.mastering.mg") as mock_mg:
            result = pipeline.master(
                target_path=target_flac,
                genre="pop",
                reference_override=ref_override,
                output_path=output,
            )
            # Should use override, not library
            call_args = mock_mg.process.call_args
            assert str(ref_override) in str(call_args)

    def test_no_reference_found(self, tmp_path):
        empty_lib = ReferenceLibrary(tmp_path / "empty_refs")
        pip = MasteringPipeline(reference_library=empty_lib)
        target = tmp_path / "target.flac"
        sr = 44100
        t = np.linspace(0, 2.0, int(sr * 2.0), endpoint=False)
        sf.write(str(target), 0.3 * np.sin(2 * np.pi * 440 * t), sr)

        output = tmp_path / "master.flac"
        result = pip.master(target_path=target, genre="reggae", output_path=output)
        assert result is None  # Cannot master without reference


class TestStemSeparation:
    def test_boost_vocals(self, pipeline, tmp_path):
        sr = 44100
        t = np.linspace(0, 2.0, int(sr * 2.0), endpoint=False)
        vocal = 0.3 * np.sin(2 * np.pi * 440 * t)
        vocal_path = tmp_path / "vocals.wav"
        sf.write(str(vocal_path), vocal, sr)

        boosted_path = pipeline._boost_vocals(vocal_path, boost_db=3.0, output_dir=tmp_path)
        assert boosted_path.exists()

        original_data, _ = sf.read(str(vocal_path))
        boosted_data, _ = sf.read(str(boosted_path))
        # Boosted should have higher RMS
        assert np.sqrt(np.mean(boosted_data**2)) > np.sqrt(np.mean(original_data**2))
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_mastering.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write the implementation**

Create `src/workflow_ace_step/mastering.py`:

```python
"""Mastering pipeline using Matchering 2.0 and optional Demucs stem separation."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

import numpy as np
import soundfile as sf

try:
    import matchering as mg
except ImportError:
    mg = None  # type: ignore[assignment]

from workflow_ace_step.models import MasteringResult, StemPaths
from workflow_ace_step.reference_library import ReferenceLibrary


class MasteringPipeline:
    """Post-processing pipeline for commercial-quality mastering."""

    def __init__(self, reference_library: ReferenceLibrary):
        self.reference_library = reference_library

    def master(
        self,
        target_path: Path,
        genre: str,
        output_path: Path | None = None,
        reference_override: Path | None = None,
        enable_stems: bool = False,
        vocal_boost_db: float = 2.0,
    ) -> MasteringResult | None:
        """
        Master a target audio file using a reference track.

        Returns None if no reference is available.
        """
        start = time.monotonic()

        # Resolve reference
        if reference_override and reference_override.exists():
            reference = reference_override
        else:
            reference = self.reference_library.find_reference(genre)

        if reference is None:
            return None

        if output_path is None:
            output_path = target_path.parent / f"{target_path.stem}_master.flac"

        # Stem processing (optional)
        actual_target = target_path
        stems_used = False
        actual_boost: float | None = None

        if enable_stems:
            try:
                stems = self._separate_stems(target_path, target_path.parent / "stems")
                boosted_vocals = self._boost_vocals(
                    stems.vocals, vocal_boost_db, target_path.parent
                )
                actual_target = self._recombine_stems(
                    StemPaths(
                        vocals=boosted_vocals,
                        drums=stems.drums,
                        bass=stems.bass,
                        other=stems.other,
                    ),
                    target_path.parent,
                )
                stems_used = True
                actual_boost = vocal_boost_db
            except Exception:
                # Graceful degradation: fall back to non-stem processing
                actual_target = target_path

        # Run Matchering
        self._matchering_process(actual_target, reference, output_path)

        elapsed = time.monotonic() - start

        return MasteringResult(
            output_path=output_path,
            reference_used=reference,
            stems_used=stems_used,
            vocal_boost_db=actual_boost,
            processing_time_seconds=elapsed,
        )

    def _matchering_process(self, target: Path, reference: Path, output: Path) -> None:
        """Run Matchering on target with reference."""
        if mg is None:
            raise RuntimeError("matchering is not installed. Run: uv sync")

        mg.process(
            target=str(target),
            reference=str(reference),
            results=[
                mg.pcm24(str(output)),
            ],
        )

    def _separate_stems(self, audio_path: Path, output_dir: Path) -> StemPaths:
        """Separate audio into 4 stems using Demucs."""
        output_dir.mkdir(parents=True, exist_ok=True)

        result = subprocess.run(
            ["demucs", str(audio_path), "-o", str(output_dir)],
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            raise RuntimeError(f"Demucs failed: {result.stderr}")

        # Demucs outputs to output_dir/htdemucs/<filename>/
        stem_name = audio_path.stem
        stems_dir = output_dir / "htdemucs" / stem_name

        return StemPaths(
            vocals=stems_dir / "vocals.wav",
            drums=stems_dir / "drums.wav",
            bass=stems_dir / "bass.wav",
            other=stems_dir / "other.wav",
        )

    def _boost_vocals(
        self, vocal_path: Path, boost_db: float, output_dir: Path
    ) -> Path:
        """Apply gain boost to vocal stem."""
        data, sr = sf.read(str(vocal_path), dtype="float32")

        # Convert dB to linear gain
        gain = 10 ** (boost_db / 20)
        boosted = data * gain

        # Clip to prevent distortion
        boosted = np.clip(boosted, -1.0, 1.0)

        output_path = output_dir / f"{vocal_path.stem}_boosted.wav"
        sf.write(str(output_path), boosted, sr)
        return output_path

    def _recombine_stems(self, stems: StemPaths, output_dir: Path) -> Path:
        """Mix all stems back into a single file."""
        vocals, sr = sf.read(str(stems.vocals), dtype="float32")
        drums, _ = sf.read(str(stems.drums), dtype="float32")
        bass, _ = sf.read(str(stems.bass), dtype="float32")
        other, _ = sf.read(str(stems.other), dtype="float32")

        # Sum all stems
        combined = vocals + drums + bass + other

        # Normalize to prevent clipping
        peak = np.max(np.abs(combined))
        if peak > 0.99:
            combined = combined * (0.99 / peak)

        output_path = output_dir / "recombined.flac"
        sf.write(str(output_path), combined, sr)
        return output_path
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_mastering.py -v`
Expected: All tests PASS.

**Step 5: Commit**

```bash
git add src/workflow_ace_step/mastering.py tests/test_mastering.py
git commit -m "feat: add mastering pipeline with Matchering and optional stem separation"
```

---

## Task 12: CLI Entry Point (cli.py)

**Files:**
- Create: `src/workflow_ace_step/cli.py`
- Create: `tests/test_cli.py`

**Step 1: Write the failing tests**

Create `tests/test_cli.py`:

```python
"""Tests for the CLI entry point."""

from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from workflow_ace_step.cli import app

runner = CliRunner()


class TestCLIHelp:
    def test_main_help(self):
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "ace-music" in result.output.lower() or "generate" in result.output.lower()

    def test_generate_help(self):
        result = runner.invoke(app, ["generate", "--help"])
        assert result.exit_code == 0
        assert "--style" in result.output
        assert "--lyrics" in result.output
        assert "--voice" in result.output

    def test_server_help(self):
        result = runner.invoke(app, ["server", "--help"])
        assert result.exit_code == 0

    def test_references_help(self):
        result = runner.invoke(app, ["references", "--help"])
        assert result.exit_code == 0

    def test_config_help(self):
        result = runner.invoke(app, ["config", "--help"])
        assert result.exit_code == 0


class TestConfigCommands:
    def test_config_show(self):
        with patch("workflow_ace_step.cli.WorkflowConfig") as mock_config:
            mock_config.from_env.return_value = mock_config
            mock_config.acestep_dir = "/tmp"
            mock_config.acestep_port = 8001
            mock_config.acestep_host = "127.0.0.1"
            mock_config.lm_model_path = "acestep-5Hz-lm-4B"
            mock_config.default_variations = 3
            mock_config.default_audio_format = "flac"
            mock_config.reference_library_dir = "/tmp/refs"
            mock_config.output_dir = "/tmp/output"
            result = runner.invoke(app, ["config", "show"])
            assert result.exit_code == 0


class TestReferencesCommands:
    def test_list_empty(self, tmp_path):
        with patch("workflow_ace_step.cli.WorkflowConfig") as mock_config:
            cfg = mock_config.from_env.return_value
            cfg.reference_library_dir = tmp_path
            result = runner.invoke(app, ["references", "list"])
            assert result.exit_code == 0
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_cli.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write the implementation**

Create `src/workflow_ace_step/cli.py`:

```python
"""CLI entry point for ace-music."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from workflow_ace_step.config import WorkflowConfig
from workflow_ace_step.lyrics_formatter import LyricsFormatter
from workflow_ace_step.models import GenerationRequest
from workflow_ace_step.output_manager import OutputManager
from workflow_ace_step.prompt_builder import PromptBuilder
from workflow_ace_step.reference_library import ReferenceLibrary
from workflow_ace_step.voice_validator import VoiceValidator

app = typer.Typer(name="ace-music", help="Automacao local de geracao musical com ACE-Step 1.5.")
server_app = typer.Typer(help="Manage ACE-Step server.")
references_app = typer.Typer(help="Manage mastering reference library.")
config_app = typer.Typer(help="View and manage configuration.")

app.add_typer(server_app, name="server")
app.add_typer(references_app, name="references")
app.add_typer(config_app, name="config")

console = Console()


@app.command()
def generate(
    style: Optional[str] = typer.Option(None, "--style", "-s", help="Music style description"),
    lyrics: Optional[Path] = typer.Option(None, "--lyrics", "-l", help="Path to lyrics file (.txt)"),
    voice: Optional[Path] = typer.Option(None, "--voice", "-v", help="Path to voice sample (.wav/.flac)"),
    reference: Optional[Path] = typer.Option(None, "--reference", "-r", help="Override mastering reference"),
    stems: bool = typer.Option(False, "--stems", help="Enable stem separation for vocal boost"),
    variations: int = typer.Option(3, "--variations", "-n", help="Number of variations to generate"),
    output_dir: Optional[Path] = typer.Option(None, "--output-dir", "-o", help="Custom output directory"),
    verbose: bool = typer.Option(False, "--verbose", help="Show detailed output"),
):
    """Generate music with ACE-Step 1.5."""
    config = WorkflowConfig.from_env()

    # Interactive mode: prompt for missing inputs
    if style is None:
        style = typer.prompt("Music style description")
    if voice is None:
        voice_input = typer.prompt("Path to voice sample (.wav/.flac)")
        voice = Path(voice_input)
    if lyrics is None:
        lyrics_input = typer.prompt(
            "Path to lyrics file (.txt) or paste lyrics (end with empty line)",
            default="",
        )
        if lyrics_input and Path(lyrics_input).exists():
            lyrics = Path(lyrics_input)

    # Validate voice
    validator = VoiceValidator()
    voice_result = validator.validate(voice)
    if not voice_result.is_valid:
        for err in voice_result.errors:
            console.print(f"[red]Error:[/red] {err}")
        raise typer.Exit(1)
    for warn in voice_result.warnings:
        console.print(f"[yellow]Warning:[/yellow] {warn}")

    # Preprocess voice
    voice = validator.preprocess(voice)

    # Load and format lyrics
    formatter = LyricsFormatter()
    if lyrics and lyrics.exists():
        raw_lyrics = lyrics.read_text()
    elif lyrics:
        console.print(f"[red]Lyrics file not found:[/red] {lyrics}")
        raise typer.Exit(1)
    else:
        raw_lyrics = ""

    formatted = formatter.format(raw_lyrics)
    for warn in formatted.warnings:
        console.print(f"[yellow]Lyrics:[/yellow] {warn}")

    if formatted.formatted_text:
        validation = formatter.validate(formatted.formatted_text)
        if not validation.is_valid:
            for err in validation.errors:
                console.print(f"[yellow]Lyrics warning:[/yellow] {err}")

    console.print(f"[green]Formatted lyrics:[/green] {len(formatted.sections)} sections detected")

    # Build request
    request = GenerationRequest(
        style_description=style,
        formatted_lyrics=formatted.formatted_text,
        voice_sample_path=voice,
        reference_audio_path=reference,
        num_variations=variations,
        enable_stems=stems,
    )

    # Build payloads
    builder = PromptBuilder(lm_batch_chunk_size=config.lm_batch_chunk_size)
    payloads = builder.build_payloads(request)

    # Run generation
    asyncio.run(_run_generation(config, request, payloads, style, formatted, voice, stems, output_dir))


async def _run_generation(config, request, payloads, style, formatted, voice, stems, output_dir):
    """Async generation and mastering pipeline."""
    from workflow_ace_step.ace_client import ACEClient
    from workflow_ace_step.mastering import MasteringPipeline

    # Setup output
    out_dir = output_dir or config.output_dir
    output_mgr = OutputManager(output_dir=out_dir)
    project_name = style[:30].strip() if style else "untitled"
    session = output_mgr.create_session(project_name)

    # Connect to server
    client = ACEClient(
        base_url=config.base_url,
        api_key=config.acestep_api_key,
        timeout=float(config.generation_timeout_s),
    )

    try:
        status = await client.health_check()
        if not status.is_running:
            console.print("[red]ACE-Step server is not running.[/red]")
            console.print("Start it with: ace-music server start")
            raise typer.Exit(1)

        console.print(f"[green]Server OK[/green] ({config.base_url})")

        # Generate variations
        gen_results = []
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            for i, payload in enumerate(payloads):
                seed = payload["seeds"][0]
                task = progress.add_task(f"Generating variation {i+1}/{len(payloads)} (seed: {seed})...")
                result = await client.generate(payload)

                # Copy to session raw dir
                import shutil
                dest = session / "raw" / f"variacao_{i+1}_seed{seed}.flac"
                if result.audio_path.exists():
                    shutil.copy2(result.audio_path, dest)
                    result.audio_path = dest

                gen_results.append(result)
                progress.update(task, completed=True)
                console.print(f"  Variation {i+1}: {result.generation_time_seconds:.1f}s")

        # Mastering
        ref_lib = ReferenceLibrary(config.reference_library_dir)
        pipeline = MasteringPipeline(reference_library=ref_lib)
        master_results = []

        for i, gen_result in enumerate(gen_results):
            seed = gen_result.seed_used
            output_path = session / "master" / f"master_{i+1}_seed{seed}.flac"

            master_result = pipeline.master(
                target_path=gen_result.audio_path,
                genre=style,
                output_path=output_path,
                reference_override=request.reference_audio_path,
                enable_stems=stems,
                vocal_boost_db=config.default_vocal_boost_db,
            )

            if master_result:
                master_results.append(master_result)
                console.print(f"  Mastered {i+1}: {master_result.processing_time_seconds:.1f}s")
            else:
                console.print(f"  [yellow]Skipped mastering {i+1}: no reference found[/yellow]")

        # Save metadata
        output_mgr.save_metadata(
            session_dir=session,
            project_name=project_name,
            style_description=style,
            lyrics=formatted.formatted_text,
            voice_sample=voice,
            generation_results=gen_results,
            mastering_results=master_results,
            stems_enabled=stems,
        )

        console.print(f"\n[green bold]Output saved to:[/green bold] {session}")

    finally:
        await client.close()


# === Server commands ===

@server_app.command("start")
def server_start():
    """Start the ACE-Step API server."""
    config = WorkflowConfig.from_env()
    from workflow_ace_step.server_manager import ServerManager

    mgr = ServerManager(
        acestep_dir=config.acestep_dir,
        port=config.acestep_port,
        host=config.acestep_host,
        lm_model_path=config.lm_model_path,
        api_key=config.acestep_api_key,
        startup_timeout=config.server_startup_timeout_s,
    )

    console.print(f"Starting ACE-Step server on {config.base_url}...")
    success = asyncio.run(mgr.start())
    if success:
        console.print("[green]Server started successfully.[/green]")
    else:
        console.print("[red]Failed to start server.[/red]")
        raise typer.Exit(1)


@server_app.command("stop")
def server_stop():
    """Stop the ACE-Step API server."""
    console.print("Stopping server...")
    console.print("[yellow]Manual stop: find the process and kill it.[/yellow]")
    console.print("  lsof -i :8001 | grep LISTEN")


@server_app.command("status")
def server_status():
    """Check ACE-Step server status."""
    config = WorkflowConfig.from_env()
    from workflow_ace_step.ace_client import ACEClient

    client = ACEClient(base_url=config.base_url)

    async def check():
        status = await client.health_check()
        await client.close()
        return status

    status = asyncio.run(check())
    if status.is_running:
        console.print(f"[green]Server is running[/green] on {config.base_url}")
    else:
        console.print(f"[red]Server is not running[/red] on {config.base_url}")


# === References commands ===

@references_app.command("list")
def references_list():
    """List available mastering references by genre."""
    config = WorkflowConfig.from_env()
    lib = ReferenceLibrary(config.reference_library_dir)
    genres = lib.list_genres()

    if not genres:
        console.print("[yellow]No references found.[/yellow]")
        console.print(f"Add references with: ace-music references add <genre> <file>")
        return

    table = Table(title="Mastering References")
    table.add_column("Genre", style="cyan")
    table.add_column("Tracks", justify="right")
    for g in genres:
        table.add_row(g["genre"], str(g["count"]))
    console.print(table)


@references_app.command("add")
def references_add(
    genre: str = typer.Argument(..., help="Genre name (e.g., pop, rock, electronic)"),
    file: Path = typer.Argument(..., help="Path to reference audio file"),
):
    """Add a mastering reference track."""
    config = WorkflowConfig.from_env()
    lib = ReferenceLibrary(config.reference_library_dir)

    if not file.exists():
        console.print(f"[red]File not found:[/red] {file}")
        raise typer.Exit(1)

    dest = lib.add_reference(genre, file)
    console.print(f"[green]Added reference:[/green] {dest}")


# === Config commands ===

@config_app.command("show")
def config_show():
    """Show current configuration."""
    config = WorkflowConfig.from_env()

    table = Table(title="Configuration")
    table.add_column("Setting", style="cyan")
    table.add_column("Value")

    table.add_row("ACE-Step directory", str(config.acestep_dir))
    table.add_row("Server address", config.base_url)
    table.add_row("LM model", config.lm_model_path)
    table.add_row("Default variations", str(config.default_variations))
    table.add_row("Audio format", config.default_audio_format)
    table.add_row("References dir", str(config.reference_library_dir))
    table.add_row("Output dir", str(config.output_dir))

    console.print(table)


@config_app.command("init")
def config_init():
    """Initialize configuration files from templates."""
    import shutil

    project_root = Path.cwd()
    env_example = project_root / ".env.example"
    env_file = project_root / ".env"
    toml_example = project_root / "config.toml.example"
    toml_file = project_root / "config.toml"

    if env_example.exists() and not env_file.exists():
        shutil.copy2(env_example, env_file)
        console.print(f"[green]Created:[/green] {env_file}")
    elif env_file.exists():
        console.print(f"[yellow]Already exists:[/yellow] {env_file}")

    if toml_example.exists() and not toml_file.exists():
        shutil.copy2(toml_example, toml_file)
        console.print(f"[green]Created:[/green] {toml_file}")
    elif toml_file.exists():
        console.print(f"[yellow]Already exists:[/yellow] {toml_file}")

    console.print("\nEdit .env and config.toml with your settings.")
    console.print("Set ACESTEP_DIR to your ACE-Step-1.5 clone path.")
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_cli.py -v`
Expected: All tests PASS.

**Step 5: Verify CLI works**

Run: `uv run ace-music --help`
Expected: Help text with `generate`, `server`, `references`, `config` subcommands.

**Step 6: Commit**

```bash
git add src/workflow_ace_step/cli.py tests/test_cli.py
git commit -m "feat: add CLI entry point with generate, server, references, and config commands"
```

---

## Task 13: Run Full Test Suite

**Step 1: Run all tests**

Run: `uv run pytest tests/ -v --tb=short`
Expected: All tests PASS.

**Step 2: Run linter**

Run: `uv run ruff check src/ tests/`
Expected: No errors (or fix any issues found).

**Step 3: Verify CLI smoke test**

Run: `uv run ace-music --help && uv run ace-music generate --help && uv run ace-music server --help && uv run ace-music references --help && uv run ace-music config --help`
Expected: All help texts display correctly.

**Step 4: Commit any fixes**

```bash
git add -A
git commit -m "fix: resolve test and lint issues from full suite run"
```

---

## Task 14: Integration Verification

**Step 1: Verify project installs cleanly from scratch**

```bash
rm -rf .venv
uv sync --extra dev
uv run pytest tests/ -v
```
Expected: Clean install and all tests pass.

**Step 2: Verify ace-music entry point**

Run: `uv run ace-music config show`
Expected: Shows configuration table (with defaults since no .env exists).

**Step 3: Create final commit**

```bash
git add -A
git commit -m "chore: verify clean install and integration"
```

---

## Summary of Tasks

| Task | Module | Tests | Description |
|------|--------|-------|-------------|
| 1 | Scaffolding | - | Project structure, pyproject.toml, configs |
| 2 | models.py | test_models.py | All data models (dataclasses) |
| 3 | config.py | test_config.py | Config loading from env + TOML |
| 4 | lyrics_formatter.py | test_lyrics_formatter.py | Auto-tagging, validation, sanitization |
| 5 | prompt_builder.py | test_prompt_builder.py | ACE-Step payload construction |
| 6 | reference_library.py | test_reference_library.py | Genre-based reference management |
| 7 | voice_validator.py | test_voice_validator.py | Voice sample validation + preprocessing |
| 8 | output_manager.py | test_output_manager.py | Session directories + metadata.json |
| 9 | ace_client.py | test_ace_client.py | Async HTTP client for ACE-Step API |
| 10 | server_manager.py | test_server_manager.py | Server lifecycle (start/stop/health) |
| 11 | mastering.py | test_mastering.py | Matchering + Demucs pipeline |
| 12 | cli.py | test_cli.py | Typer CLI with all subcommands |
| 13 | - | All | Full test suite + lint pass |
| 14 | - | - | Integration verification |

**Total estimated time:** 6-8 hours of focused implementation.
