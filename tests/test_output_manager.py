"""Tests for output manager."""

import json
from pathlib import Path

import pytest

from workflow_ace_step.models import GenerationResult, MasteringResult
from workflow_ace_step.output_manager import OutputManager


@pytest.fixture
def manager(tmp_path):
    return OutputManager(output_dir=tmp_path)


class TestCreateSession:
    def test_creates_directory_structure(self, manager):
        session = manager.create_session("my_song")
        assert session.exists()
        assert (session / "raw").is_dir()
        assert (session / "master").is_dir()

    def test_unique_timestamps(self, manager):
        s1 = manager.create_session("song")
        s2 = manager.create_session("song")
        assert s1 != s2

    def test_project_name_in_path(self, manager):
        session = manager.create_session("summer_vibes")
        assert "summer_vibes" in str(session)


class TestSaveMetadata:
    def test_saves_valid_json(self, manager):
        session = manager.create_session("test_song")
        gen_results = [
            GenerationResult(
                audio_path=Path("/tmp/raw1.flac"),
                generation_time_seconds=45.0,
                seed_used=42,
            ),
        ]
        master_results = [
            MasteringResult(
                output_path=Path("/tmp/master1.flac"),
                reference_used=Path("/tmp/ref.flac"),
                stems_used=False,
                vocal_boost_db=None,
                processing_time_seconds=5.0,
            ),
        ]
        metadata_path = manager.save_metadata(
            session_dir=session,
            project_name="test_song",
            style_description="pop",
            lyrics="[Verse 1]\nHello",
            voice_sample=Path("/tmp/voice.wav"),
            generation_results=gen_results,
            mastering_results=master_results,
        )
        assert metadata_path.exists()
        data = json.loads(metadata_path.read_text())
        assert data["project_name"] == "test_song"
        assert data["inputs"]["style_description"] == "pop"
        assert len(data["generation"]["variations"]) == 1

    def test_metadata_has_system_info(self, manager):
        session = manager.create_session("test")
        metadata_path = manager.save_metadata(
            session_dir=session,
            project_name="test",
            style_description="rock",
            lyrics="",
            voice_sample=Path("/tmp/v.wav"),
            generation_results=[],
            mastering_results=[],
        )
        data = json.loads(metadata_path.read_text())
        assert "system" in data
        assert "platform" in data["system"]


class TestSanitizeProjectName:
    def test_replaces_spaces(self, manager):
        name = manager._sanitize_name("my cool song")
        assert " " not in name

    def test_removes_special_chars(self, manager):
        name = manager._sanitize_name("song@#$%!")
        assert "@" not in name

    def test_lowercases(self, manager):
        name = manager._sanitize_name("My Song")
        assert name == name.lower()
