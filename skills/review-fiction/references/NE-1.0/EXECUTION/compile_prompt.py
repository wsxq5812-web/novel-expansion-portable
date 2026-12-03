"""Compile selected rules and record exact inputs; no model invocation."""
from pathlib import Path
import argparse,json,sys
from contract import ROOT,normalize,compile_prompt,check_receipt,load_prompt_routes,compilation_record,load_json,plugin_version,package_directory

def main():
    p=argparse.ArgumentParser(description=f'{plugin_version()} selected prompt compiler')
    p.add_argument('input',type=Path);p.add_argument('--preset',type=Path)
    p.add_argument('--output-dir',required=True,type=Path);p.add_argument('--max-chars',type=int)
    p.add_argument('--task',action='append',choices=[*load_prompt_routes()['tasks'],'all'],help='Repeat for several detail sets; default general')
    p.add_argument('--fixture',action='store_true')
    args=p.parse_args();raw=load_json(args.input)
    preset=load_json(args.preset) if args.preset else None
    c=normalize(raw,preset);prompt=compile_prompt(c,args.max_chars,tasks=args.task)
    record=compilation_record(c,prompt,args.task)
    package_root=package_directory()
    if args.output_dir.resolve().is_relative_to(package_root.resolve()):raise ValueError('output-dir must be outside the package')
    args.output_dir.mkdir(parents=True,exist_ok=True);lock=args.output_dir/'.compile.lock'
    try:lock.mkdir()
    except FileExistsError:raise ValueError('output directory is already in use')
    try:
        outputs=['canonical.json','prompt.txt','receipt.json','selection.json']
        if any((args.output_dir/x).exists() for x in outputs):raise ValueError('output exists; use a new run directory')
        receipt={'run_id':c['run_id'],'package_version':c['package_version'],'source_sha256':c['source_sha256'],
          'input_sha256':c['input_sha256'],'candidate_sha256':None,'prompt_compilation':'PASS',
          'manuscript_generation':'NOT_RUN','semantic_review':'NOT_RUN','user_acceptance':'NOT_RUN',
          'evidence_kind':'TEST_FIXTURE' if args.fixture else 'REAL_MANUSCRIPT','read_coverage':[],
          'notes':['Prompt compiled only; selection.json records selected rules and prompt hash.']}
        if load_prompt_routes()['layout']=='plugin':
            for key in ['package_version','prompt_compilation','read_coverage','notes']:receipt.pop(key)
            receipt['user_acceptance']='NOT_REQUESTED'
        check_receipt(c,receipt)
        for name,value in [('canonical.json',c),('receipt.json',receipt),('selection.json',record)]:
            (args.output_dir/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        (args.output_dir/'prompt.txt').write_text(prompt,encoding='utf-8')
        print(json.dumps({'status':'COMPILED','characters':len(prompt),'selected':record['tasks'],'manuscript_generation':'NOT_RUN'},ensure_ascii=False))
    finally:lock.rmdir()

if __name__=='__main__':
    try:main()
    except (ValueError,OSError) as exc:print(str(exc),file=sys.stderr);raise SystemExit(1)
