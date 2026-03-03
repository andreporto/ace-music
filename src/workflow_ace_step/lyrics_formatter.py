"""Lyrics formatting and validation for ACE-Step."""

from __future__ import annotations

import re
from collections import Counter

from workflow_ace_step.models import FormattedLyrics, Section, ValidationResult

# Structural tags that define song sections
STRUCTURAL_TAGS = {
    "Intro",
    "Verse",
    "Verse 1",
    "Verse 2",
    "Verse 3",
    "Verse 4",
    "Pre-Chorus",
    "Chorus",
    "Bridge",
    "Outro",
    "Instrumental",
    "Break",
    "Hook",
}

# Inline vocal modifier tags (preserved as-is, not treated as structural)
VOCAL_TAGS = {
    "whispered",
    "falsetto",
    "raspy vocal",
    "powerful belting",
    "spoken word",
    "ad-lib",
}

ALL_KNOWN_TAGS = STRUCTURAL_TAGS | VOCAL_TAGS

TAG_PATTERN = re.compile(r"^\[([^\]]+)\]\s*$", re.MULTILINE)
INLINE_TAG_PATTERN = re.compile(r"\[([^\]]+)\]")
EMOJI_PATTERN = re.compile(
    "["
    "\U0001f600-\U0001f64f"
    "\U0001f300-\U0001f5ff"
    "\U0001f680-\U0001f6ff"
    "\U0001f1e0-\U0001f1ff"
    "\U00002702-\U000027b0"
    "\U0001f900-\U0001f9ff"
    "\U0001fa00-\U0001fa6f"
    "\U0001fa70-\U0001faff"
    "\U00002600-\U000026ff"
    "\U0000fe0f"
    "]+",
    flags=re.UNICODE,
)


class LyricsFormatter:
    """Formats raw lyrics text with structural tags for ACE-Step."""

    def format(self, raw_text: str, language: str = "auto") -> FormattedLyrics:
        """Format raw lyrics, inserting structural tags if missing."""
        warnings: list[str] = []

        # Sanitize
        text = self._sanitize(raw_text)

        if not text.strip():
            return FormattedLyrics(
                formatted_text="",
                sections=[],
                warnings=["Empty lyrics input. Will generate instrumental."],
                has_existing_tags=False,
            )

        has_tags = self._has_structural_tags(text)

        if has_tags:
            formatted = text
        else:
            formatted = self._auto_insert_tags(text, warnings)

        sections = self._parse_sections(formatted)

        if len(text.strip().splitlines()) < 4:
            warnings.append("Very short lyrics (< 4 lines). Quality may be affected.")

        return FormattedLyrics(
            formatted_text=formatted,
            sections=sections,
            warnings=warnings,
            has_existing_tags=has_tags,
        )

    def validate(self, formatted_text: str) -> ValidationResult:
        """Validate that formatted lyrics meet minimum requirements."""
        errors: list[str] = []
        warnings: list[str] = []

        if not formatted_text.strip():
            return ValidationResult(is_valid=True, errors=[], warnings=["Empty lyrics"])

        tags_found = [m.group(1) for m in TAG_PATTERN.finditer(formatted_text)]

        has_verse = any(t.startswith("Verse") for t in tags_found)
        has_chorus = any(t == "Chorus" for t in tags_found)

        if not has_verse:
            errors.append("No [Verse] tag found. At least one verse is required.")
        if not has_chorus:
            errors.append("No [Chorus] tag found. At least one chorus is required.")

        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
        )

    def _sanitize(self, text: str) -> str:
        """Remove emojis, normalize line endings."""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = EMOJI_PATTERN.sub("", text)
        # Clean up extra spaces left by emoji removal
        text = re.sub(r" +", " ", text)
        # Strip trailing spaces per line
        lines = [line.rstrip() for line in text.split("\n")]
        return "\n".join(lines)

    def _has_structural_tags(self, text: str) -> bool:
        """Check if text already contains structural section tags."""
        for match in TAG_PATTERN.finditer(text):
            tag = match.group(1)
            # Check against known structural tags (case-insensitive prefix match)
            for known in STRUCTURAL_TAGS:
                if tag.lower().startswith(known.lower()):
                    return True
        return False

    def _auto_insert_tags(self, text: str, warnings: list[str]) -> str:
        """Insert [Verse N], [Chorus], [Outro] tags into untagged lyrics."""
        blocks = self._split_into_blocks(text)

        if not blocks:
            return text

        # Detect repeated blocks (likely chorus)
        block_texts = [b.strip() for b in blocks]
        counts = Counter(block_texts)
        repeated = {txt for txt, count in counts.items() if count >= 2}

        tagged_blocks: list[str] = []
        verse_num = 1

        for i, block in enumerate(block_texts):
            is_last = i == len(block_texts) - 1
            line_count = len(block.strip().splitlines())

            if block in repeated:
                tagged_blocks.append(f"[Chorus]\n{block}")
            elif is_last and line_count <= 2:
                tagged_blocks.append(f"[Outro]\n{block}")
            else:
                tagged_blocks.append(f"[Verse {verse_num}]\n{block}")
                verse_num += 1

        result = "\n\n".join(tagged_blocks)

        # Ensure at least one chorus exists even without repeats
        if "[Chorus]" not in result and len(block_texts) >= 2:
            # Make the second block a chorus
            tagged_blocks_fixed: list[str] = []
            verse_num = 1
            for i, block in enumerate(block_texts):
                is_last = i == len(block_texts) - 1
                line_count = len(block.strip().splitlines())

                if i == 1:
                    tagged_blocks_fixed.append(f"[Chorus]\n{block}")
                elif is_last and line_count <= 2 and i > 1:
                    tagged_blocks_fixed.append(f"[Outro]\n{block}")
                else:
                    tagged_blocks_fixed.append(f"[Verse {verse_num}]\n{block}")
                    verse_num += 1

            result = "\n\n".join(tagged_blocks_fixed)

        warnings.append("Auto-inserted structural tags. Review for accuracy.")
        return result

    def _split_into_blocks(self, text: str) -> list[str]:
        """Split text into blocks separated by blank lines."""
        blocks = re.split(r"\n\s*\n", text.strip())
        return [b.strip() for b in blocks if b.strip()]

    def _parse_sections(self, text: str) -> list[Section]:
        """Parse formatted text into Section objects."""
        sections: list[Section] = []
        lines = text.split("\n")
        current_tag: str | None = None
        current_content_lines: list[str] = []
        current_line_number = 0

        for i, line in enumerate(lines):
            tag_match = TAG_PATTERN.match(line + "\n")
            if tag_match:
                tag_text = tag_match.group(1)
                # Only treat as section header if it's a structural tag
                is_structural = any(tag_text.lower().startswith(t.lower()) for t in STRUCTURAL_TAGS)
                if is_structural:
                    if current_tag is not None:
                        sections.append(
                            Section(
                                tag=current_tag,
                                content="\n".join(current_content_lines).strip(),
                                line_number=current_line_number,
                            )
                        )
                    current_tag = tag_text
                    current_content_lines = []
                    current_line_number = i + 1
                else:
                    current_content_lines.append(line)
            else:
                current_content_lines.append(line)

        if current_tag is not None:
            sections.append(
                Section(
                    tag=current_tag,
                    content="\n".join(current_content_lines).strip(),
                    line_number=current_line_number,
                )
            )

        return sections
