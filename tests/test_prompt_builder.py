"""Tests for the prompt builder module."""

from pathlib import Path

import pytest

from workflow_ace_step.models import GenerationRequest
from workflow_ace_step.prompt_builder import PromptBuilder


@pytest.fixture
def builder():
    return PromptBuilder()


@pytest.fixture
def sample_request(tmp_path):
    voice = tmp_path / "voice.wav"
    voice.touch()
    return GenerationRequest(
        style_description="pop, uplifting, bright, synth pads",
        formatted_lyrics="[Verse 1]\nHello world\n\n[Chorus]\nLa la la",
        voice_sample_path=voice,
        num_variations=3,
    )


class TestBuildPayloads:
    def test_returns_correct_number_of_payloads(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        assert len(payloads) == 3

    def test_always_sets_text2music(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["task_type"] == "text2music"

    def test_always_sets_flac_format(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["audio_format"] == "flac"

    def test_always_enables_cot_caption(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["use_cot_caption"] is True

    def test_always_enables_cot_metas(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["use_cot_metas"] is True

    def test_generates_unique_seeds(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        seeds = [p["seeds"][0] for p in payloads]
        assert len(set(seeds)) == 3  # All unique

    def test_includes_reference_audio_path(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["reference_audio"] == str(sample_request.voice_sample_path.resolve())

    def test_caption_from_style(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["caption"] == "pop, uplifting, bright, synth pads"

    def test_lyrics_included(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert "[Verse 1]" in p["lyrics"]
            assert "[Chorus]" in p["lyrics"]

    def test_instrumental_false_by_default(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["instrumental"] is False

    def test_batch_chunk_size(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request)
        for p in payloads:
            assert p["lm_batch_chunk_size"] == 256


class TestInstrumentalMode:
    def test_empty_lyrics_sets_instrumental(self, builder, tmp_path):
        voice = tmp_path / "voice.wav"
        voice.touch()
        request = GenerationRequest(
            style_description="jazz, smooth",
            formatted_lyrics="",
            voice_sample_path=voice,
        )
        payloads = builder.build_payloads(request)
        for p in payloads:
            assert p["instrumental"] is True


class TestSeedReproducibility:
    def test_explicit_seeds(self, builder, sample_request):
        payloads = builder.build_payloads(sample_request, seeds=[42, 137, 256])
        assert payloads[0]["seeds"] == [42]
        assert payloads[1]["seeds"] == [137]
        assert payloads[2]["seeds"] == [256]

    def test_seeds_count_must_match_variations(self, builder, sample_request):
        with pytest.raises(ValueError, match="seeds"):
            builder.build_payloads(sample_request, seeds=[42])
