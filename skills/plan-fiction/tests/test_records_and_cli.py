"""Record regressions adapted for NE-1.0 from the Drive validation cases.

All records and prose here are synthetic. Passing these tests establishes file
and record behavior, not literary quality or a real user's approval.
"""
from pathlib import Path
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SKILL_ROOT = Path(__file__).resolve().parents[1]
EXECUTION = SKILL_ROOT / "references/NE-1.0/EXECUTION"
sys.path.insert(0, str(EXECUTION))
import contract as c


def records():
    canonical = c.normalize({
        "run_id": "VALIDATION-FIXTURE",
        "source_text": "문 앞에서 기다렸다.\n\n봉투는 아직 열지 않았다.",
    })
    candidate = {k: canonical[k] for k in ("run_id", "source_sha256", "input_sha256")}
    candidate.update(
        body=canonical["input"]["source_text"] + "\n\n그가 문을 두드렸다.",
        evidence_kind="TEST_FIXTURE", proposed_changes=[],
    )
    candidate["candidate_sha256"] = c.digest(candidate["body"].encode("utf-8"))
    review = {k: candidate[k] for k in (
        "run_id", "source_sha256", "input_sha256", "candidate_sha256", "evidence_kind",
    )}
    review.update(
        reviewer_kind="SELF_REVIEW",
        gates=[{"id": f"G{i:02}", "status": "NOT_RUN", "evidence": ""} for i in range(1, 13)],
        overall="NOT_RUN",
    )
    receipt = {k: candidate[k] for k in (
        "run_id", "source_sha256", "input_sha256", "candidate_sha256", "evidence_kind",
    )}
    receipt.update(manuscript_generation="DONE", semantic_review="NOT_RUN", user_acceptance="NOT_REQUESTED")
    return canonical, candidate, review, receipt


class StrictJSONTests(unittest.TestCase):
    def load_text(self, text, operation=c.load_json, relative="input.json"):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            return operation(path)

    def test_valid_json_encoding_stays_canonical(self):
        self.assertEqual(c.json_bytes({"z": 1, "가": [True, None]}), '{"z":1,"가":[true,null]}'.encode())
        self.assertEqual(self.load_text('{"값": [1, 2.5, true, null]}'), {"값": [1, 2.5, True, None]})

    def test_duplicate_keys_rejected_at_any_depth(self):
        for text in ('{"a":1,"a":2}', '{"a":{"x":1,"x":2}}'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                self.load_text(text)

    def test_nonstandard_number_literals_rejected(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "invalid JSON number"):
                self.load_text('{"value":' + value + '}')

    def test_programmatic_nonfinite_numbers_cannot_be_hashed(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                c.json_bytes({"nested": [value]})

    def test_schema_loader_rejects_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "SCHEMA").mkdir()
            (root / "SCHEMA/bad.json").write_text('{"type":"object","type":"array"}')
            with mock.patch.object(c, "ROOT", root), self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                c.load_schema("bad.json")

    def test_route_loader_rejects_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "EXECUTION").mkdir()
            (root / "EXECUTION/prompt_routes.json").write_text(
                '{"schema_version":1,"layout":"plugin","common":[],"tasks":{},"tasks":{}}'
            )
            with mock.patch.object(c, "ROOT", root), self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                c.load_prompt_routes()

    def test_invalid_input_and_bool_length_rejected(self):
        for extra in ({"unrecognized": 1}, {"target_length": {"min_chars": True, "max_chars": 10}},
                      {"target_length": {"min_chars": 10, "max_chars": 3}}, {"expansion_scope": "CONTINUE"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                c.normalize({"run_id": "INPUT", "source_text": "원문.", **extra})


class RecordContractTests(unittest.TestCase):
    def setUp(self):
        self.canonical, self.candidate, self.review, self.receipt = records()

    def test_valid_record_chain_keeps_unrun_semantics(self):
        c.check_candidate(self.canonical, self.candidate)
        c.check_review(self.canonical, self.candidate, self.review)
        c.check_receipt(self.canonical, self.receipt, self.candidate, self.review)
        self.assertEqual(self.review["overall"], "NOT_RUN")

    def test_canonical_content_tamper_rejected(self):
        self.canonical["input"]["source_text"] += "다른 원문."
        with self.assertRaisesRegex(ValueError, "mismatch"):
            c.check_candidate(self.canonical, self.candidate)

    def test_foreign_candidate_lineage_rejected(self):
        for key, value in (("run_id", "OTHER"), ("source_sha256", "0" * 64), ("input_sha256", "0" * 64)):
            candidate = {**self.candidate, key: value}
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "lineage mismatch"):
                c.check_candidate(self.canonical, candidate)

    def test_changed_body_or_empty_body_rejected(self):
        for body in (self.candidate["body"] + "변경", " \n\t"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                c.check_candidate(self.canonical, {**self.candidate, "body": body})

    def test_candidate_outside_requested_length_rejected(self):
        canonical = c.normalize({"run_id": "SHORT", "source_text": "원문.",
                                 "target_length": {"min_chars": 1, "max_chars": 2}})
        candidate = {**self.candidate, **{k: canonical[k] for k in ("run_id", "source_sha256", "input_sha256")}}
        with self.assertRaisesRegex(ValueError, "length outside"):
            c.check_candidate(canonical, candidate)

    def test_review_wrong_candidate_evidence_or_lineage_rejected(self):
        for key, value in (("candidate_sha256", "0" * 64), ("evidence_kind", "REAL_MANUSCRIPT"),
                           ("run_id", "OTHER"), ("source_sha256", "0" * 64), ("input_sha256", "0" * 64)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.check_review(self.canonical, self.candidate, {**self.review, key: value})

    def test_review_missing_or_duplicate_gate_rejected(self):
        for gates in (self.review["gates"][:-1], self.review["gates"][1:] + [self.review["gates"][1]]):
            with self.subTest(gates=gates), self.assertRaises(ValueError):
                c.check_review(self.canonical, self.candidate, {**self.review, "gates": gates})

    def test_evaluated_gates_require_actual_recorded_evidence(self):
        for status in ("PASS", "FAIL", "HOLD", "NA"):
            review = copy.deepcopy(self.review)
            review["gates"][9]["status"] = status
            with self.subTest(status=status), self.assertRaisesRegex(ValueError, "lacks evidence"):
                c.check_review(self.canonical, self.candidate, review)

    def test_na_is_only_for_g10_and_not_real_person_based(self):
        review = copy.deepcopy(self.review)
        review["gates"][9].update(status="NA", evidence="합성 창작 인물 시험")
        c.check_review(self.canonical, self.candidate, review)
        review["gates"][0].update(status="NA", evidence="시험")
        with self.assertRaisesRegex(ValueError, "invalid NA"):
            c.check_review(self.canonical, self.candidate, review)
        canonical = c.normalize({**self.canonical["input"], "real_person_based": True})
        candidate = {**self.candidate, "input_sha256": canonical["input_sha256"]}
        review = copy.deepcopy(self.review)
        review["input_sha256"] = canonical["input_sha256"]
        review["gates"][9].update(status="NA", evidence="시험")
        with self.assertRaisesRegex(ValueError, "invalid NA"):
            c.check_review(canonical, candidate, review)

    def test_overall_status_uses_fail_hold_unrun_precedence(self):
        for statuses, expected in ((["PASS"] * 12, "PASS"), (["PASS"] * 11 + ["NOT_RUN"], "NOT_RUN"),
                                   (["PASS"] * 10 + ["NOT_RUN", "HOLD"], "HOLD"),
                                   (["PASS"] * 9 + ["NOT_RUN", "HOLD", "FAIL"], "FAIL")):
            review = copy.deepcopy(self.review)
            for gate, status in zip(review["gates"], statuses):
                gate.update(status=status, evidence="시험 기록의 상태 검증용 근거")
            review["overall"] = expected
            with self.subTest(expected=expected):
                c.check_review(self.canonical, self.candidate, review)
                review["overall"] = "HOLD" if expected == "PASS" else "PASS"
                with self.assertRaisesRegex(ValueError, "overall inconsistent"):
                    c.check_review(self.canonical, self.candidate, review)

    def test_compilation_only_receipt_does_not_claim_generation(self):
        receipt = {**self.receipt, "candidate_sha256": None, "manuscript_generation": "NOT_RUN"}
        c.check_receipt(self.canonical, receipt)
        for extra in ({"candidate_sha256": self.candidate["candidate_sha256"]}, {"semantic_review": "PASS"},
                      {"evidence_kind": "REAL_MANUSCRIPT", "user_acceptance": "ACCEPTED"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                c.check_receipt(self.canonical, {**receipt, **extra})

    def test_done_requires_matching_actual_candidate(self):
        with self.assertRaisesRegex(ValueError, "requires actual candidate"):
            c.check_receipt(self.canonical, self.receipt)
        for extra in ({"candidate_sha256": "0" * 64}, {"evidence_kind": "REAL_MANUSCRIPT"}, {"run_id": "OTHER"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                c.check_receipt(self.canonical, {**self.receipt, **extra}, self.candidate)

    def test_semantic_result_needs_matching_review_record(self):
        receipt = {**self.receipt, "semantic_review": "HOLD"}
        with self.assertRaisesRegex(ValueError, "requires candidate and review"):
            c.check_receipt(self.canonical, receipt, self.candidate)
        with self.assertRaisesRegex(ValueError, "review result mismatch"):
            c.check_receipt(self.canonical, receipt, self.candidate, self.review)
        review = copy.deepcopy(self.review)
        review["gates"][0].update(status="HOLD", evidence="합성 검수의 보류 상태 시험")
        review["overall"] = "HOLD"
        c.check_receipt(self.canonical, receipt, self.candidate, review)

    def test_fixture_cannot_claim_real_user_acceptance(self):
        for status in ("ACCEPTED", "REJECTED"):
            with self.subTest(status=status), self.assertRaisesRegex(ValueError, "test fixture"):
                c.check_receipt(self.canonical, {**self.receipt, "user_acceptance": status}, self.candidate)

    def test_old_drive_receipt_fields_are_not_imported(self):
        for extra in ({"package_version": "UNSUPPORTED_RECORD_FORMAT"}, {"prompt_compilation": "PASS"},
                      {"read_coverage": []}, {"notes": []}, {"user_acceptance": "PENDING"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                c.check_receipt(self.canonical, {**self.receipt, **extra}, self.candidate)


class RecordCLITests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.canonical, self.candidate, self.review, self.receipt = records()
        self.paths = {}
        for name, value in (("canonical", self.canonical), ("candidate", self.candidate),
                            ("review", self.review), ("receipt", self.receipt)):
            self.paths[name] = self.write(name, value)

    def write(self, name, value):
        path = self.root / (name + ".json")
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return path

    def run_cli(self, *options):
        return subprocess.run([
            sys.executable, "-B", str(EXECUTION / "check_candidate.py"),
            str(self.paths["canonical"]), str(self.paths["candidate"]), *map(str, options),
        ], cwd=self.root, text=True, capture_output=True)

    def test_valid_chain_runs_from_unrelated_directory_without_writing_files(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        result = self.run_cli("--review", self.paths["review"], "--receipt", self.paths["receipt"])
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["validated_records"], ["canonical", "candidate", "review", "receipt"])
        self.assertEqual(report["record_format"], "NE-1.0")
        self.assertEqual(report["plugin_version"], c.plugin_version())
        self.assertFalse(report["automated_literary_review"])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_candidate_only_does_not_claim_optional_records_checked(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["validated_records"], ["canonical", "candidate"])

    def test_bad_candidate_returns_failure_and_no_success_output(self):
        self.candidate["body"] += "해시 불일치"
        self.write("candidate", self.candidate)
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("SHA mismatch", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_invalid_review_is_not_skipped_when_receipt_is_unrun(self):
        self.review["candidate_sha256"] = "0" * 64
        self.write("review", self.review)
        result = self.run_cli("--review", self.paths["review"], "--receipt", self.paths["receipt"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("review candidate mismatch", result.stderr)

    def test_null_review_is_invalid_instead_of_absent(self):
        self.write("review", None)
        result = self.run_cli("--review", self.paths["review"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected object", result.stderr)

    def test_null_receipt_is_invalid_instead_of_absent(self):
        self.write("receipt", None)
        result = self.run_cli("--receipt", self.paths["receipt"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected object", result.stderr)

    def test_semantic_receipt_without_review_fails(self):
        self.receipt["semantic_review"] = "PASS"
        self.write("receipt", self.receipt)
        result = self.run_cli("--receipt", self.paths["receipt"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("requires candidate and review", result.stderr)

    def test_missing_file_and_malformed_json_fail_cleanly(self):
        for text in (None, "{", '{"run_id":"A","run_id":"B"}', '{"value":NaN}'):
            with self.subTest(text=text):
                if text is None:
                    self.paths["candidate"].unlink()
                else:
                    self.paths["candidate"].write_text(text)
                result = self.run_cli()
                self.assertEqual(result.returncode, 1)
                self.assertIn("RECORD CONTRACT FAIL", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_removed_plan_option_is_not_advertised(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("--plan", result.stdout)


if __name__ == "__main__":
    unittest.main()
