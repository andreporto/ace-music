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
