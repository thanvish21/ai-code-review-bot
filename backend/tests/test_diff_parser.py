"""Tests for the unified diff parser."""

from backend.github.diff_parser import (
    LineType,
    commentable_lines,
    parse_unified_diff,
    position_for_line,
)

SAMPLE_DIFF = """\
diff --git a/app/auth.py b/app/auth.py
index 1111111..2222222 100644
--- a/app/auth.py
+++ b/app/auth.py
@@ -1,6 +1,8 @@
 import os
 import sqlite3
+import hashlib

-def login(user, pw):
-    q = "SELECT * FROM users WHERE name='" + user + "'"
+def login(user, pw):
+    q = "SELECT * FROM users WHERE name = ?"
+    return q

 def logout():
     pass
diff --git a/README.md b/README.md
new file mode 100644
index 0000000..3333333
--- /dev/null
+++ b/README.md
@@ -0,0 +1,2 @@
+# Title
+Body line
"""


def test_parses_two_files():
    files = parse_unified_diff(SAMPLE_DIFF)
    assert len(files) == 2
    assert files[0].path == "app/auth.py"
    assert files[1].path == "README.md"


def test_new_file_flag():
    files = parse_unified_diff(SAMPLE_DIFF)
    assert files[1].is_new is True


def test_additions_and_deletions():
    files = parse_unified_diff(SAMPLE_DIFF)
    auth = files[0]
    assert auth.additions == 4
    assert auth.deletions == 2


def test_added_line_numbers_are_correct():
    files = parse_unified_diff(SAMPLE_DIFF)
    auth = files[0]
    added = {ln.content: ln.new_lineno for ln in auth.added_lines}
    # `import hashlib` is the 3rd line of the new file
    assert added["import hashlib"] == 3


def test_commentable_lines_include_context_and_added():
    files = parse_unified_diff(SAMPLE_DIFF)
    auth = files[0]
    lines = commentable_lines(auth)
    assert 3 in lines  # added import
    assert 1 in lines  # context `import os`


def test_position_for_line():
    files = parse_unified_diff(SAMPLE_DIFF)
    auth = files[0]
    pos = position_for_line(auth, 3)
    assert pos is not None and pos > 0


def test_removed_lines_have_no_new_lineno():
    files = parse_unified_diff(SAMPLE_DIFF)
    removed = [
        ln for h in files[0].hunks for ln in h.lines if ln.type is LineType.removed
    ]
    assert all(ln.new_lineno is None for ln in removed)
    assert len(removed) == 2


def test_empty_diff():
    assert parse_unified_diff("") == []
