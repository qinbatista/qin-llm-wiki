import importlib.util
import json
import os
import shutil
import unittest
from pathlib import Path
from unittest import mock


MEMORY_ROOT = Path(__file__).parents[1]
LINT_SPECIFICATION = importlib.util.spec_from_file_location("memory_lint", MEMORY_ROOT / "memory_lint.py")
LINT = importlib.util.module_from_spec(LINT_SPECIFICATION)
LINT_SPECIFICATION.loader.exec_module(LINT)
GENERATED_VAULT_ROOT = MEMORY_ROOT.parent
CONFIGURED_TEST_CACHE = os.environ.get("QIN_LLM_WIKI_TEST_CACHE")
TEST_CACHE_ROOT = Path(CONFIGURED_TEST_CACHE or (GENERATED_VAULT_ROOT / "Cache" / "temp-memory-lint-runtime")).expanduser().resolve()


class MemoryLintTests(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        if not CONFIGURED_TEST_CACHE and TEST_CACHE_ROOT.is_dir() and not any(TEST_CACHE_ROOT.iterdir()):
            TEST_CACHE_ROOT.rmdir()
    def setUp(self):
        TEST_CACHE_ROOT.mkdir(parents=True, exist_ok=True)
        self.case_root = TEST_CACHE_ROOT / self._testMethodName
        if self.case_root.exists():
            shutil.rmtree(self.case_root)
        self._create_generic_vault()

    def tearDown(self):
        if self.case_root.exists():
            shutil.rmtree(self.case_root)

    def _write_fixture_file(self, relative_path, text):
        target_path = self.case_root / relative_path
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(text, encoding="utf-8")

    def _create_generic_vault(self):
        self.case_root.mkdir(parents=True)
        self._write_fixture_file("AGENTS.md", "# Memory\n\nSelect the relevant project. See [[Start Here]].\n")
        for name in ("CLAUDE", "GEMINI", "instruction"):
            self._write_fixture_file(name + ".md", f"{name} follows [[AGENTS]].\n")
        self._write_fixture_file("Start Here.md", "# Generic Memory Fixture\n\nThis root makes every generic owner reachable without copying a real vault.\n\n- [[Projects/index|Projects]]\n- [[Knowledge/index|Knowledge]]\n- [[Preferences/index|Preferences]]\n- [[Skills/index|Skills]]\n- [[Recent Work]]\n- [[Issues]]\n- [[Memory Dashboard]]\n")
        self._write_fixture_file("Recent Work.md", "# Recent Work\n\nGenerated disposable chronology summary.\n\n<!-- BEGIN AI MEMORY DAILY SUMMARY -->\nNo recent outcome is recorded.\n<!-- END AI MEMORY DAILY SUMMARY -->\n\n- [[Start Here]]\n")
        self._write_fixture_file("Memory Dashboard.md", "# Project Memory Dashboard\n\nGenerated disposable project coverage is currently empty.\n\n- [[Start Here]]\n")
        self._write_fixture_file("Issues.md", "# Issues\n\nNo active issue lifecycle is recorded in this disposable fixture.\n\n- [[Start Here]]\n")
        self._write_fixture_file("Projects/index.md", "# Projects\n\nGeneric projects use one index and one current Knowledge owner; no real project is copied into this fixture.\n\n- [[Start Here]]\n")
        self._write_fixture_file("Knowledge/index.md", "# Knowledge\n\nThis generic index owns reusable current engineering knowledge.\n\n- [[Knowledge/Project Learning|Project Learning]]\n- [[Knowledge/Reusable Lessons/index|Reusable Lessons]]\n- [[Knowledge/Book References/index|Book References]]\n- [[Start Here]]\n")
        self._write_fixture_file("Knowledge/Project Learning.md", "# Project Learning\n\n## One outcome, one event\n\nBug states are ACTIVE, MONITORING, RESOLVED, or ARCHIVED. `Recent Work.md` remains generated from the one event store.\n\n- [[Knowledge/index|Knowledge]]\n")
        self._write_fixture_file("Knowledge/Reusable Lessons/index.md", "# Reusable Lessons\n\nVerified cross-project patterns are grouped by stable generic category.\n\n- [[Knowledge/Reusable Lessons/Candidates|Candidate Queue]]\n- [[Knowledge/Reusable Lessons/Memory and Process|Memory and Process]]\n- [[Knowledge/Reusable Lessons/Code Architecture|Code Architecture]]\n- [[Knowledge/Reusable Lessons/Game Architecture|Game Architecture]]\n- [[Knowledge/Reusable Lessons/UI and Interaction|UI and Interaction]]\n- [[Knowledge/Reusable Lessons/Technology Decisions|Technology Decisions]]\n- [[Knowledge/Reusable Lessons/Verification|Verification]]\n- [[Knowledge/index|Knowledge]]\n")
        self._write_fixture_file("Knowledge/Reusable Lessons/Candidates.md", "# Auto-Classified Lesson Queue\n\nThis disposable candidate queue retains only verified, privacy-safe evidence pending promotion.\n\n- [[Knowledge/Reusable Lessons/index|Reusable Lessons]]\n")
        lesson_pages = (("Memory and Process", "memory ownership and durable lifecycle recovery"), ("Code Architecture", "module ownership and source-of-truth boundaries"), ("Game Architecture", "runtime rules and presentation boundaries"), ("UI and Interaction", "readable state and interaction feedback"), ("Technology Decisions", "platform and compatibility decisions"), ("Verification", "runtime evidence and acceptance gates"))
        for title, subject in lesson_pages:
            self._write_fixture_file(f"Knowledge/Reusable Lessons/{title}.md", f"# {title}\n\nVerified reusable lessons about {subject} belong in this generic category.\n\n- [[Knowledge/Reusable Lessons/index|Reusable Lessons]]\n")
        self._write_fixture_file("Knowledge/Book References/index.md", "# Book References\n\nThis generic index stores topic triggers, bounded citation ranges, and freshness without local library paths.\n\n- [[Knowledge/Book References/Programming and Software Engineering|Programming and Software Engineering]]\n- [[Knowledge/Book References/Unity and Game Development|Unity and Game Development]]\n- [[Knowledge/Book References/Computer Graphics and Shaders|Computer Graphics and Shaders]]\n- [[Knowledge/index|Knowledge]]\n")
        book_pages = (("Programming and Software Engineering", "language, testing, architecture, and maintenance"), ("Unity and Game Development", "game systems, physics, scenes, and editor tooling"), ("Computer Graphics and Shaders", "rendering, lighting, textures, and graphics mathematics"))
        for title, subject in book_pages:
            self._write_fixture_file(f"Knowledge/Book References/{title}.md", f"# {title}\n\nBounded references about {subject} record a citation range and freshness label without a local path.\n\n- [[Knowledge/Book References/index|Book References]]\n")
        self._write_fixture_file("Preferences/index.md", "# Preferences\n\nStable generic working preferences have one current owner.\n\n- [[Preferences/AI Captured Preferences|AI Captured Preferences]]\n- [[Start Here]]\n")
        self._write_fixture_file("Preferences/AI Captured Preferences.md", "# AI Captured Preferences\n\nOnly bounded, verified preference candidates may update this generic owner.\n\n- [[Preferences/index|Preferences]]\n")
        self._write_fixture_file("Skills/index.md", "# Skills\n\nReusable capability contracts are indexed here without task chronology.\n\n- [[Start Here]]\n")
        for runtime_file in LINT.REQUIRED_RUNTIME_FILES:
            if runtime_file.endswith(".py"):
                self._write_fixture_file(runtime_file, f"RUNTIME_FIXTURE = {runtime_file!r}\n")
        self._write_fixture_file("AI Memory/events.jsonl", "")

    def _valid_event(self, event_id="20260801T100000Z-abcdef123456"):
        return {"schema_version": 2, "event_id": event_id, "recorded_at": "2026-08-01T10:00:00Z", "last_seen": "2026-08-01T10:00:00Z", "project": "ProjectOne", "project_root": "", "working_line": "main", "record_kind": "event", "event_type": "verification", "summary": "Verified memory integrity", "reason": "Exercise the complete runtime", "result": "All focused checks pass", "verification_status": "passed", "module_changes": [{"module": "memory.integrity", "summary": "Verified memory integrity"}], "issue_id": "", "issue_status": "", "bug_class": "", "attempt_count": 1, "session_key": "", "task_scope_key": "", "task_group_key": "", "task_scope_mode": "unscoped", "files": ["src/memory.py"], "verification": ["Focused checks passed"], "decisions": [], "risks": [], "memory_candidates": [], "supersedes": "", "source": "ai-memory-v2", "fingerprint": "a" * 64}

    def _write_events(self, events):
        text = "".join(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n" for event in events)
        (self.case_root / "AI Memory" / "events.jsonl").write_text(text, encoding="utf-8")

    def test_line_separator_inside_json_string_is_not_a_record_boundary(self):
        event = {**self._valid_event(), "summary": "Rendering\u2028verified"}
        self._write_events([event])
        self._write_fixture_file("Projects/measurements.jsonl", '{"text":"one\u2028line"}\n')
        store = self.case_root / "AI Memory/events.jsonl"
        with mock.patch.object(Path, "read_text", side_effect=AssertionError("bulk read")):
            self.assertEqual(LINT.inspect_event_store(store), ([event], []))
        audit = LINT.inspect_vault(self.case_root)
        self.assertEqual(audit["errors"], [])
        self.assertEqual(audit["ai_memory"], {"events": 1, "projects": 1, "modules": 1})

    def test_direct_links_skip_recursive_search_and_fallback_still_finds_nested_pages(self):
        source = self.case_root / "AGENTS.md"
        with mock.patch.object(Path, "rglob", side_effect=AssertionError("unnecessary tree walk")):
            self.assertEqual(LINT.resolve_wikilink_path(self.case_root, source, "Start Here"), self.case_root / "Start Here.md")
        self._write_fixture_file("Knowledge/Topic.md", "# Topic\n\nReusable rule.\n")
        self.assertEqual(LINT.resolve_wikilink_path(self.case_root, source, "Topic"), self.case_root / "Knowledge/Topic.md")

    def test_empty_event_store_is_valid(self):
        (self.case_root / "AI Memory" / "events.jsonl").write_text("", encoding="utf-8")
        audit = LINT.inspect_vault(self.case_root)
        self.assertEqual(audit["status"], "pass", audit["errors"])
        self.assertEqual(audit["ai_memory"]["events"], 0)
        self.assertGreater(audit["reachable_pages"], 10)

    def test_project_writer_locks_are_runtime_files_and_other_empty_files_still_fail(self):
        for name in (".memory.lock", ".EndingRecovery.lock", ".ending-recovery.lock"):
            self._write_fixture_file("Projects/Example/" + name, "")
        self._write_fixture_file("AI Memory/Ending Recovery.json.lock", "")
        self._write_fixture_file("Projects/Example/empty-note.md", "")
        errors = LINT.inspect_managed_file_access(self.case_root)[1]
        self.assertNotIn("Empty managed file: Projects/Example/.memory.lock", errors)
        self.assertIn("Empty managed file: Projects/Example/empty-note.md", errors)

    def test_entry_points_require_a_real_link_and_ignore_prose_and_code(self):
        for name in ("CLAUDE.md", "GEMINI.md", "instruction.md"):
            with self.subTest(name=name):
                self._write_fixture_file(name, "AGENTS is mentioned. `[[AGENTS]]` or [[Start Here|AGENTS]].\n")
                self.assertIn(f"Missing link to AGENTS.md in {name}", LINT.inspect_vault(self.case_root)["errors"])
                self._write_fixture_file(name, f"{name} follows [[AGENTS|Memory]].\n")
        self.assertEqual(LINT.inspect_vault(self.case_root)["errors"], [])

    def test_parallel_chronology_is_rejected_without_relying_on_instructions(self):
        self._write_fixture_file("AI Memory/Routing/records.jsonl", '{"schema":1}\n')
        self._write_fixture_file("Knowledge/Project Learning.md", "Previous evidence remains in History.\n")
        self.assertEqual(LINT.inspect_vault(self.case_root)["errors"], [])
        self._write_fixture_file("Projects/other.jsonl", json.dumps(self._valid_event()))
        (self.case_root / "Activity").mkdir()
        errors = LINT.inspect_vault(self.case_root)["errors"]
        self.assertIn("Additional event chronology: Projects/other.jsonl:1", errors)
        self.assertIn("Legacy clutter remains: Activity", errors)

    def test_numbered_snapshot_requires_complete_byte_exact_history_prefix(self):
        first = self._valid_event()
        self._write_events([first, {**first, "event_id": "later", "summary": "Another outcome"}])
        history = self.case_root / "AI Memory/events.jsonl"
        original = history.read_bytes()
        copy = history.with_name("events 2.jsonl")
        copy.write_bytes(original.splitlines(keepends=True)[0])
        audit = LINT.inspect_vault(self.case_root)
        self.assertEqual(audit["errors"], [])
        self.assertTrue(any("Redundant event snapshot" in item for item in audit["warnings"]))
        copy.write_bytes(original[:-3])
        self.assertFalse(LINT._is_numbered_snapshot(self.case_root, copy))
        changed = original.replace(b"Another outcome", b"Unknown outcome")
        copy.write_bytes(changed)
        audit = LINT.inspect_vault(self.case_root)
        self.assertTrue(any("Additional event chronology" in item for item in audit["errors"]))
        self.assertEqual(copy.read_bytes(), changed)
        self.assertEqual(history.read_bytes(), original)

    def test_local_markdown_links_make_project_guidance_reachable(self):
        self._write_fixture_file(".agents/skills/ai-index/guide.md", "# Local guidance\n\nRead only the task's exact owner and preserve proof limits.\n")
        path = self.case_root / "AGENTS.md"
        path.write_text(path.read_text(encoding="utf-8") + "\n[Project guide](.agents/skills/ai-index/guide.md)\n", encoding="utf-8")
        reachable, errors = LINT.inspect_markdown_reachability(self.case_root)
        self.assertIn(self.case_root / ".agents/skills/ai-index/guide.md", reachable)
        self.assertEqual(errors, [])
        self.assertIsNone(LINT._local_markdown_target(self.case_root, path, "https://example.com/outside.md"))
        self.assertIsNone(LINT._local_markdown_target(self.case_root, path, "../outside.md"))

    def test_current_index_rejects_foreign_event_provenance(self):
        event = self._valid_event()
        self._write_events([event])
        state = {"schema_version": 1, "project": {"owner": "ProjectTwo"}, "entries": [{"id": "scope-one", "event_id": event["event_id"]}], "synthesis": None}
        self._write_fixture_file("Projects/ProjectTwo/Memory.json", json.dumps(state))
        errors = LINT.inspect_current_indexes(self.case_root, [event])
        self.assertEqual(errors, ["Current memory provenance mismatch: Projects/ProjectTwo/Memory.json:scope-one"])
        state["project"]["owner"] = "ProjectOne"
        self._write_fixture_file("Projects/ProjectOne/Memory.json", json.dumps(state))
        (self.case_root / "Projects/ProjectTwo/Memory.json").unlink()
        self.assertEqual(LINT.inspect_current_indexes(self.case_root, [event]), [])

    def test_xcode_archive_prose_is_not_a_vault_structure_reference(self):
        self._write_fixture_file("Knowledge/Project Learning.md", "# Build evidence\n\nOriginal Archive/IPA stays distinct from a later receipt.\n")
        self.assertFalse(any("Stale structure reference" in error for error in LINT.inspect_vault(self.case_root)["errors"]))
        self._write_fixture_file("Knowledge/Project Learning.md", "# Old owner\n\nUse [[Archive/Previous]] for old vault memory.\n")
        self.assertTrue(any("Stale structure reference" in error for error in LINT.inspect_vault(self.case_root)["errors"]))

    def test_imported_fix_outcome_does_not_invent_an_issue_lifecycle(self):
        event = {**self._valid_event(), "event_type": "bug-fix"}
        self._write_events([event])
        self.assertEqual(LINT.inspect_event_store(self.case_root / "AI Memory" / "events.jsonl")[1], [])
        event["record_kind"] = "issue"
        self._write_events([event])
        errors = LINT.inspect_event_store(self.case_root / "AI Memory" / "events.jsonl")[1]
        self.assertTrue(any("issue record requires a stable issue_id" in error for error in errors))

    def test_issue_revisions_require_one_connected_project_scoped_chain(self):
        first = {**self._valid_event("issue-first"), "record_kind": "issue", "issue_id": "memory-001", "issue_status": "ACTIVE", "summary": "Memory problem reproduced"}
        second = {**first, "event_id": "issue-second", "supersedes": "issue-first", "issue_status": "RESOLVED", "summary": "Memory problem resolved", "attempt_count": 2}
        self._write_events([first, second])
        self.assertEqual(LINT.inspect_event_store(self.case_root / "AI Memory/events.jsonl")[1], [])
        cases = [([first, {**second, "supersedes": ""}], "disconnected"), ([first, second, {**second, "event_id": "issue-fork", "summary": "Competing repair"}], "fork"), ([{**first, "supersedes": "issue-second"}, second], "cycle"), ([first, {**second, "supersedes": "other-project-event"}], "foreign predecessor")]
        for events, label in cases:
            with self.subTest(label=label):
                self._write_events(events)
                errors = LINT.inspect_event_store(self.case_root / "AI Memory/events.jsonl")[1]
                self.assertTrue(any("Invalid issue revision chain" in error for error in errors))

    def test_canonical_history_prose_is_valid_and_legacy_folder_references_still_fail(self):
        self._write_fixture_file("Knowledge/Project Learning.md", "# Project Learning\n\nCanonical history retains prior problems and fixes in the existing event store. Source behavior uses S3 raw/aggregate processing and raw/parsed URL validation.\n")
        errors = LINT.inspect_vault(self.case_root)["errors"]
        self.assertFalse(any("Legacy chronology owner" in error for error in errors))
        self.assertFalse(any("Stale structure reference" in error for error in errors))
        (self.case_root / "raw").mkdir()
        errors = LINT.inspect_vault(self.case_root)["errors"]
        self.assertIn("Legacy clutter remains: raw", errors)
        (self.case_root / "raw").rmdir()
        self._write_fixture_file("Knowledge/Project Learning.md", "# Project Learning\n\nSend events to History and keep History.md as the project owner.\n")
        errors = LINT.inspect_vault(self.case_root)["errors"]
        self.assertTrue(any("Legacy chronology owner" in error for error in errors))
        self.assertTrue(any("Stale structure reference" in error and "History.md" in error for error in errors))

    def test_malformed_cache_path_is_an_integrity_error(self):
        malformed_path = self.case_root / "Cache" / "tests" / "memory-only|Cache" / "evidence.json"
        if os.name == "nt":
            # Windows rejects this name before the scanner can see it.
            from unittest.mock import patch
            with patch.object(Path, "rglob", return_value=[malformed_path]):
                errors = LINT.inspect_path_hygiene(self.case_root)
            self.assertTrue(any("Malformed path component" in error for error in errors))
            return
        malformed_path.parent.mkdir(parents=True)
        malformed_path.write_text("{}\n", encoding="utf-8")
        audit = LINT.inspect_vault(self.case_root)
        self.assertTrue(any("Malformed path component" in error for error in audit["errors"]))

    def test_ghost_artifact_is_an_integrity_error(self):
        ghost_path = self.case_root / "Knowledge" / ".DS_Store"
        ghost_path.write_bytes(b"ghost")
        audit = LINT.inspect_vault(self.case_root)
        self.assertTrue(any("Ghost artifact remains" in error for error in audit["errors"]))

    def test_generated_snapshot_and_supplementary_jsonl_are_checked(self):
        self._write_fixture_file("Issues 2.md", "# Issues\n\nEarlier generated issue view.\n")
        self._write_fixture_file("AI Memory/Model Routing/events.jsonl", '{"schema":1}{"schema":2}\n')
        audit = LINT.inspect_vault(self.case_root)
        self.assertTrue(any("Duplicate generated view remains: Issues 2.md" in error for error in audit["errors"]))
        self.assertTrue(any("Invalid JSONL managed file AI Memory/Model Routing/events.jsonl:1" in error for error in audit["errors"]))

    def test_escaped_table_alias_resolves_to_its_owner(self):
        owner = self.case_root / "Start Here.md"
        self.assertEqual(LINT.resolve_wikilink_path(self.case_root, owner, r"Knowledge/index\|Knowledge"), self.case_root / "Knowledge/index.md")

    def test_legacy_working_line_serialization_does_not_hide_duplicate_events(self):
        working_line = {"branch": "main", "version": 1}
        first = {**self._valid_event(), "working_line": working_line}
        second = {**first, "event_id": "20260801T100000Z-duplicate", "working_line": json.dumps(working_line)}
        self._write_events([first, second])
        self.assertTrue(any("Semantic duplicate AI events" in error for error in LINT.inspect_event_store(self.case_root / "AI Memory/events.jsonl")[1]))

    def test_historical_sources_keep_link_checks_without_current_contract_checks(self):
        self._write_fixture_file("Projects/Example/Legacy Codex Notes/source.md", "# Original source\n\nThe retired Journal/ layout is historical evidence.\n\n[[Missing reference]]\n")
        audit = LINT.inspect_vault(self.case_root)
        self.assertFalse(any("Stale structure reference" in error and "source.md" in error for error in audit["errors"]))
        self.assertTrue(any("Broken or inaccessible wikilink" in error and "source.md" in error for error in audit["errors"]))

    def test_local_markdown_image_uri_is_an_integrity_error(self):
        local_image_uri = "file://" + str(Path("/", "Users", "example", "diagram.png"))
        local_link_uri = "file://" + str(Path("/", "Users", "example", "evidence.txt"))
        page_path = self.case_root / "Knowledge" / "Local Image.md"
        page_path.write_text(f"# Local Image\n\nThis page embeds machine-local references.\n\n![diagram]({local_image_uri})\n\n[evidence]({local_link_uri})\n", encoding="utf-8")
        knowledge_index = self.case_root / "Knowledge" / "index.md"
        knowledge_index.write_text(knowledge_index.read_text(encoding="utf-8") + "\n- [[Knowledge/Local Image]]\n", encoding="utf-8")
        audit = LINT.inspect_vault(self.case_root)
        self.assertIn("Non-portable local image URI in Knowledge/Local Image.md: image[0]", audit["errors"])
        self.assertIn("Non-portable local URI in Knowledge/Local Image.md: link[0]", audit["errors"])
        self.assertNotIn(local_image_uri, "\n".join(audit["errors"]))
        self.assertNotIn(local_link_uri, "\n".join(audit["errors"]))

    def test_untitled_and_placeholder_only_markdown_are_integrity_errors(self):
        (self.case_root / "Knowledge" / "Untitled draft.md").write_text("# Draft\n\nThis page should have a stable owner name.\n", encoding="utf-8")
        (self.case_root / "Knowledge" / "Pending Rule.md").write_text("# Pending Rule\n\nTODO\n", encoding="utf-8")
        knowledge_index = self.case_root / "Knowledge" / "index.md"
        knowledge_index.write_text(knowledge_index.read_text(encoding="utf-8") + "\n- [[Knowledge/Untitled draft]]\n- [[Knowledge/Pending Rule]]\n", encoding="utf-8")
        audit = LINT.inspect_vault(self.case_root)
        self.assertTrue(any("Ghost Markdown remains: Knowledge/Untitled draft.md" in error for error in audit["errors"]))
        self.assertTrue(any("Placeholder-only memory page: Knowledge/Pending Rule.md" in error for error in audit["errors"]))

    def test_normalized_semantic_duplicate_markdown_is_an_integrity_error(self):
        target = "Knowledge/Project Learning#One outcome, one event"
        (self.case_root / "Knowledge" / "Rule A.md").write_text(f"# Rule A\n\n- [[{target}|First alias]] — Use one canonical owner for the verified state.\n", encoding="utf-8")
        (self.case_root / "Knowledge" / "Rule B.md").write_text(f"# Rule B\n\n[[{target}|Second alias]] USE one canonical owner for the verified state!\n", encoding="utf-8")
        knowledge_index = self.case_root / "Knowledge" / "index.md"
        knowledge_index.write_text(knowledge_index.read_text(encoding="utf-8") + "\n- [[Knowledge/Rule A]]\n- [[Knowledge/Rule B]]\n", encoding="utf-8")
        audit = LINT.inspect_vault(self.case_root)
        duplicate_errors = [error for error in audit["errors"] if "Semantic duplicate Markdown pages" in error]
        self.assertEqual(duplicate_errors, ["Semantic duplicate Markdown pages: Knowledge/Rule A.md, Knowledge/Rule B.md"])

    def test_same_index_body_with_different_owner_targets_is_not_duplicate(self):
        shared_tail = " — Current project truth.\n- [[AI Memory/events.jsonl|Events]] — Sole chronology.\n"
        self._write_fixture_file("Projects/Alpha/index.md", "# Alpha\n\n## Project knowledge\n\n- [[Projects/Alpha/Knowledge|Knowledge]]" + shared_tail)
        self._write_fixture_file("Projects/Beta/index.md", "# Beta\n\n## Project knowledge\n\n- [[Projects/Beta/Knowledge|Knowledge]]" + shared_tail)
        duplicate_errors = LINT.inspect_markdown_semantic_duplicates(self.case_root)
        self.assertEqual(duplicate_errors, [])

    def test_broken_wikilink_and_anchor_are_integrity_errors(self):
        page_path = self.case_root / "Knowledge" / "Broken Links.md"
        page_path.write_text("# Broken Links\n\nThis page contains invalid navigation.\n\n- [[Knowledge/Missing Page]]\n- [[Knowledge/Project Learning#Missing Heading]]\n", encoding="utf-8")
        knowledge_index = self.case_root / "Knowledge" / "index.md"
        knowledge_index.write_text(knowledge_index.read_text(encoding="utf-8") + "\n- [[Knowledge/Broken Links]]\n", encoding="utf-8")
        audit = LINT.inspect_vault(self.case_root)
        broken_errors = [error for error in audit["errors"] if "Broken or inaccessible wikilink" in error]
        self.assertEqual(len(broken_errors), 2)
        self.assertNotIn("Knowledge/Missing Page", "\n".join(broken_errors))

    def test_unreachable_semantic_page_is_an_integrity_error(self):
        (self.case_root / "Knowledge" / "Island.md").write_text("# Island\n\nThis semantic memory page has no root navigation path.\n", encoding="utf-8")
        audit = LINT.inspect_vault(self.case_root)
        self.assertIn("Unreachable memory page: Knowledge/Island.md", audit["errors"])

    def test_invalid_utf8_and_headings_only_pages_are_integrity_errors(self):
        (self.case_root / "Knowledge" / "Unreadable.md").write_bytes(b"\xff\xfe")
        (self.case_root / "Knowledge" / "Empty Meaning.md").write_text("# Empty Meaning\n\n## Nothing Else\n", encoding="utf-8")
        knowledge_index = self.case_root / "Knowledge" / "index.md"
        knowledge_index.write_text(knowledge_index.read_text(encoding="utf-8") + "\n- [[Knowledge/Unreadable]]\n- [[Knowledge/Empty Meaning]]\n", encoding="utf-8")
        audit = LINT.inspect_vault(self.case_root)
        self.assertTrue(any("Unreadable UTF-8 managed file Knowledge/Unreadable.md" in error for error in audit["errors"]))
        self.assertTrue(any("Headings-only or navigation-only memory page: Knowledge/Empty Meaning.md" in error for error in audit["errors"]))

    def test_placeholder_and_semantic_duplicate_events_are_integrity_errors(self):
        first = self._valid_event()
        duplicate = dict(first)
        duplicate.update({"event_id": "20260802T100000Z-fedcba654321", "recorded_at": "2026-08-02T10:00:00Z", "last_seen": "2026-08-02T10:00:00Z", "session_key": "2" * 24, "task_scope_key": "3" * 24, "task_group_key": "4" * 24, "task_scope_mode": "session+task+group"})
        placeholder = self._valid_event("20260803T100000Z-placeholder01")
        placeholder.update({"summary": "tmp", "reason": "tmp", "result": "tmp", "module_changes": [{"module": "memory.integrity", "summary": "tmp"}]})
        self._write_events([first, duplicate, placeholder])
        audit = LINT.inspect_vault(self.case_root)
        self.assertTrue(any("placeholder summary" in error for error in audit["errors"]))
        self.assertTrue(any("Semantic duplicate AI events" in error for error in audit["errors"]))

    def test_plaintext_task_and_group_fields_are_integrity_errors(self):
        event = self._valid_event()
        event.update({"task_name": "private-task-name", "task_group": "private-task-group"})
        self._write_events([event])
        audit = LINT.inspect_vault(self.case_root)
        self.assertTrue(any("forbidden private fields task_group, task_name" in error for error in audit["errors"]))

    def test_drive_relative_and_uri_event_files_are_integrity_errors(self):
        event = self._valid_event()
        private_path = str(Path("/", "Users", "example", "private-project", "source.py"))
        event["files"] = ["C:drive-relative.py", "obsidian:Projects/ProjectOne/Knowledge.md", private_path]
        self._write_events([event])
        _, errors = LINT.inspect_event_store(self.case_root / "AI Memory" / "events.jsonl")
        file_errors = [error for error in errors if "is not project-relative" in error]
        self.assertEqual(
            file_errors,
            [
                "AI event line 1: files[0] is not project-relative",
                "AI event line 1: files[1] is not project-relative",
                "AI event line 1: files[2] is not project-relative",
            ],
        )
        self.assertNotIn(private_path, "\n".join(errors))

    def test_windows_home_path_in_semantic_field_is_an_integrity_error(self):
        event = self._valid_event()
        event["verification"] = ["C:" + "\\" + "Users" + r"\example\private-project\evidence.txt"]
        self._write_events([event])
        _, errors = LINT.inspect_event_store(self.case_root / "AI Memory" / "events.jsonl")
        self.assertTrue(any("private or secret-like content is forbidden" in error for error in errors))

    def test_workspace_stale_paths_are_warnings_only(self):
        workspace_path = self.case_root / ".obsidian" / "workspace.json"
        workspace_path.parent.mkdir(parents=True)
        workspace_path.write_text('{"lastOpenFiles":["Journal/Old.md","Archive/Old.md"]}\n', encoding="utf-8")
        audit = LINT.inspect_vault(self.case_root)
        self.assertEqual(audit["status"], "pass", audit["errors"])
        self.assertEqual(len(audit["warnings"]), 2)


if __name__ == "__main__":
    unittest.main()
