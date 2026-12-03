"""Check selected or all exact paragraphs without judging story meaning."""
import argparse,re
from pathlib import Path
from contract import check_candidate,digest,normalize,paragraphs,check_protected_paragraphs

def parse_selection(value,count):
    if not value or not value.strip():raise ValueError('protected selection is empty')
    selected=set()
    for item in value.split(','):
        match=re.fullmatch(r'\s*([1-9][0-9]*)(?:-([1-9][0-9]*))?\s*',item)
        if not match:raise ValueError('invalid paragraph selection: '+item)
        start=int(match[1]);end=int(match[2] or match[1])
        if start>end or end>count:raise ValueError('paragraph range is outside source')
        selected.update(range(start,end+1))
    return sorted(selected)

def check_selected(source,body,selected):
    check_protected_paragraphs(source,body,selected)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path);parser.add_argument('candidate',type=Path)
    parser.add_argument('--protected',help='1-based source paragraphs, e.g. 1,4-6; omitted means all')
    parser.add_argument('--fixture',action='store_true')
    args=parser.parse_args()
    try:
        source=args.source.read_bytes().decode('utf-8')
        candidate_bytes=args.candidate.read_bytes();body=candidate_bytes.decode('utf-8')
        if args.protected is not None:
            selected=parse_selection(args.protected,len(paragraphs(source)))
            check_selected(source,body,selected)
            print('PROTECTED_PARAGRAPHS PASS: '+','.join(map(str,selected)))
        else:
            c=normalize({'run_id':'PARAGRAPH-CHECK','source_text':source,'preserve_mode':'EXACT_PARAGRAPHS'})
            check_candidate(c,{'run_id':c['run_id'],'source_sha256':c['source_sha256'],'input_sha256':c['input_sha256'],
              'candidate_sha256':digest(candidate_bytes),'body':body,'evidence_kind':'TEST_FIXTURE' if args.fixture else 'REAL_MANUSCRIPT','proposed_changes':[]})
            print('EXACT_PARAGRAPHS PASS')
    except (OSError,ValueError) as exc:parser.exit(1,f'PARAGRAPH CHECK FAIL: {exc}\n')

if __name__=='__main__':main()
