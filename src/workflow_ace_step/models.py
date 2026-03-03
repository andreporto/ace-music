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
