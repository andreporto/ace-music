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
