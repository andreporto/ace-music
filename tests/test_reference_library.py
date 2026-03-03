"""Tests for the reference library module."""

from pathlib import Path

import pytest

from workflow_ace_step.reference_library import ReferenceLibrary


@pytest.fixture
def library_dir(tmp_path):
    # Create genre directories with dummy files
    pop_dir = tmp_path / "pop"
    pop_dir.mkdir()
    (pop_dir / "track_a.flac").write_bytes(b"fake-flac-a")
    (pop_dir / "track_b.flac").write_bytes(b"fake-flac-b")

    rock_dir = tmp_path / "rock"
    rock_dir.mkdir()
    (rock_dir / "rock_track.flac").write_bytes(b"fake-flac-r")

    default_dir = tmp_path / "_default"
    default_dir.mkdir()
    (default_dir / "general.flac").write_bytes(b"fake-flac-d")

    return tmp_path


@pytest.fixture
def library(library_dir):
    return ReferenceLibrary(library_dir)


@pytest.fixture
def empty_library(tmp_path):
    return ReferenceLibrary(tmp_path)


class TestFindReference:
    def test_finds_exact_genre(self, library):
        ref = library.find_reference("pop")
        assert ref is not None
        assert ref.parent.name == "pop"
        assert ref.suffix == ".flac"

    def test_finds_fuzzy_genre(self, library):
        ref = library.find_reference("tropical pop")
        assert ref is not None
        assert ref.parent.name == "pop"

    def test_finds_indie_rock(self, library):
        ref = library.find_reference("indie rock")
        assert ref is not None
        assert ref.parent.name == "rock"

    def test_falls_back_to_default(self, library):
        ref = library.find_reference("reggae")
        assert ref is not None
        assert ref.parent.name == "_default"

    def test_returns_none_when_empty(self, empty_library):
        ref = empty_library.find_reference("pop")
        assert ref is None


class TestListGenres:
    def test_lists_genres(self, library):
        genres = library.list_genres()
        names = [g["genre"] for g in genres]
        assert "pop" in names
        assert "rock" in names

    def test_includes_counts(self, library):
        genres = library.list_genres()
        pop = next(g for g in genres if g["genre"] == "pop")
        assert pop["count"] == 2

    def test_excludes_default(self, library):
        genres = library.list_genres()
        names = [g["genre"] for g in genres]
        assert "_default" not in names


class TestAddReference:
    def test_adds_to_existing_genre(self, library, library_dir, tmp_path):
        src = tmp_path / "new_track.flac"
        src.write_bytes(b"new-flac")
        result = library.add_reference("pop", src)
        assert result.parent.name == "pop"
        assert result.exists()

    def test_creates_new_genre_dir(self, library, library_dir, tmp_path):
        src = tmp_path / "jazz_track.flac"
        src.write_bytes(b"jazz-flac")
        result = library.add_reference("jazz", src)
        assert result.parent.name == "jazz"
        assert result.exists()
        assert (library_dir / "jazz").is_dir()

    def test_raises_on_missing_source(self, library):
        with pytest.raises(FileNotFoundError):
            library.add_reference("pop", Path("/nonexistent.flac"))


class TestValidateLibrary:
    def test_valid_library(self, library):
        status = library.validate_library()
        assert status["is_valid"] is True
        assert status["total_references"] >= 3

    def test_empty_library(self, empty_library):
        status = empty_library.validate_library()
        assert status["total_references"] == 0
