"""Unified diff parser.

Parses `git`/GitHub unified diffs into structured files with hunks and lines.
Critically, it maps each added/context line to:
  - its line number in the new file (used for inline review comments)
  - its position in the diff (GitHub's legacy `position` field)

GitHub's review comment API accepts either `line` (new-file line number,
preferred) or `position` (offset within the file's patch). We compute both.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_DIFF_GIT_RE = re.compile(r"^diff --git a/(.+?) b/(.+)$")


class LineType(str, Enum):
    added = "added"
    removed = "removed"
    context = "context"


@dataclass
class DiffLine:
    type: LineType
    content: str
    new_lineno: int | None  # line number in the new file (None for removed)
    old_lineno: int | None  # line number in the old file (None for added)
    position: int  # offset within the file patch (1-based, GitHub style)


@dataclass
class Hunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    header: str
    lines: list[DiffLine] = field(default_factory=list)


@dataclass
class FileDiff:
    path: str
    old_path: str
    is_new: bool = False
    is_deleted: bool = False
    is_rename: bool = False
    is_binary: bool = False
    hunks: list[Hunk] = field(default_factory=list)

    @property
    def additions(self) -> int:
        return sum(
            1 for h in self.hunks for ln in h.lines if ln.type is LineType.added
        )

    @property
    def deletions(self) -> int:
        return sum(
            1 for h in self.hunks for ln in h.lines if ln.type is LineType.removed
        )

    @property
    def added_lines(self) -> list[DiffLine]:
        return [
            ln for h in self.hunks for ln in h.lines if ln.type is LineType.added
        ]

    def patch_text(self) -> str:
        """Reconstruct the unified patch body for this file (hunks only)."""
        out: list[str] = []
        for hunk in self.hunks:
            out.append(hunk.header)
            for ln in hunk.lines:
                prefix = {
                    LineType.added: "+",
                    LineType.removed: "-",
                    LineType.context: " ",
                }[ln.type]
                out.append(f"{prefix}{ln.content}")
        return "\n".join(out)


def parse_unified_diff(diff_text: str) -> list[FileDiff]:
    """Parse a multi-file unified diff into a list of FileDiff objects."""
    files: list[FileDiff] = []
    current: FileDiff | None = None
    current_hunk: Hunk | None = None
    position = 0  # resets per file (GitHub counts from first @@ of the file)
    new_lineno = 0
    old_lineno = 0

    lines = diff_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]

        git_match = _DIFF_GIT_RE.match(line)
        if git_match:
            current = FileDiff(path=git_match.group(2), old_path=git_match.group(1))
            files.append(current)
            current_hunk = None
            position = 0
            i += 1
            continue

        if current is None:
            i += 1
            continue

        if line.startswith("new file mode"):
            current.is_new = True
        elif line.startswith("deleted file mode"):
            current.is_deleted = True
        elif line.startswith("rename from") or line.startswith("rename to"):
            current.is_rename = True
        elif line.startswith("Binary files") or line.startswith("GIT binary patch"):
            current.is_binary = True
        elif line.startswith("--- "):
            current.old_path = line[4:].removeprefix("a/")
        elif line.startswith("+++ "):
            current.path = line[4:].removeprefix("b/")
        else:
            hunk_match = _HUNK_RE.match(line)
            if hunk_match:
                old_start = int(hunk_match.group(1))
                old_count = int(hunk_match.group(2) or 1)
                new_start = int(hunk_match.group(3))
                new_count = int(hunk_match.group(4) or 1)
                current_hunk = Hunk(
                    old_start=old_start,
                    old_count=old_count,
                    new_start=new_start,
                    new_count=new_count,
                    header=line,
                )
                current.hunks.append(current_hunk)
                new_lineno = new_start
                old_lineno = old_start
                position += 1  # the @@ header occupies a position slot
            elif current_hunk is not None:
                position += 1
                if line.startswith("+"):
                    current_hunk.lines.append(
                        DiffLine(
                            type=LineType.added,
                            content=line[1:],
                            new_lineno=new_lineno,
                            old_lineno=None,
                            position=position,
                        )
                    )
                    new_lineno += 1
                elif line.startswith("-"):
                    current_hunk.lines.append(
                        DiffLine(
                            type=LineType.removed,
                            content=line[1:],
                            new_lineno=None,
                            old_lineno=old_lineno,
                            position=position,
                        )
                    )
                    old_lineno += 1
                elif line.startswith("\\"):
                    # "\ No newline at end of file" — does not advance counters
                    pass
                else:
                    # context line (leading space, or empty line in patch)
                    content = line[1:] if line.startswith(" ") else line
                    current_hunk.lines.append(
                        DiffLine(
                            type=LineType.context,
                            content=content,
                            new_lineno=new_lineno,
                            old_lineno=old_lineno,
                            position=position,
                        )
                    )
                    new_lineno += 1
                    old_lineno += 1
        i += 1

    return files


def position_for_line(file_diff: FileDiff, new_line: int) -> int | None:
    """Find the diff position for a given new-file line number, if commentable."""
    for hunk in file_diff.hunks:
        for ln in hunk.lines:
            if ln.new_lineno == new_line and ln.type in (
                LineType.added,
                LineType.context,
            ):
                return ln.position
    return None


def commentable_lines(file_diff: FileDiff) -> set[int]:
    """Set of new-file line numbers that can receive an inline comment."""
    return {
        ln.new_lineno
        for hunk in file_diff.hunks
        for ln in hunk.lines
        if ln.new_lineno is not None and ln.type in (LineType.added, LineType.context)
    }
