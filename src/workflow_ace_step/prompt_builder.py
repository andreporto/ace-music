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
