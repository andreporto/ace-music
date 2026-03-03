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
MAX_SILENCE_RATIO = 0.7  # Warn if > 70% silence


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
                    rms = np.sqrt(np.mean(window**2))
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
