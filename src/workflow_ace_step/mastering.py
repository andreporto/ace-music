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

    def _boost_vocals(self, vocal_path: Path, boost_db: float, output_dir: Path) -> Path:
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
