"""Keep selective loading and compiler state separate from actual generation."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

SKILL_ROOT = Path(__file__).resolve().parents[1]
EXECUTION = SKILL_ROOT / "references/NE-1.0/EXECUTION"
sys.path.insert(0, str(EXECUTION))
import contract as c


class CompilationTests(unittest.TestCase):
    def setUp(self):
        self.raw = {"run_id": "COMPILATION-FIXTURE", "source_text": "그는 문을 닫았다."}
        self.canonical = c.normalize(self.raw)

    def test_default_is_compact_and_does_not_load_tests(self):
        self.assertEqual(c.selected_paths(self.canonical), ["MASTER/MASTER.txt", "../workflows/dispatch.md"])
        self.assertEqual(c.load_prompt_routes()["common"], ["MASTER/MASTER.txt"])

    def test_existing_aliases_compile_and_keep_format_version(self):
        tasks = c.load_prompt_routes()["tasks"]
        self.assertEqual(set(tasks), {
            "general", "expand", "continue", "revise", "brainstorm", "title", "summary",
            "review", "body", "extra", "branch", "continuity", "sound", "illustrations",
            "messages", "reader-plan", "voice-review", "description-review", "cast-review",
            "manuscript-review", "editorial-handoff",
        })
        for task in tasks:
            with self.subTest(task=task):
                prompt = c.compile_prompt(self.canonical, tasks=[task])
                record = c.compilation_record(self.canonical, prompt, [task])
                self.assertEqual(record["package_version"], c.plugin_version())
                self.assertEqual(record["record_format"], "NE-1.0")
                self.assertEqual(record["host_model_call"], "NOT_RUN")
                self.assertFalse(any("/tests/" in row["path"] for row in record["rules"]))
                self.assertEqual(self.canonical["package_version"], "NE-1.0")

    def test_combined_routes_are_deduplicated(self):
        selected = c.selected_paths(self.canonical, ["expand", "body", "messages", "expand"])
        self.assertEqual(len(selected), len(set(selected)))
        self.assertIn("../workflows/writing.md", selected)
        self.assertIn("../writing-note.md", selected)
        all_paths = c.selected_paths(self.canonical, ["all"])
        self.assertEqual(len(all_paths), len(set(all_paths)))

    def test_explicit_limit_never_truncates_source_or_rules(self):
        prompt = c.compile_prompt(self.canonical, tasks=["expand"])
        self.assertEqual(c.compile_prompt(self.canonical, len(prompt), ["expand"]), prompt)
        with self.assertRaisesRegex(ValueError, "no truncation"):
            c.compile_prompt(self.canonical, len(prompt) - 1, ["expand"])

    def test_compilation_cli_never_promotes_run_states_or_overwrites(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "input.json"
            output = root / "run"
            source.write_text(json.dumps(self.raw, ensure_ascii=False), encoding="utf-8")
            command = [sys.executable, "-B", str(EXECUTION / "compile_prompt.py"), str(source),
                       "--task", "review", "--fixture", "--output-dir", str(output)]
            result = subprocess.run(command, cwd=root, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            receipt = c.load_json(output / "receipt.json")
            self.assertEqual(receipt["manuscript_generation"], "NOT_RUN")
            self.assertEqual(receipt["semantic_review"], "NOT_RUN")
            self.assertEqual(receipt["user_acceptance"], "NOT_REQUESTED")
            c.check_receipt(c.load_json(output / "canonical.json"), receipt)
            before = {p.name: p.read_bytes() for p in output.iterdir()}
            repeated = subprocess.run(command, cwd=root, capture_output=True, text=True)
            self.assertEqual(repeated.returncode, 1)
            self.assertIn("output exists", repeated.stderr)
            self.assertEqual(before, {p.name: p.read_bytes() for p in output.iterdir()})

    def test_compilation_cannot_write_inside_plugin(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "input.json"
            source.write_text(json.dumps(self.raw))
            output = SKILL_ROOT / "forbidden-test-output"
            result = subprocess.run([
                sys.executable, "-B", str(EXECUTION / "compile_prompt.py"), str(source),
                "--output-dir", str(output),
            ], cwd=td, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("outside the package", result.stderr)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
