"""Tests for the lyrics formatter module."""

from pathlib import Path

import pytest

from workflow_ace_step.lyrics_formatter import LyricsFormatter

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def formatter():
    return LyricsFormatter()


class TestDetectExistingTags:
    def test_detects_tags_present(self, formatter):
        text = "[Verse 1]\nHello world\n\n[Chorus]\nLa la la"
        result = formatter.format(text)
        assert result.has_existing_tags is True

    def test_detects_no_tags(self, formatter):
        text = "Hello world\n\nLa la la"
        result = formatter.format(text)
        assert result.has_existing_tags is False

    def test_preserves_existing_tags(self, formatter):
        text = (FIXTURES / "lyrics_with_tags.txt").read_text()
        result = formatter.format(text)
        assert "[Verse 1]" in result.formatted_text
        assert "[Chorus]" in result.formatted_text
        assert "[Outro]" in result.formatted_text
        assert result.has_existing_tags is True


class TestAutoInsertTags:
    def test_inserts_verse_chorus_alternating(self, formatter):
        text = "Block one line one\nBlock one line two\n\nBlock two line one\nBlock two line two\n\nBlock three\n\nBlock four"
        result = formatter.format(text)
        assert "[Verse 1]" in result.formatted_text
        assert "[Chorus]" in result.formatted_text

    def test_detects_repeated_block_as_chorus(self, formatter):
        text = "Verse text here\nMore verse\n\nRepeated block\n\nDifferent verse\nMore lines\n\nRepeated block"
        result = formatter.format(text)
        # The repeated block should be tagged as Chorus
        chorus_count = result.formatted_text.count("[Chorus]")
        assert chorus_count >= 1

    def test_short_last_block_becomes_outro(self, formatter):
        text = "First verse line one\nFirst verse line two\n\nChorus goes here\nChorus line two\n\nSecond verse\nMore second verse\n\nBye"
        result = formatter.format(text)
        assert "[Outro]" in result.formatted_text

    def test_formats_untagged_file(self, formatter):
        text = (FIXTURES / "lyrics_without_tags.txt").read_text()
        result = formatter.format(text)
        assert "[Verse" in result.formatted_text
        assert "[Chorus]" in result.formatted_text


class TestValidation:
    def test_valid_lyrics(self, formatter):
        text = "[Verse 1]\nHello\n\n[Chorus]\nWorld"
        result = formatter.validate(text)
        assert result.is_valid is True
        assert result.errors == []

    def test_missing_chorus(self, formatter):
        text = "[Verse 1]\nHello world"
        result = formatter.validate(text)
        assert result.is_valid is False
        assert any("chorus" in e.lower() for e in result.errors)

    def test_missing_verse(self, formatter):
        text = "[Chorus]\nHello world"
        result = formatter.validate(text)
        assert result.is_valid is False
        assert any("verse" in e.lower() for e in result.errors)


class TestSanitization:
    def test_removes_emojis(self, formatter):
        text = "[Verse 1]\nHello world 🎵🎶\n\n[Chorus]\nSinging 🎤"
        result = formatter.format(text)
        assert "🎵" not in result.formatted_text
        assert "🎶" not in result.formatted_text
        assert "Hello world" in result.formatted_text

    def test_normalizes_line_endings(self, formatter):
        text = "[Verse 1]\r\nHello\r\n\r\n[Chorus]\r\nWorld"
        result = formatter.format(text)
        assert "\r" not in result.formatted_text


class TestInlineVocalTags:
    def test_preserves_vocal_modifiers(self, formatter):
        text = "[Verse 1]\n[whispered] Secret words\n\n[Chorus]\n[powerful belting] Loud and clear"
        result = formatter.format(text)
        assert "[whispered]" in result.formatted_text
        assert "[powerful belting]" in result.formatted_text


class TestSections:
    def test_parses_sections(self, formatter):
        text = "[Verse 1]\nLine one\nLine two\n\n[Chorus]\nChorus line"
        result = formatter.format(text)
        assert len(result.sections) == 2
        assert result.sections[0].tag == "Verse 1"
        assert result.sections[1].tag == "Chorus"


class TestEmptyInput:
    def test_empty_string(self, formatter):
        result = formatter.format("")
        assert result.formatted_text == ""
        assert len(result.warnings) > 0

    def test_whitespace_only(self, formatter):
        result = formatter.format("   \n\n   ")
        assert result.formatted_text == ""


class TestMinimalInput:
    def test_minimal_lyrics(self, formatter):
        text = (FIXTURES / "lyrics_minimal.txt").read_text()
        result = formatter.format(text)
        assert len(result.warnings) > 0  # Should warn about short lyrics
