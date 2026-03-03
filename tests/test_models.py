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
