"""State regressions adapted from upstream fixtures; no manuscript meaning verdict."""
from pathlib import Path
import copy
import sys
import unittest

SKILL_ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(SKILL_ROOT/'scripts'))
from check_story_state import validate_ledger


class StateTests(unittest.TestCase):
    def empty_ledger(self):
        return {'schema_version':'NE-1.1','work_id':'fixture','branch_id':'main',
                'parent_branch_id':None,'fork_scene_id':None,'allowed_changes':[],
                'sources':[],'characters':[],'scenes':[],'states':[],'threads':[]}

    def test_foreign_branch_evidence_is_rejected(self):
        d=self.ledger();d['sources'][0]['branch_id']='unrelated'
        with self.assertRaisesRegex(ValueError,'unrelated branch'):validate_ledger(d)

    def ledger(self):
        d=self.empty_ledger();d['work_id']='fixture'
        d['sources']=[{'id':'src','work_id':'fixture','branch_id':'main','kind':'MANUSCRIPT',
                       'locator':'합성 원고 1장','coverage':'시험용 두 장면'}]
        d['characters']=[{'id':'A','name':'지우'},{'id':'B','name':'민서'}]
        d['scenes']=[{'id':'S1','order':1,'story_time':None},{'id':'S2','order':2,'story_time':None}]
        d['states']=[{'id':'q1','subject':'A','target':None,'dimension':'CONDITION','aspect':'호흡',
                      'value':'가쁨','certainty':'CONFIRMED','adoption':'ACCEPTED','scene_id':'S1',
                      'phase':'EXIT','evidence_ids':['src'],'previous_id':None,'change_cause':None,
                      'persistence':'쉬기 전까지','change_condition':'휴식','inherited':False}]
        return d

    def second(self,d):
        q=copy.deepcopy(d['states'][0]);q.update(id='q2',scene_id='S2',phase='ENTRY',previous_id='q1')
        d['states'].append(q);return q

    def test_empty_template_is_valid_but_contains_no_work_evidence(self):
        self.assertEqual(validate_ledger(self.empty_ledger()),
                         {'sources':0,'scenes':0,'states':0,'threads':0})

    def test_unchanged_state_carries_forward(self):
        d=self.ledger();self.second(d);self.assertEqual(validate_ledger(d)['states'],2)

    def test_changed_state_requires_cause(self):
        d=self.ledger();q=self.second(d);q['value']='안정'
        with self.assertRaises(ValueError):validate_ledger(d)
        q['change_cause']='두 장면 사이에 앉아서 쉬었다.';validate_ledger(d)

    def test_previous_link_cannot_skip_latest_state(self):
        d=self.ledger();self.second(d)['previous_id']=None
        with self.assertRaises(ValueError):validate_ledger(d)

    def test_unknown_cannot_contain_asserted_value(self):
        d=self.ledger();d['states'][0]['certainty']='UNKNOWN'
        with self.assertRaises(ValueError):validate_ledger(d)
        d['states'][0].update(value=None,evidence_ids=[]);validate_ledger(d)

    def test_relationships_are_directional(self):
        d=self.ledger();q=d['states'][0];q.update(dimension='RELATIONSHIP',target='B',aspect='신뢰',value='경계')
        other=copy.deepcopy(q);other.update(id='q2',subject='B',target='A',value='호의')
        d['states'].append(other);validate_ledger(d)
        other['previous_id']='q1'
        with self.assertRaises(ValueError):validate_ledger(d)

    def test_foreign_work_and_missing_evidence_are_rejected(self):
        for change in ['foreign','missing']:
            with self.subTest(change=change):
                d=self.ledger()
                if change=='foreign':d['sources'][0]['work_id']='other'
                else:d['states'][0]['evidence_ids']=['absent']
                with self.assertRaises(ValueError):validate_ledger(d)

    def test_candidate_acceptance_needs_current_acceptance_evidence(self):
        d=self.ledger();d['sources'][0]['kind']='CANDIDATE'
        with self.assertRaises(ValueError):validate_ledger(d)
        d['states'][0]['adoption']='PROPOSED';validate_ledger(d)
        d['sources'].append({**d['sources'][0],'id':'approval','kind':'USER_SETTING'})
        d['states'][0].update(adoption='ACCEPTED',evidence_ids=['src','approval']);validate_ledger(d)

    def test_branch_copies_only_initial_snapshot(self):
        d=self.ledger();d.update(branch_id='alternate',parent_branch_id='main',fork_scene_id='S1',allowed_changes=['다른 선택'])
        d['states'][0]['inherited']=True;validate_ledger(d)
        q=self.second(d);q['inherited']=False
        with self.assertRaises(ValueError):validate_ledger(d)
        d['sources'].append({**d['sources'][0],'id':'branch-source','branch_id':'alternate'})
        q['evidence_ids']=['branch-source'];validate_ledger(d)

    def test_duplicate_state_point_and_ids_are_rejected(self):
        d=self.ledger();q=self.second(d);q.update(scene_id='S1',phase='EXIT')
        with self.assertRaises(ValueError):validate_ledger(d)
        q.update(scene_id='S2',id='q1')
        with self.assertRaises(ValueError):validate_ledger(d)

    def test_thread_lifecycle_requires_ordered_links(self):
        d=self.ledger();d['threads']=[{'id':'t1','thread_id':'letter','scene_id':'S1','stage':'PLANTED',
            'reader_known':'봉투가 있다.','prerequisites':['봉투 공개'],'evidence_ids':['src'],
            'previous_id':None,'adoption':'ACCEPTED'}]
        t=copy.deepcopy(d['threads'][0]);t.update(id='t2',scene_id='S2',stage='REINFORCED',previous_id='t1')
        d['threads'].append(t);validate_ledger(d)
        t['previous_id']=None
        with self.assertRaises(ValueError):validate_ledger(d)


if __name__=='__main__':unittest.main(verbosity=2)
