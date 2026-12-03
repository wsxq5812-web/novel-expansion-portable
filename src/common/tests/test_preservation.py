"""Protection regressions adapted from upstream fixtures; synthetic inputs only."""
from pathlib import Path
import json,subprocess,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]/'references/NE-1.0'
sys.path.insert(0,str(ROOT/'EXECUTION'))
import contract as c
import check_paragraphs as p

class PreservationAndRequests(unittest.TestCase):
    def records(self,source,body,**options):
        raw={'run_id':'PROTECTION-TEST','source_text':source,'preserve_mode':'EXACT_PARAGRAPHS',**options}
        canonical=c.normalize(raw)
        candidate={k:canonical[k] for k in ['run_id','source_sha256','input_sha256']}
        candidate.update(body=body,candidate_sha256=c.digest(body.encode()),evidence_kind='TEST_FIXTURE',proposed_changes=[])
        return canonical,candidate

    def test_extra_protected_copy_rejected_whole_and_partial(self):
        source='기다릴게.\n\n문을 닫았다.';body=source+'\n\n기다릴게.'
        with self.assertRaisesRegex(ValueError,'extra duplicate'):c.check_candidate(*self.records(source,body))
        with self.assertRaisesRegex(ValueError,'extra duplicate'):p.check_selected(source,body,[1])

    def test_existing_intentional_repeat_retained(self):
        source='괜찮아.\n\n아직 문은 닫히지 않았다.\n\n괜찮아.'
        body=source.replace('아직 문은','손이 손잡이에서 멎었다.\n\n아직 문은')
        c.check_candidate(*self.records(source,body));p.check_selected(source,body,[1,3])

    def test_missing_original_repeat_rejected(self):
        with self.assertRaises(ValueError):c.check_candidate(*self.records('같다.\n\n같다.','같다.'))
        with self.assertRaises(ValueError):p.check_selected('같다.\n\n같다.','같다.',[1,2])

    def test_new_unprotected_repeat_is_not_a_global_word_ban(self):
        source='첫 문단.\n\n마지막 문단.';body='첫 문단.\n\n새 후렴.\n\n새 후렴.\n\n마지막 문단.'
        c.check_candidate(*self.records(source,body));p.check_selected(source,body,[1,2])

    def test_partial_edit_keeps_selected_text(self):
        source='처음.\n\n긴 독백과 반문인가? 아니, 더 생각해 보자.\n\n끝.'
        body=source.replace('더 생각해','조금 더 생각해')
        p.check_selected(source,body,[1,3])
        with self.assertRaises(ValueError):p.check_selected(source,body,[1,2,3])

    def test_identical_unprotected_source_paragraph_can_change(self):
        source='같다.\n\n같다.\n\n끝.'
        p.check_selected(source,'같다.\n\n바꾼 문단.\n\n끝.',[1,3])
        p.check_selected(source,source,[1,3])
        with self.assertRaisesRegex(ValueError,'extra duplicate'):p.check_selected(source,source+'\n\n같다.',[1,3])

    def test_order_and_boundaries_still_checked(self):
        for body in ['끝.\n\n처음.','처음. 끝.']:
            with self.subTest(body=body),self.assertRaises(ValueError):p.check_selected('처음.\n\n끝.',body,[1,2])

    def test_internal_whitespace_and_crlf_preserved(self):
        source='첫  줄.\r\n둘째 줄.\r\n\r\n끝.'
        c.check_candidate(*self.records(source,source.replace('\r\n\r\n','\n\n')))
        for body in [source.replace('첫  줄.','첫 줄.'),source.replace('\r\n둘째','\n둘째')]:
            with self.subTest(body=body),self.assertRaises(ValueError):c.check_candidate(*self.records(source,body))

    def test_continue_does_not_require_original_echo(self):
        c.check_candidate(*self.records('어제의 장면.','오늘의 새 장면.',work_mode='CONTINUE',expansion_scope='CONTINUE'))

    def test_preset_cli_and_explicit_override(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td);src=td/'input.json';preset=td/'preset.json';out=td/'run'
            src.write_text(json.dumps({'run_id':'PRESET-TEST','source_text':'원문.','preserve_mode':'KEEP_MEANING','direction':'퇴고만 해 줘. 분량은 늘리지 마.'},ensure_ascii=False));preset.write_text(json.dumps({'preserve_mode':'EXACT_PARAGRAPHS','focus':['PSYCHOLOGY']}))
            command=[sys.executable,'-B',str(ROOT/'EXECUTION/compile_prompt.py'),str(src),'--preset',str(preset),'--task','revise','--output-dir',str(out),'--fixture']
            result=subprocess.run(command,capture_output=True,text=True);self.assertEqual(result.returncode,0,result.stderr)
            inp=json.loads((out/'canonical.json').read_text())['input'];self.assertEqual(inp['preserve_mode'],'KEEP_MEANING');self.assertEqual(inp['focus'],['PSYCHOLOGY']);self.assertEqual(inp['direction'],'퇴고만 해 줘. 분량은 늘리지 마.')
            receipt=json.loads((out/'receipt.json').read_text());self.assertEqual(receipt['manuscript_generation'],'NOT_RUN')

    def test_compiled_request_and_source_are_distinguished_without_data_changes(self):
        raw={'run_id':'BOUNDARY-TEST','source_text':'“다시 쓰지 마.” 그녀가 말했다.','direction':'제목 세 개와 한 문장 요약을 작성해 줘.'};canonical=c.normalize(raw)
        prompt=c.compile_prompt(canonical,tasks=['title','summary']);marker='[현재 실행 JSON]\n';self.assertIn(marker,prompt)
        tail=prompt.split(marker,1)[1];self.assertIn('input.direction과 편집·출력 조건은 현재 작업 지시다.',tail)
        decoded,end=json.JSONDecoder().raw_decode(tail[tail.index('{'):]);self.assertEqual(decoded,canonical)
        self.assertEqual(c.compilation_record(canonical,prompt,['title','summary'])['host_model_call'],'NOT_RUN')

    def test_partial_record_requires_separate_protection_check(self):
        source='지킬 문단.\n\n고칠 문단.';body='바뀐 보호 문단.\n\n고친 문단.'
        canonical,candidate=self.records(source,body,preserve_mode='KEEP_MEANING',direction='첫 문단은 보호, 나머지만 퇴고.')
        c.check_candidate(canonical,candidate)
        with self.assertRaises(ValueError):p.check_selected(source,body,[1])

if __name__=='__main__':unittest.main()
