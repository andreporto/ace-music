"""Reference library management for mastering references by genre."""

from __future__ import annotations

import random
import shutil
from pathlib import Path

GENRE_ALIASES: dict[str, list[str]] = {
    "pop": ["pop", "synthpop", "indie pop", "dance pop", "tropical pop", "k-pop"],
    "rock": ["rock", "indie rock", "alternative", "punk", "grunge", "post-rock"],
    "electronic": [
        "electronic",
        "edm",
        "house",
        "techno",
        "trance",
        "dubstep",
        "synthwave",
        "lo-fi",
    ],
    "hiphop": ["hip-hop", "hip hop", "hiphop", "rap", "trap", "boom bap"],
    "jazz": ["jazz", "smooth jazz", "bebop", "fusion", "bossa nova"],
    "metal": [
        "metal",
        "heavy metal",
        "death metal",
        "black metal",
        "metalcore",
        "progressive metal",
    ],
    "sertanejo": ["sertanejo", "sertanejo universitario", "country brasileiro"],
    "mpb": ["mpb", "musica popular brasileira", "bossa", "samba", "forro"],
    "classical": ["classical", "orchestral", "chamber", "symphony"],
    "rnb": ["r&b", "rnb", "soul", "neo-soul", "funk"],
}

AUDIO_EXTENSIONS = {".flac", ".wav", ".mp3", ".aiff", ".ogg"}


class ReferenceLibrary:
    """Manages mastering reference tracks organized by genre."""

    def __init__(self, library_dir: Path):
        self.library_dir = library_dir

    def find_reference(self, genre: str) -> Path | None:
        """
        Find a reference track for the given genre.

        Search order:
        1. Exact genre directory name match
        2. Fuzzy match via GENRE_ALIASES
        3. Fallback to _default/
        4. None if nothing found
        """
        # 1. Exact match
        ref = self._pick_from_dir(self.library_dir / genre.lower().replace(" ", ""))
        if ref:
            return ref

        # 2. Fuzzy match via aliases
        resolved_genre = self._resolve_genre(genre)
        if resolved_genre:
            ref = self._pick_from_dir(self.library_dir / resolved_genre)
            if ref:
                return ref

        # 3. Fallback to _default
        ref = self._pick_from_dir(self.library_dir / "_default")
        if ref:
            return ref

        return None

    def list_genres(self) -> list[dict]:
        """List all genres with file counts. Excludes _default."""
        genres = []
        if not self.library_dir.exists():
            return genres

        for d in sorted(self.library_dir.iterdir()):
            if d.is_dir() and d.name != "_default" and not d.name.startswith("."):
                files = self._list_audio_files(d)
                if files:
                    genres.append({"genre": d.name, "count": len(files)})

        return genres

    def add_reference(self, genre: str, audio_path: Path) -> Path:
        """Copy an audio file into the genre directory."""
        if not audio_path.exists():
            raise FileNotFoundError(f"Source file not found: {audio_path}")

        genre_dir = self.library_dir / genre.lower().replace(" ", "")
        genre_dir.mkdir(parents=True, exist_ok=True)

        dest = genre_dir / audio_path.name
        shutil.copy2(audio_path, dest)
        return dest

    def validate_library(self) -> dict:
        """Validate the library structure and return status."""
        total = 0
        genres_found = []
        issues: list[str] = []

        if not self.library_dir.exists():
            return {
                "is_valid": False,
                "total_references": 0,
                "genres": [],
                "issues": ["Library directory does not exist"],
            }

        for d in self.library_dir.iterdir():
            if d.is_dir() and not d.name.startswith("."):
                files = self._list_audio_files(d)
                total += len(files)
                if files and d.name != "_default":
                    genres_found.append(d.name)

        return {
            "is_valid": len(issues) == 0,
            "total_references": total,
            "genres": genres_found,
            "issues": issues,
        }

    def _resolve_genre(self, query: str) -> str | None:
        """Resolve a genre query to a canonical genre directory name."""
        query_lower = query.lower()
        for canonical, aliases in GENRE_ALIASES.items():
            for alias in aliases:
                if alias in query_lower or query_lower in alias:
                    return canonical
        return None

    def _pick_from_dir(self, directory: Path) -> Path | None:
        """Pick a random audio file from a directory."""
        files = self._list_audio_files(directory)
        if not files:
            return None
        return random.choice(files)

    def _list_audio_files(self, directory: Path) -> list[Path]:
        """List all audio files in a directory."""
        if not directory.exists():
            return []
        return [f for f in directory.iterdir() if f.suffix.lower() in AUDIO_EXTENSIONS]
