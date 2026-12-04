from pathlib import Path
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/delivery_guard.py"
spec = importlib.util.spec_from_file_location("delivery_guard_tested", SCRIPT)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
ORIGINAL = "지수는 의자에 앉았다.\n\n허벅지에 닿은 배의 무게가 익숙했다."
EXPANDED = "지수는 의자에 앉았다.\n\n셔츠 자락이 접혔다.\n\n허벅지에 닿은 배의 무게가 익숙했다."


class DeliveryChecks(unittest.TestCase):
    def setUp(self):
        self.job = guard.prepare(ORIGINAL)

    def test_original_paragraphs_and_order_survive(self):
        report, body = guard.verify(self.job, EXPANDED)
        self.assertEqual(body, EXPANDED)
        self.assertEqual(report["protected_paragraphs"], 2)
        self.assertEqual(report["semantic_review"], "NOT_RUN")

    def test_missing_description_is_rejected(self):
        with self.assertRaises(ValueError):
            guard.verify(self.job, "지수는 의자에 앉았다.")

    def test_reordered_paragraphs_are_rejected(self):
        with self.assertRaises(ValueError):
            guard.verify(self.job, "\n\n".join(reversed(ORIGINAL.split("\n\n"))))

    def test_merged_paragraphs_are_rejected(self):
        with self.assertRaises(ValueError):
            guard.verify(self.job, ORIGINAL.replace("\n\n", " "))

    def test_duplicate_protected_text_is_rejected(self):
        with self.assertRaises(ValueError):
            guard.verify(self.job, EXPANDED + "\n\n지수는 의자에 앉았다.")

    def test_postscript_cannot_supply_the_missing_prose(self):
        candidate = "지수는 의자에 앉았다.\n\n**집필 확인 · 자체 대조**\n\n허벅지에 닿은 배의 무게가 익숙했다."
        with self.assertRaises(ValueError):
            guard.verify(self.job, candidate)

    def test_postscript_is_not_published_as_prose(self):
        _, body = guard.verify(self.job, EXPANDED + "\n\n**집필 확인 · 자체 대조**\n미충족 없음")
        self.assertNotIn("집필 확인", body)

    def test_internal_crlf_is_not_normalized(self):
        source = "첫 줄\r\n같은 문단의 다음 줄\r\n\r\n끝 문단."
        job = guard.prepare(source)
        guard.verify(job, source)
        with self.assertRaises(ValueError):
            guard.verify(job, source.replace("\r\n", "\n"))

    def test_only_explicitly_selected_paragraphs_are_locked(self):
        job = guard.prepare(ORIGINAL, selected=[2])
        report, _ = guard.verify(job, ORIGINAL.split("\n\n")[1])
        self.assertEqual(report["protected_paragraphs"], 1)

    def test_explicit_growth_target_is_enforced(self):
        job = guard.prepare(ORIGINAL, min_added_chars=100)
        with self.assertRaises(ValueError):
            guard.verify(job, EXPANDED)

    def test_empty_and_invalid_contracts_are_rejected(self):
        for source, selected in [("", None), (ORIGINAL, []), (ORIGINAL, [0]), (ORIGINAL, [2, 1])]:
            with self.subTest(selected=selected), self.assertRaises(ValueError):
                guard.prepare(source, selected)

    def test_missing_final_message_cannot_pass(self):
        with self.assertRaises(ValueError):
            guard.verify(self.job, None)


class Publishing(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.source = self.root / "source.txt"
        self.source.write_bytes(ORIGINAL.encode("utf-8"))
        self.path = self.root / "job.json"
        self.job = guard.prepare(ORIGINAL, source_path=self.source)
        guard.save(self.path, self.job)

    def tearDown(self):
        self.temporary.cleanup()

    def test_failed_candidate_does_not_replace_existing_final_file(self):
        output = self.root / "final.txt"
        output.write_text("기존 최종 원고", encoding="utf-8")
        with self.assertRaises(ValueError):
            guard.publish(self.job, "요약본", output, self.path)
        self.assertEqual(output.read_text(encoding="utf-8"), "기존 최종 원고")

    def test_failed_candidate_does_not_create_final_file(self):
        output = self.root / "final.txt"
        with self.assertRaises(ValueError):
            guard.publish(self.job, "요약본", output, self.path)
        self.assertFalse(output.exists())

    def test_validated_file_matches_the_verified_body(self):
        output = self.root / "final.txt"
        report = guard.publish(self.job, EXPANDED, output, self.path)
        self.assertEqual(report["body_sha256"], guard.digest(guard.read_text(output)))
        self.assertEqual(guard.read_text(output), EXPANDED)

    def test_original_and_contract_cannot_be_overwritten(self):
        for output in (self.source, self.path):
            with self.subTest(output=output), self.assertRaises(ValueError):
                guard.publish(self.job, EXPANDED, output, self.path)
        self.assertEqual(guard.read_text(self.source), ORIGINAL)
        guard.load(self.path)

    def test_tampered_snapshot_is_rejected(self):
        self.job["source"] = "바뀐 원문"
        guard.save(self.path, self.job)
        with self.assertRaises(ValueError):
            guard.load(self.path)

    def test_aborted_contract_cannot_publish(self):
        self.job["status"] = "ABORTED"
        with self.assertRaises(ValueError):
            guard.publish(self.job, EXPANDED, self.root / "final.txt", self.path)

    def test_cli_prepare_publish_and_reject(self):
        other = self.root / "cli.json"
        result = self.call("prepare", "--source", self.source, "--contract", other)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotEqual(self.call("prepare", "--source", self.source, "--contract", other).returncode, 0)
        candidate = self.root / "candidate.txt"
        candidate.write_text("묘사를 삭제한 본문", encoding="utf-8")
        output = self.root / "delivered.txt"
        bad = self.call("publish", "--contract", other, "--candidate", candidate, "--output", output)
        self.assertEqual(bad.returncode, 1)
        self.assertFalse(output.exists())
        candidate.write_text(EXPANDED, encoding="utf-8")
        good = self.call("publish", "--contract", other, "--candidate", candidate, "--output", output)
        self.assertEqual(good.returncode, 0, good.stdout)
        self.assertEqual(guard.read_text(output), EXPANDED)

    def call(self, *args):
        return subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, args)], capture_output=True, text=True, timeout=10)


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary.name)
        self.base = {"session_id": "test-session", "cwd": str(self.directory)}
        self.arm()

    def tearDown(self):
        self.temporary.cleanup()

    def event(self, kind, **values):
        return {**self.base, "hook_event_name": kind, **values}

    def arm(self):
        return guard.hook(self.event("UserPromptSubmit", prompt="원문 문단은 그대로 보존해 확장해 줘.\n<novel-source>\n" + ORIGINAL + "\n</novel-source>"), self.directory)

    def stop(self, body, **values):
        return guard.hook(self.event("Stop", last_assistant_message=body, **values), self.directory)

    def test_failed_turn_is_automatically_continued(self):
        result = self.stop("요약한 결과\n\n**집필 확인 · 자체 대조**\n미충족")
        self.assertEqual(result["decision"], "block")
        self.assertEqual(guard.load(guard.state_path(self.base, self.directory))["status"], "ACTIVE")

    def test_continuation_flag_does_not_bypass_rechecking(self):
        self.stop("누락본")
        result = self.stop("다시 누락본", stop_hook_active=True)
        self.assertEqual(result["decision"], "block")

    def test_continuation_prompt_keeps_the_contract(self):
        self.stop("누락본")
        guard.hook(self.event("UserPromptSubmit", prompt="누락을 복원해 다시 작성하세요."), self.directory)
        self.assertEqual(self.stop("여전히 누락본")["decision"], "block")

    def test_corrected_body_passes_after_a_failure(self):
        self.stop("누락본")
        self.assertEqual(self.stop(EXPANDED), {})
        state = guard.load(guard.state_path(self.base, self.directory))
        self.assertEqual(state["status"], "PASSED")
        self.assertEqual(state["attempts"], 1)

    def test_retry_limit_stops_without_approving(self):
        for _ in range(4):
            result = self.stop("누락본", stop_hook_active=True)
        self.assertFalse(result["continue"])
        self.assertEqual(guard.load(guard.state_path(self.base, self.directory))["status"], "FAILED")
        self.assertFalse(self.stop(EXPANDED)["continue"])

    def test_other_sessions_are_not_checked_against_this_source(self):
        event = {**self.event("Stop", last_assistant_message="무관한 답변"), "session_id": "another-session"}
        self.assertEqual(guard.hook(event, self.directory), {})

    def test_unfinished_source_cannot_be_silently_replaced(self):
        self.assertEqual(self.arm()["decision"], "block")

    def test_directory_change_does_not_disarm_the_session(self):
        event = {**self.event("Stop", last_assistant_message="누락본"), "cwd": str(self.directory / "other")}
        self.assertEqual(guard.hook(event, self.directory)["decision"], "block")

    def test_published_file_can_be_delivered_as_a_link(self):
        path = guard.state_path(self.base, self.directory)
        output = self.directory / "final.txt"
        guard.publish(guard.load(path), EXPANDED, output, path)
        self.assertEqual(self.stop("[최종 원고](" + str(output) + ")"), {})
        self.assertEqual(guard.load(path)["status"], "PASSED")

    def test_published_file_is_checked_again_when_the_turn_stops(self):
        path = guard.state_path(self.base, self.directory)
        output = self.directory / "final.txt"
        guard.publish(guard.load(path), EXPANDED, output, path)
        output.write_text("게시 뒤 삭제된 본문", encoding="utf-8")
        self.assertEqual(self.stop("[최종 원고](" + str(output) + ")")["decision"], "block")

    def test_link_to_a_different_file_is_not_verified_delivery(self):
        path = guard.state_path(self.base, self.directory)
        guard.publish(guard.load(path), EXPANDED, self.directory / "final.txt", path)
        self.assertEqual(self.stop("[다른 파일](unverified.txt)")["decision"], "block")

    def test_explicit_cancel_stops_protection_for_later_work(self):
        guard.hook(self.event("UserPromptSubmit", prompt="/novel-guard cancel"), self.directory)
        self.assertEqual(self.stop("취소 후 일반 대화"), {})

    def test_malformed_source_block_is_not_silently_ignored(self):
        event = {**self.base, "session_id": "bad-input", "hook_event_name": "UserPromptSubmit", "prompt": "<novel-source>끝 태그 없음"}
        self.assertEqual(guard.hook(event, self.directory)["decision"], "block")

    def test_abort_allows_only_a_reason_without_a_replacement_story(self):
        path = guard.state_path(self.base, self.directory)
        state = guard.load(path)
        state.update(status="ABORTED", abort_reason="요청한 핵심을 제공할 수 없습니다.")
        guard.save(path, state)
        self.assertIn("systemMessage", self.stop(state["abort_reason"]))
        self.assertFalse(self.stop("임의로 바꾼 본문\n" + state["abort_reason"])["continue"])

    def test_cli_hook_errors_are_explicit_stop_decisions(self):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "hook"], input="{}", capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0)
        self.assertFalse(json.loads(result.stdout)["continue"])


if __name__ == "__main__":
    unittest.main()
