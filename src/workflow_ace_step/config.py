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
            reference_library_dir=Path(os.environ.get("REFERENCE_LIBRARY_DIR", "./references")),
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
