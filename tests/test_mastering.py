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
