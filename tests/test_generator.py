import importlib.util
import hashlib
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from qin_llm_wiki.cli import MANAGED_FILES, REQUIRED_ROOT_ENTRIES, REQUIRED_RUNTIME_FILES, _write_architecture, architecture_signature, compare_architecture, privacy_check, repair_jsonl, verify_vault
from qin_llm_wiki.hidden_process import hidden_process_options


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEST_CACHE_ROOT = Path(os.environ.get("QIN_LLM_WIKI_TEST_CACHE", PROJECT_ROOT / "Cache" / "temp-llm-wiki-architecture")).expanduser().resolve()


class WikiGeneratorTests(unittest.TestCase):
    def setUp(self):
        TEST_CACHE_ROOT.mkdir(parents=True, exist_ok=True)
        self.vault_path = TEST_CACHE_ROOT / self._testMethodName
        self.external_root = TEST_CACHE_ROOT / f"{self._testMethodName}-external"
        for path in (self.vault_path, self.external_root):
            if path.is_symlink() or path.is_file():
                path.unlink()
            elif path.exists():
                shutil.rmtree(path)

    def tearDown(self):
        for path in (self.vault_path, self.external_root):
            if path.is_symlink() or path.is_file():
                path.unlink()
            elif path.exists():
                shutil.rmtree(path)

    def _make_symlink(self, link_path, target_path):
        link_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            link_path.symlink_to(target_path, target_is_directory=target_path.is_dir())
        except (NotImplementedError, OSError) as error:
            self.skipTest(f"Symlink creation is unavailable on this host: {error}")

    def _tree_snapshot(self, snapshot_root):
        snapshot_root = Path(snapshot_root)
        snapshot = {".": ("directory", snapshot_root.lstat().st_mode, snapshot_root.lstat().st_mtime_ns)}
        for root, directory_names, file_names in os.walk(snapshot_root, followlinks=False):
            root_path = Path(root)
            for name in sorted((*directory_names, *file_names)):
                path = root_path / name
                relative_path = path.relative_to(snapshot_root).as_posix()
                path_stat = path.lstat()
                if path.is_symlink():
                    snapshot[relative_path] = ("symlink", os.readlink(path), path_stat.st_mode, path_stat.st_mtime_ns)
                elif path.is_file():
                    snapshot[relative_path] = ("file", path.read_bytes(), path_stat.st_mode, path_stat.st_mtime_ns)
                else:
                    snapshot[relative_path] = ("directory", path_stat.st_mode, path_stat.st_mtime_ns)
        return snapshot

    def test_init_generates_required_root_and_memory_architecture(self):
        written = _write_architecture(self.vault_path, "Example Wiki", False)
        audit = verify_vault(self.vault_path, run_runtime=False)
        signature = architecture_signature(self.vault_path)
        self.assertEqual(written["status"], "written")
        self.assertEqual(audit["status"], "pass", audit["errors"])
        self.assertEqual(set(signature["root"]), set(REQUIRED_ROOT_ENTRIES))
        self.assertTrue(all(signature["runtime"].values()))
        self.assertTrue(all(signature["capabilities"].values()))
        self.assertFalse((self.vault_path / "Archive").exists())
        self.assertTrue((self.vault_path / "Knowledge" / "Reusable Lessons" / "index.md").is_file())
        self.assertTrue((self.vault_path / "Knowledge" / "Book References" / "index.md").is_file())

    def test_template_files_have_exactly_one_owner_and_no_generated_state(self):
        from qin_llm_wiki.cli import SEED_FILES, TEMPLATE_ROOT

        self.assertFalse(set(MANAGED_FILES).intersection(SEED_FILES))
        files = {path.relative_to(TEMPLATE_ROOT).as_posix() for path in TEMPLATE_ROOT.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts}
        self.assertEqual(files, set(MANAGED_FILES) | set(SEED_FILES))
        self.assertFalse(any(path.endswith(("events.jsonl", "Memory.json")) for path in files))

    def test_verification_scratch_does_not_erase_an_existing_run(self):
        from qin_llm_wiki.cli import _prepare_disposable_directory

        existing = self.vault_path / "Cache/temp-llm-wiki-architecture/runtime-tests"
        existing.mkdir(parents=True)
        (existing / "in-use").write_bytes(b"running")
        new = _prepare_disposable_directory(self.vault_path, "runtime-tests")
        self.assertNotEqual(new, existing)
        self.assertEqual((existing / "in-use").read_bytes(), b"running")

    def test_update_keeps_existing_links_to_memory_entry_headings(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        page = self.vault_path / "Skills/index.md"
        page.write_bytes(page.read_bytes() + b"\nUse [[AGENTS#Read]] for project recall.\n")
        (self.vault_path / "AGENTS.md").write_bytes(b"# Existing contract\n\n## Read\n")
        before = page.read_bytes()
        _write_architecture(self.vault_path, "Example Wiki", True)
        self.assertEqual(page.read_bytes(), before)
        self.assertEqual(verify_vault(self.vault_path, run_runtime=False)["errors"], [])

    def test_capabilities_follow_runtime_apis_instead_of_contract_wording(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        baseline = architecture_signature(self.vault_path)
        (self.vault_path / "AGENTS.md").write_text("# Contract\n\nFollow the project owner.\n", encoding="utf-8")
        audit = verify_vault(self.vault_path, run_runtime=False)
        self.assertEqual(audit["status"], "pass", audit["errors"])
        self.assertEqual(audit["signature"], baseline)
        runtime = self.vault_path / "AI Memory/ai_memory.py"
        runtime.write_text('# def remove_invalid_event(): pass\n"remove-invalid project_result_provenance"\n', encoding="utf-8")
        changed = architecture_signature(self.vault_path)["capabilities"]
        self.assertFalse(changed["guarded_exact_id_removal"])
        self.assertFalse(changed["cross_session_project_results"])

    def test_legacy_guidance_retirement_is_exact_reviewed_and_idempotent(self):
        from unittest.mock import patch
        from qin_llm_wiki.cli import LEGACY_GUIDANCE, LEGACY_INDEX

        _write_architecture(self.vault_path, "Example Wiki", False)
        directory = self.vault_path / LEGACY_INDEX
        self.assertFalse(directory.exists())
        directory.mkdir(parents=True)
        old = b"# {{WIKI_NAME}} memory contract\n\nOld directions.\n"
        contract = directory / "memory-contract.md"
        contract.write_bytes(old.replace(b"{{WIKI_NAME}}", b"Example Wiki").replace(b"\n", b"\r\n"))
        custom = directory / "repository.md"
        custom.write_bytes(b"Keep these local instructions.\n")
        before = self._tree_snapshot(self.vault_path)
        with patch.dict(LEGACY_GUIDANCE, {"memory-contract.md": hashlib.sha256(old).hexdigest()}):
            preview = _write_architecture(self.vault_path, "Example Wiki", False)
            self.assertEqual(preview["status"], "drift")
            self.assertEqual(list(preview["retired_guidance"]), [f"{LEGACY_INDEX}/memory-contract.md"])
            self.assertEqual(before, self._tree_snapshot(self.vault_path))
            result = _write_architecture(self.vault_path, "Example Wiki", True)
            self.assertEqual(result["status"], "written")
            self.assertFalse(contract.exists())
            self.assertEqual(custom.read_bytes(), b"Keep these local instructions.\n")
            self.assertEqual(verify_vault(self.vault_path, run_runtime=False)["errors"], [])
            self.assertEqual(_write_architecture(self.vault_path, "Example Wiki", False)["written"], [])

    def test_legacy_guidance_symlink_blocks_replacement_before_any_writes(self):
        self.external_root.mkdir(parents=True)
        self._make_symlink(self.vault_path / ".agents", self.external_root)
        before = self._tree_snapshot(self.vault_path)
        self.assertEqual(_write_architecture(self.vault_path, "Example Wiki", True)["status"], "error")
        self.assertEqual(self._tree_snapshot(self.vault_path), before)
        self.assertEqual(list(self.external_root.iterdir()), [])

    @unittest.skipUnless(shutil.which("git"), "Git is required to inspect index blobs")
    def test_tracked_privacy_gate_checks_staged_content_and_excludes_private_state(self):
        self.vault_path.mkdir(parents=True)

        def git(*args):
            subprocess.run(["git", *args], cwd=self.vault_path, check=True, capture_output=True, **hidden_process_options())

        git("init", "-q")
        page = self.vault_path / "guide.md"
        page.write_text("temp-task-cache-registry", encoding="utf-8")
        git("add", "guide.md")
        self.assertEqual(privacy_check(self.vault_path, tracked=True)["status"], "pass")
        page.write_text("/" + "home/example/folder", encoding="utf-8")
        history = self.vault_path / "events.jsonl"
        history.write_bytes(b"")
        git("add", "guide.md", "events.jsonl")
        if os.name == "nt":
            # Git marks loose objects read-only. Release only this fixture's objects.
            for obj in (self.vault_path / ".git/objects").rglob("*"):
                if obj.is_file():
                    obj.chmod(0o600)
        page.write_text("Unstaged replacement", encoding="utf-8")
        result = privacy_check(self.vault_path, tracked=True)
        self.assertEqual({item["pattern"] for item in result["findings"]}, {"posix-home-path", "non-publishable-path"})
        self.assertNotIn("example/folder", json.dumps(result))
        self.assertNotIn("Unstaged", json.dumps(result))

    def test_deep_verify_runs_lint_runtime_tests_and_disposable_replay(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        audit = verify_vault(self.vault_path, run_runtime=True)
        check_statuses = {check["check_id"]: check["status"] for check in audit["check_runs"]}
        self.assertEqual(audit["status"], "pass", audit["errors"])
        self.assertEqual(check_statuses, {"architecture-structure": "pass", "vault-integrity": "pass", "runtime-unit-tests": "pass", "record-search-render-replay": "pass"})
        for key in ("exact_file", "historical_only", "protected_event", "default_store_unchanged"):
            self.assertIs(audit["check_runs"][-1]["checks"][key], True)
        self.assertEqual(list((self.vault_path / "Cache" / "temp-llm-wiki-architecture").iterdir()), [])

    def test_runtime_preserves_issue_history_and_updates_current_view(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        runtime_path = self.vault_path / "AI Memory" / "ai_memory.py"
        specification = importlib.util.spec_from_file_location("generated_ai_memory", runtime_path)
        runtime = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(runtime)
        runtime.add_project("GameOne", self.vault_path)
        first = runtime.record_event("GameOne", "combat.damage", "bug-fix", "Critical damage is wrong", "Rounding order", "Monitoring remains active", "partial", issue_id="combat-critical-001", issue_status="MONITORING", files=["src/combat/damage.py"])
        second = runtime.record_event("GameOne", "combat.damage", "bug-fix", "Critical damage fixed", "Rounding order corrected", "Focused checks pass", "passed", issue_id="combat-critical-001", issue_status="RESOLVED", files=["src/combat/damage.py"])
        compact = runtime.search_events("GameOne", "combat.damage", "critical", compact=True)
        runtime.render_views()
        audit = verify_vault(self.vault_path, run_runtime=False)
        self.assertEqual(first["status"], "written")
        self.assertEqual(second["attempt_count"], 2)
        self.assertEqual(len(compact["matches"]), 2)
        self.assertEqual(compact["matches"][0]["attempt_count"], 2)
        self.assertTrue(compact["matches"][0]["issue_is_current"])
        self.assertFalse(compact["matches"][1]["issue_is_current"])
        self.assertNotIn("Critical damage is wrong", (self.vault_path / "Issues.md").read_text().split("## Recent Resolved Bugs")[0])
        self.assertEqual(audit["status"], "pass", audit["errors"])

    def test_update_preserves_user_content_events_and_classified_lessons(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        home_path = self.vault_path / "Start Here.md"
        localized_home = "# Example Wiki\n\nChoose a current owner.\n\n| Need | Entry |\n| --- | --- |\n| Recall | [[Knowledge/Memory Retrieval\\|检索说明]] |\n"
        home_path.write_text(localized_home, encoding="utf-8")
        user_knowledge = self.vault_path / "Knowledge" / "User Notes.md"
        user_knowledge.write_text("# User Notes\n\nPrivate content remains local.\n", encoding="utf-8")
        category_path = self.vault_path / "Knowledge" / "Reusable Lessons" / "Code Architecture.md"
        category_path.write_text(category_path.read_text(encoding="utf-8") + "\nA user-curated lesson remains local.\n", encoding="utf-8")
        events_path = self.vault_path / "AI Memory" / "events.jsonl"
        specification = importlib.util.spec_from_file_location("preservation_ai_memory", self.vault_path / "AI Memory" / "ai_memory.py")
        runtime = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(runtime)
        runtime.record_event("GameOne", "combat.damage", "feature", "Added damage calculation", "Add combat behavior", "Focused checks pass", "passed", files=["src/combat/damage.py"])
        original_events = events_path.read_text(encoding="utf-8")
        updated = _write_architecture(self.vault_path, "Example Wiki", False)
        self.assertEqual(updated["status"], "written")
        self.assertEqual(user_knowledge.read_text(encoding="utf-8"), "# User Notes\n\nPrivate content remains local.\n")
        self.assertIn("A user-curated lesson remains local.", category_path.read_text(encoding="utf-8"))
        self.assertEqual(events_path.read_text(encoding="utf-8"), original_events)
        self.assertEqual(home_path.read_text(encoding="utf-8"), localized_home)

    def test_update_from_v1_0_seed_owners_is_idempotent_and_deep_verifiable(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        legacy_seed_content = {
            "Knowledge/index.md": "# Knowledge\n\nUser-curated index note remains.\n\n- [[Knowledge/Project Learning|Project Learning]]\n- [[Knowledge/Privacy and Safety|Privacy and Safety]]\n- [[Start Here]]\n",
            "Knowledge/Project Learning.md": "# Project Learning\n\nUser-curated learning note remains.\n\n## One outcome, one event\n\nRecord one durable result in `AI Memory/events.jsonl`.\n\n## Repeated Bugs\n\nUse one stable issue ID. Lifecycle status is `ACTIVE`, `MONITORING`, or `RESOLVED`.\n\nGenerated `Recent Work.md` remains current.\n",
            "Knowledge/Privacy and Safety.md": "# Privacy and Safety\n\nUser-curated privacy note remains.\n\n- Store no credentials, secrets, raw prompts, or private reasoning.\n- Keep public architecture separate from private vaults.\n",
        }
        for relative_path, content in legacy_seed_content.items():
            (self.vault_path / relative_path).write_bytes(content.encode("utf-8"))
        shutil.rmtree(self.vault_path / "Knowledge" / "Reusable Lessons")
        shutil.rmtree(self.vault_path / "Knowledge" / "Book References")
        for relative_path in ("AI Memory/auto_classify.py", "AI Memory/tests/test_auto_classify.py", "AI Memory/tests/test_memory_lint.py"):
            (self.vault_path / relative_path).unlink()
        updated = _write_architecture(self.vault_path, "Example Wiki", False)
        first_owner_bytes = {relative_path: (self.vault_path / relative_path).read_bytes() for relative_path in legacy_seed_content}
        audit = verify_vault(self.vault_path, run_runtime=True)
        self.assertEqual(updated["status"], "written")
        self.assertEqual(set(updated["migrated_seed_fragments"]), {"Knowledge/index.md"})
        for name in ("Knowledge/Project Learning.md", "Knowledge/Privacy and Safety.md"):
            self.assertEqual(first_owner_bytes[name], legacy_seed_content[name].encode("utf-8"))
        self.assertTrue(all(check["status"] == "pass" for check in audit["check_runs"]), audit)
        self.assertEqual(audit["status"], "pass", audit["errors"])
        for relative_path, original_content in legacy_seed_content.items():
            self.assertIn("User-curated", (self.vault_path / relative_path).read_text(encoding="utf-8"))
            self.assertTrue(first_owner_bytes[relative_path].startswith(original_content.encode("utf-8")))
        second_update = _write_architecture(self.vault_path, "Example Wiki", False)
        self.assertEqual(second_update["migrated_seed_fragments"], {})
        self.assertEqual({relative_path: (self.vault_path / relative_path).read_bytes() for relative_path in legacy_seed_content}, first_owner_bytes)

    def test_managed_drift_requires_explicit_force_and_reports_digests(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        managed_path = self.vault_path / MANAGED_FILES[0]
        managed_path.write_text("local managed edit\n", encoding="utf-8")
        blocked = _write_architecture(self.vault_path, "Example Wiki", False)
        forced = _write_architecture(self.vault_path, "Example Wiki", True)
        self.assertEqual(blocked["status"], "drift")
        self.assertEqual(blocked["managed_files"][0]["file"], MANAGED_FILES[0])
        self.assertEqual(len(blocked["managed_files"][0]["current_sha256"]), 64)
        self.assertEqual(len(blocked["managed_files"][0]["template_sha256"]), 64)
        self.assertEqual(forced["status"], "written")
        self.assertNotEqual(managed_path.read_text(encoding="utf-8"), "local managed edit\n")

    def test_force_managed_repairs_unreadable_utf8_managed_file(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        managed_path = self.vault_path / "AGENTS.md"
        managed_path.write_bytes(b"\xff\xfe")
        blocked = _write_architecture(self.vault_path, "Example Wiki", False)
        repaired = _write_architecture(self.vault_path, "Example Wiki", True)
        self.assertEqual(blocked["status"], "drift")
        self.assertEqual(repaired["status"], "written")
        self.assertIn("Example Wiki memory contract", managed_path.read_text(encoding="utf-8"))

    def test_update_rejects_escaping_managed_target_before_any_write(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        self.external_root.mkdir(parents=True)
        external_file = self.external_root / "user-content.md"
        external_file.write_text("External user content remains unchanged.\n", encoding="utf-8")
        managed_path = self.vault_path / "AGENTS.md"
        managed_path.unlink()
        self._make_symlink(managed_path, external_file)
        original_external = external_file.read_bytes()
        original_vault = self._tree_snapshot(self.vault_path)
        original_external_tree = self._tree_snapshot(self.external_root)
        output = _write_architecture(self.vault_path, "Example Wiki", True)
        self.assertEqual(output["status"], "error")
        self.assertEqual(output["written"], [])
        self.assertTrue(any("symlink" in error for error in output["errors"]))
        self.assertEqual(self._tree_snapshot(self.vault_path), original_vault)
        self.assertEqual(self._tree_snapshot(self.external_root), original_external_tree)
        self.assertEqual(external_file.read_bytes(), original_external)
        self.assertTrue(managed_path.is_symlink())

    def test_update_rejects_escaping_parent_before_creating_any_file(self):
        self.vault_path.mkdir(parents=True)
        external_knowledge = self.external_root / "knowledge"
        external_knowledge.mkdir(parents=True)
        marker_path = external_knowledge / "user-content.md"
        marker_path.write_text("External knowledge remains unchanged.\n", encoding="utf-8")
        self._make_symlink(self.vault_path / "Knowledge", external_knowledge)
        original_external = marker_path.read_bytes()
        original_vault = self._tree_snapshot(self.vault_path)
        original_external_tree = self._tree_snapshot(self.external_root)
        output = _write_architecture(self.vault_path, "Example Wiki", False)
        self.assertEqual(output["status"], "error")
        self.assertEqual(output["written"], [])
        self.assertTrue(any("symlink" in error or "escapes" in error for error in output["errors"]))
        self.assertEqual(self._tree_snapshot(self.vault_path), original_vault)
        self.assertEqual(self._tree_snapshot(self.external_root), original_external_tree)
        self.assertFalse((self.vault_path / "AGENTS.md").exists())
        self.assertFalse((self.vault_path / "AI Memory" / "events.jsonl").exists())
        self.assertEqual(marker_path.read_bytes(), original_external)

    def test_update_rejects_generated_output_symlink_before_other_writes(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        self.external_root.mkdir(parents=True)
        external_file = self.external_root / "generated-view-target.md"
        external_file.write_text("External generated-view target remains unchanged.\n", encoding="utf-8")
        generated_path = self.vault_path / "Recent Work.md"
        generated_path.unlink()
        self._make_symlink(generated_path, external_file)
        managed_path = self.vault_path / "CLAUDE.md"
        managed_path.write_text("local managed drift\n", encoding="utf-8")
        seed_path = self.vault_path / "Skills" / "index.md"
        seed_path.unlink()
        original_external = external_file.read_bytes()
        original_vault = self._tree_snapshot(self.vault_path)
        original_external_tree = self._tree_snapshot(self.external_root)
        output = _write_architecture(self.vault_path, "Example Wiki", True)
        self.assertEqual(output["status"], "error")
        self.assertEqual(output["written"], [])
        self.assertTrue(any("symlink" in error for error in output["errors"]))
        self.assertEqual(self._tree_snapshot(self.vault_path), original_vault)
        self.assertEqual(self._tree_snapshot(self.external_root), original_external_tree)
        self.assertEqual(managed_path.read_text(encoding="utf-8"), "local managed drift\n")
        self.assertFalse(seed_path.exists())
        self.assertEqual(external_file.read_bytes(), original_external)

    def test_strict_lint_rejects_malformed_cache_path_even_though_cache_content_is_disposable(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        malformed_path = self.vault_path / "Cache" / "tests" / "memory-only|Cache" / "evidence.json"
        if os.name == "nt":
            with self.assertRaises(OSError) as rejected:
                malformed_path.parent.mkdir(parents=True)
            self.assertEqual(rejected.exception.winerror, 123)
            return
        malformed_path.parent.mkdir(parents=True)
        malformed_path.write_text("{}\n", encoding="utf-8")
        audit = verify_vault(self.vault_path, run_runtime=False)
        self.assertEqual(audit["status"], "fail")
        self.assertTrue(any("Malformed path component" in error for error in audit["errors"]))

    def test_privacy_gate_rejects_home_paths(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        private_note = self.vault_path / "Knowledge" / "Private.md"
        private_note.write_text("/" + "Users/example/private-project\n", encoding="utf-8")
        audit = privacy_check(self.vault_path)
        self.assertEqual(audit["status"], "fail")
        self.assertEqual(audit["findings"][0]["pattern"], "posix-home-path")

    def test_two_fresh_generated_vaults_have_the_same_architecture(self):
        reference_path = self.vault_path / "reference"
        candidate_path = self.vault_path / "candidate"
        _write_architecture(reference_path, "Reference Wiki", False)
        _write_architecture(candidate_path, "Candidate Wiki", False)
        comparison = compare_architecture(reference_path, candidate_path, run_runtime=False)
        self.assertEqual(comparison["status"], "pass")
        self.assertTrue(comparison["same_architecture"])

    def test_reference_comparison_when_configured(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        reference_value = os.getenv("QIN_LLM_WIKI_REFERENCE", "").strip()
        if not reference_value:
            self.skipTest("QIN_LLM_WIKI_REFERENCE is not configured")
        comparison = compare_architecture(Path(reference_value), self.vault_path, run_runtime=False)
        self.assertEqual(comparison["status"], "pass", comparison)
        self.assertTrue(comparison["same_architecture"])

    def test_generated_runtime_unit_tests_pass_with_bytecode_disabled(self):
        _write_architecture(self.vault_path, "Example Wiki", False)
        test_directory = self.vault_path / "AI Memory" / "tests"
        environment = os.environ.copy()
        environment["QIN_LLM_WIKI_TEST_CACHE"] = str(Path("Cache") / "temp-direct-runtime")
        completed = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", str(test_directory), "-p", "test_*.py", "-v"], cwd=self.vault_path, env=environment, text=True, capture_output=True, check=False, **hidden_process_options())
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_required_runtime_catalog_includes_classifier_and_lint_tests(self):
        self.assertIn("AI Memory/auto_classify.py", MANAGED_FILES)
        self.assertIn("AI Memory/tests/test_auto_classify.py", REQUIRED_RUNTIME_FILES)
        self.assertIn("AI Memory/tests/test_memory_lint.py", REQUIRED_RUNTIME_FILES)
        self.assertIn("AI Memory/hidden_process.py", MANAGED_FILES)
        self.assertIn("AI Memory/tests/test_hidden_process.py", REQUIRED_RUNTIME_FILES)

    def _auxiliary_store(self, content):
        target = self.vault_path / "AI Memory" / "Routing" / "events.jsonl"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return target, target.relative_to(self.vault_path).as_posix(), hashlib.sha256(content).hexdigest()

    def test_repair_jsonl_cli_only_inserts_separators_and_preserves_exact_values(self):
        first = b' {"schema":1,"schema":2,"number":1.2300e+20,"nested":{"text":"}{","list":[true,null]}}'
        second = '{"name":"记忆","separator":"\u2028"}'.encode("utf-8")
        third = b'{"complete":true}\r\n'
        original = first + second + b"  " + third
        target, relative, digest = self._auxiliary_store(original)
        completed = subprocess.run([sys.executable, "-B", "-m", "qin_llm_wiki.cli", "repair-jsonl", "--vault", str(self.vault_path), "--path", relative, "--expected-sha256", digest], cwd=PROJECT_ROOT, text=True, capture_output=True, check=False, **hidden_process_options())
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        output = json.loads(completed.stdout)
        expected = first + b"\n" + second + b"  \n" + third
        self.assertEqual(target.read_bytes(), expected)
        self.assertEqual(output["status"], "written")
        self.assertEqual(output["records"], 3)
        self.assertEqual(output["added_newlines"], 2)
        self.assertEqual(output["before_sha256"], digest)
        self.assertEqual(output["after_sha256"], hashlib.sha256(expected).hexdigest())
        self.assertEqual([json.loads(line) for line in expected.split(b"\n") if line.strip()], [json.loads(first), json.loads(second), json.loads(third)])
        self.assertFalse(list(target.parent.glob(".jsonl-repair-*")))
        before_repeat = self._tree_snapshot(self.vault_path)
        repeated = repair_jsonl(self.vault_path, relative, output["after_sha256"])
        self.assertEqual(repeated["status"], "unchanged")
        self.assertEqual(self._tree_snapshot(self.vault_path), before_repeat)

    def test_repair_jsonl_valid_input_does_not_write_or_create_locks(self):
        for content in (b"", b' \r\n{"valid":true}\r\n', b'{"valid":true}'):
            with self.subTest(content=content):
                target, relative, digest = self._auxiliary_store(content)
                before = self._tree_snapshot(self.vault_path)
                output = repair_jsonl(self.vault_path, relative, digest.upper())
                self.assertEqual(output["status"], "unchanged", output)
                self.assertEqual(self._tree_snapshot(self.vault_path), before)
                self.assertEqual(target.read_bytes(), content)

    def test_repair_jsonl_rejects_damaged_or_non_object_input_before_writes(self):
        for content in (b'{}{}{"unfinished":', b"{}[]", b"{}true", b"{}garbage", b'{"value":NaN}{}', b'{"value":Infinity}', b'{"nested":\n{}}', b"{}\xff"):
            with self.subTest(content=content):
                target, relative, digest = self._auxiliary_store(content)
                before = self._tree_snapshot(self.vault_path)
                output = repair_jsonl(self.vault_path, relative, digest)
                self.assertEqual(output["status"], "error")
                self.assertEqual(self._tree_snapshot(self.vault_path), before)
                self.assertEqual(target.read_bytes(), content)
                self.assertNotIn("unfinished", output["message"])
                self.assertNotIn("garbage", output["message"])

    def test_repair_jsonl_rejects_hash_mismatch_escape_and_primary_store(self):
        target, relative, digest = self._auxiliary_store(b"{}{}")
        primary = self.vault_path / "AI Memory" / "events.jsonl"
        primary.write_bytes(b"{}{}")
        for path, expected in ((relative, "0" * 64), (relative, "invalid"), ("../outside.jsonl", digest), (str(target), digest), (r"C:\outside.jsonl", digest), ("AI Memory/events.jsonl", digest)):
            with self.subTest(path=path):
                before = self._tree_snapshot(self.vault_path)
                output = repair_jsonl(self.vault_path, path, expected)
                self.assertEqual(output["status"], "error", output)
                self.assertEqual(self._tree_snapshot(self.vault_path), before)

    def test_repair_jsonl_rejects_symlink_target_ancestor_and_locks(self):
        self.external_root.mkdir(parents=True)
        external_file = self.external_root / "events.jsonl"
        external_file.write_bytes(b"{}{}")
        digest = hashlib.sha256(external_file.read_bytes()).hexdigest()
        for case in ("target", "ancestor", "owner-lock", "store-lock", "vault"):
            with self.subTest(case=case):
                vault = self.vault_path / case
                directory = vault / "AI Memory" / "Routing"
                directory.mkdir(parents=True)
                relative = "AI Memory/Routing/events.jsonl"
                target = vault / relative
                if case == "target":
                    self._make_symlink(target, external_file)
                else:
                    target.write_bytes(b"{}{}")
                if case == "ancestor":
                    shutil.rmtree(directory)
                    self._make_symlink(directory, self.external_root)
                elif case in {"owner-lock", "store-lock"}:
                    lock_parent = vault / "AI Memory" if case == "owner-lock" else directory
                    self._make_symlink(lock_parent / ".lock", external_file)
                elif case == "vault":
                    alias = self.vault_path / "vault-alias"
                    self._make_symlink(alias, vault)
                    vault = alias
                before = self._tree_snapshot(self.vault_path)
                external_before = self._tree_snapshot(self.external_root)
                output = repair_jsonl(vault, relative, digest)
                self.assertEqual(output["status"], "error", output)
                self.assertEqual(self._tree_snapshot(self.vault_path), before)
                self.assertEqual(self._tree_snapshot(self.external_root), external_before)

    def test_repair_jsonl_respects_existing_memory_owner_lock(self):
        target, relative, digest = self._auxiliary_store(b"{}{}")
        runtime_path = PROJECT_ROOT / "qin_llm_wiki" / "templates" / "vault" / "AI Memory" / "ai_memory.py"
        specification = importlib.util.spec_from_file_location("repair_lock_ai_memory", runtime_path)
        runtime = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(runtime)
        with (self.vault_path / "AI Memory" / ".lock").open("a", encoding="utf-8") as owner_lock:
            runtime._lock(owner_lock)
            completed = subprocess.run([sys.executable, "-B", "-m", "qin_llm_wiki.cli", "repair-jsonl", "--vault", str(self.vault_path), "--path", relative, "--expected-sha256", digest], cwd=PROJECT_ROOT, text=True, capture_output=True, check=False, timeout=15, **hidden_process_options())
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("lock is busy", json.loads(completed.stdout)["message"])
        self.assertEqual(target.read_bytes(), b"{}{}")
        self.assertFalse(list(target.parent.glob(".jsonl-repair-*")))


if __name__ == "__main__":
    unittest.main()
