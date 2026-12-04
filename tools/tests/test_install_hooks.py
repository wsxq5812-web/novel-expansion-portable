from pathlib import Path
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "install_hooks.py"
spec = importlib.util.spec_from_file_location("install_hooks_tested", SCRIPT)
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class Installation(unittest.TestCase):
    def test_cli_preserves_a_configuration_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "tracked-hooks.json"
            target.write_text('{"description":"keep link"}', encoding="utf-8")
            link = root / "hooks.json"
            try:
                link.symlink_to(target)
            except OSError:
                self.skipTest("이 환경은 심볼릭 링크를 만들 수 없습니다.")
            result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--config", str(link)], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(link.is_symlink())
            self.assertIn("Stop", json.loads(target.read_text(encoding="utf-8"))["hooks"])

    def test_existing_handlers_and_unrelated_events_are_preserved(self):
        other = {"type": "command", "command": "existing-check"}
        original = {"description": "기존 설정", "hooks": {"Stop": [{"hooks": [other]}], "SessionStart": [{"hooks": [other]}]}}
        result = installer.merged(original, Path("guard.py"), "python3")
        self.assertEqual(result["description"], original["description"])
        self.assertEqual(result["hooks"]["SessionStart"], original["hooks"]["SessionStart"])
        self.assertEqual(result["hooks"]["Stop"][0], original["hooks"]["Stop"][0])
        self.assertEqual(len(original["hooks"]["Stop"]), 1)

    def test_reinstallation_does_not_duplicate_our_handlers(self):
        once = installer.merged({}, Path("guard.py"), "python3")
        twice = installer.merged(once, Path("guard.py"), "python3")
        self.assertEqual(once, twice)

    def test_remove_preserves_other_handlers_in_the_same_group(self):
        original = {"hooks": {"Stop": [{"matcher": "unchanged", "hooks": [
            {"command": "existing-check"}, {"statusMessage": installer.MARKER}]}]}}
        result = installer.merged(original, Path("guard.py"), "python3", remove=True)
        self.assertEqual(result["hooks"]["Stop"], [{"matcher": "unchanged", "hooks": [{"command": "existing-check"}]}])

    def test_paths_with_spaces_are_quoted(self):
        result = installer.merged({}, Path("project folder/guard.py"), "python3")
        command = result["hooks"]["Stop"][0]["hooks"][0]
        self.assertIn("'project folder/guard.py'", command["command"])
        self.assertIn('"project folder/guard.py"', command["commandWindows"])

    def test_malformed_existing_settings_are_rejected(self):
        for original in ([], {"hooks": []}, {"hooks": {"Stop": "unexpected"}}):
            with self.subTest(original=original), self.assertRaises(ValueError):
                installer.merged(original, Path("guard.py"), "python3")

    def test_cli_dry_run_does_not_change_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "hooks.json"
            path.write_text('{"description":"keep me"}', encoding="utf-8")
            before = path.read_bytes()
            result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--config", str(path), "--dry-run"], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["description"], "keep me")
            self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
