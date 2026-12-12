"""Release gates discovered by the existing cross-platform test job."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from qin_llm_wiki.cli import MANAGED_FILES, SEED_FILES, _write_architecture, compare_architecture, privacy_check
from qin_llm_wiki.hidden_process import hidden_process_options


ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    @unittest.skipUnless((ROOT / ".git").exists(), "Requires a Git checkout")
    def test_publishable_index(self):
        result = privacy_check(ROOT, tracked=True)
        self.assertEqual(result["status"], "pass", result["findings"])

    @unittest.skipUnless(os.getenv("GITHUB_ACTIONS") or os.getenv("QIN_LLM_WIKI_BUILD"),
                         "Package build needs a build backend or access to the package index")
    def test_wheel_generates_the_same_vault_as_source(self):
        cache = Path(os.getenv("QIN_LLM_WIKI_TEST_CACHE", ROOT / "Cache/temp-release")).resolve()
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as directory:
            run = Path(directory)
            source = run / "source"
            shutil.copytree(ROOT / "qin_llm_wiki", source / "qin_llm_wiki",
                            ignore=shutil.ignore_patterns("Cache", "__pycache__", "*.pyc"))
            for filename in ("pyproject.toml", "setup.py", "setup.cfg", "MANIFEST.in", "README.md", "LICENSE"):
                shutil.copyfile(ROOT / filename, source / filename)
            env = dict(os.environ, TMPDIR=directory, TMP=directory, TEMP=directory,
                       PYTHONUTF8="1", PIP_CACHE_DIR=str(run / "pip"))
            env.pop("PYTHONPATH", None)

            def python(cwd, *args):
                result = subprocess.run([sys.executable, "-B", "-m", *args], cwd=cwd, env=env,
                                        capture_output=True, text=True, encoding="utf-8", errors="replace",
                                        timeout=180, **hidden_process_options())
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout

            python(source, "pip", "wheel", "--no-deps", "--wheel-dir", str(run), ".")
            wheel, = run.glob("*.whl")
            installed = run / "installed"
            prefix = "qin_llm_wiki/templates/vault/"
            with zipfile.ZipFile(wheel) as archive:
                contents = {name[len(prefix):] for name in archive.namelist() if name.startswith(prefix)}
                self.assertEqual(contents, set(MANAGED_FILES) | set(SEED_FILES))
                archive.extractall(installed)
            reference, candidate = run / "reference", run / "candidate"
            self.assertEqual(_write_architecture(reference, "Source", False)["status"], "written")
            output = python(installed, "qin_llm_wiki", "init", "--vault", str(candidate))
            self.assertEqual(json.loads(output)["status"], "written")
            comparison = compare_architecture(reference, candidate, run_runtime=True)
            self.assertTrue(comparison["same_architecture"], comparison)
