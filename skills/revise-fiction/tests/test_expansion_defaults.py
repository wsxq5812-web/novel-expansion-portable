"""Meaning-preserving defaults and opt-in exact text protection.

These checks cover record contracts, not the literary meaning of a rewrite.
"""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "references/NE-1.0"
sys.path.insert(0, str(ROOT / "EXECUTION"))
import contract as c


class ExpansionDefaults(unittest.TestCase):
    def raw(self, **options):
        return {"run_id": "MEANING-FIXTURE", "source_text": "도윤은 문을 두 번 두드렸다.\n\n안에서 싫다는 대답이 돌아왔다.", **options}

    def candidate(self, canonical, body):
        value = {k: canonical[k] for k in ("run_id", "source_sha256", "input_sha256")}
        value.update(body=body, candidate_sha256=c.digest(body.encode()), evidence_kind="TEST_FIXTURE", proposed_changes=[])
        return value

    def test_default_allows_rephrased_integrated_prose(self):
        canonical = c.normalize(self.raw())
        self.assertEqual(canonical["input"]["preserve_mode"], "KEEP_MEANING")
        body = "도윤의 주먹이 문짝에 두 차례 닿았다. 그가 세 번째로 손을 들기 전에 안쪽에서 거절하는 목소리가 들렸다."
        self.assertTrue(all(p not in body for p in c.paragraphs(canonical['input']['source_text'])))
        c.check_candidate(canonical, self.candidate(canonical, body))

    def test_explicit_exact_protection_still_rejects_source_changes(self):
        canonical = c.normalize(self.raw(preserve_mode="EXACT_PARAGRAPHS"))
        for body in ("그는 문을 두드렸으나 거절당했다.", "도윤은 문을 한 번 두드렸다.\n\n안에서 싫다는 대답이 돌아왔다.", "안에서 싫다는 대답이 돌아왔다."):
            with self.subTest(body=body), self.assertRaises(ValueError):
                c.check_candidate(canonical, self.candidate(canonical, body))

    def test_revise_and_continue_keep_their_editable_defaults(self):
        for options in ({"work_mode": "REVISE_EXPAND"}, {"work_mode": "CONTINUE", "expansion_scope": "CONTINUE"}):
            with self.subTest(options=options):
                canonical = c.normalize(self.raw(**options))
                self.assertEqual(canonical["input"]["preserve_mode"], "KEEP_MEANING")
                c.check_candidate(canonical, self.candidate(canonical, "이번 요청에 따른 새 본문."))

    def test_explicit_protection_is_not_overwritten(self):
        for mode in ("KEEP_MEANING", "REWRITE_ALLOWED", "EXACT_PARAGRAPHS"):
            with self.subTest(mode=mode):
                self.assertEqual(c.normalize(self.raw(preserve_mode=mode))["input"]["preserve_mode"], mode)

    def test_expansion_and_exact_presets_remain_distinct(self):
        for name in ("기본_균형확장.json", "대화심리_확장.json"):
            with self.subTest(name=name):
                canonical = c.normalize(self.raw(), c.load_json(ROOT / "PRESETS" / name))
                self.assertEqual(canonical["input"]["preserve_mode"], "KEEP_MEANING")
        canonical = c.normalize(self.raw(), c.load_json(ROOT / "PRESETS/원문문단_엄격보존.json"))
        self.assertEqual(canonical["input"]["preserve_mode"], "EXACT_PARAGRAPHS")

    def test_explicit_input_still_precedes_preset(self):
        canonical = c.normalize(self.raw(preserve_mode="EXACT_PARAGRAPHS"), c.load_json(ROOT / "PRESETS/기본_균형확장.json"))
        self.assertEqual(canonical["input"]["preserve_mode"], "EXACT_PARAGRAPHS")

    def test_old_explicit_canonical_keeps_its_hash(self):
        for mode in ("KEEP_MEANING", "EXACT_PARAGRAPHS"):
            with self.subTest(mode=mode):
                canonical = c.normalize(self.raw(preserve_mode=mode))
                before = c.json_bytes(canonical)
                c.check_canonical(canonical)
                self.assertEqual(c.json_bytes(canonical), before)
                body = canonical['input']['source_text'] if mode == "EXACT_PARAGRAPHS" else "허용된 표현 수정의 시험 문장."
                c.check_candidate(canonical, self.candidate(canonical, body))


if __name__ == "__main__":
    unittest.main()
