"""Tests for review engine validation logic (no network)."""

from backend.ai.reviewer import ReviewEngine, _nearest_line, decide_event
from backend.ai.rules import detect_language, enabled_categories
from backend.github.diff_parser import parse_unified_diff
from backend.models import Severity
from backend.schemas import AIFinding

DIFF = """\
diff --git a/svc.py b/svc.py
--- a/svc.py
+++ b/svc.py
@@ -1,3 +1,5 @@
 import os
+def run(cmd):
+    os.system(cmd)
 x = 1
"""


def _finding(line, category="security", severity=Severity.critical, path="svc.py"):
    return AIFinding(
        file_path=path,
        line=line,
        severity=severity,
        category=category,
        title="t",
        body="b",
    )


def test_detect_language():
    assert detect_language("a/b/c.py") == "python"
    assert detect_language("x.tsx") == "typescript"
    assert detect_language("main.go") == "go"
    assert detect_language("data.bin") is None


def test_enabled_categories_defaults_and_override():
    cats = enabled_categories({"style": True, "security": False})
    assert cats["style"] is True
    assert cats["security"] is False
    assert cats["bug"] is True  # untouched default


def test_decide_event_blocks_on_critical():
    findings = [_finding(2, severity=Severity.critical)]
    assert decide_event(findings, Severity.critical) == "REQUEST_CHANGES"


def test_decide_event_comments_below_threshold():
    findings = [_finding(2, severity=Severity.suggestion)]
    assert decide_event(findings, Severity.critical) == "COMMENT"


def test_decide_event_approves_when_empty():
    assert decide_event([], Severity.critical) == "APPROVE"


def test_nearest_line_snaps_within_distance():
    assert _nearest_line({2, 3, 10}, 4) == 3
    assert _nearest_line({2, 3, 10}, 50) is None
    assert _nearest_line(set(), 5) is None


def test_validate_findings_drops_disabled_category():
    engine = ReviewEngine.__new__(ReviewEngine)  # skip __init__/Anthropic
    files = parse_unified_diff(DIFF)
    cats = enabled_categories({"security": False})
    kept, dropped = engine._validate_findings([_finding(3)], files, cats)
    assert kept == []
    assert dropped == 1


def test_validate_findings_keeps_valid_line():
    engine = ReviewEngine.__new__(ReviewEngine)
    files = parse_unified_diff(DIFF)
    cats = enabled_categories(None)
    kept, _ = engine._validate_findings([_finding(3)], files, cats)
    assert len(kept) == 1
    assert kept[0].line == 3


def test_validate_findings_snaps_offby_line():
    engine = ReviewEngine.__new__(ReviewEngine)
    files = parse_unified_diff(DIFF)
    cats = enabled_categories(None)
    # line 4 isn't added but 3 is within snap distance
    kept, dropped = engine._validate_findings([_finding(4)], files, cats)
    assert len(kept) == 1
    assert dropped == 0
