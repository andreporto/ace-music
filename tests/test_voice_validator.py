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
