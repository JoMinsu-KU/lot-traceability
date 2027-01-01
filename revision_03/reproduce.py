"""Check the current article or regenerate its five tables and five figures in an empty directory.
Examples: python -B revision_03/reproduce.py
          python -B revision_03/reproduce.py --output ../article
          python -B revision_03/reproduce.py --full --output ../article-full
"""
from pathlib import Path
import sys,argparse,shutil,subprocess,tempfile,csv,os,hashlib,json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'revision_02'))
import replay as base

def main():
    if not __debug__:raise SystemExit('Use Python without -O')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--full',action='store_true',help='Include remote data, original analyses and new LP solves')
    p.add_argument('--output',type=Path,help='New folder outside this release for the current five figures and five tables')
    args=p.parse_args()
    if args.output and (args.output.exists() or args.output.resolve().is_relative_to(ROOT)):
        p.error('Choose a new directory outside the repository')
    names=base.verified_files()
    with tempfile.TemporaryDirectory(prefix='lot-replay-') as tmp:
        work=Path(tmp)/'work'/'source'
        def call(script,*params):
            print('Running',script,flush=True)
            subprocess.run([sys.executable,'-B',script,*params],cwd=work,check=True,
                 env={**os.environ,'MPLCONFIGDIR':str(Path(tmp)/'mpl'),'PYTHONUTF8':'1','PYTHONIOENCODING':'utf8'})
        for path in names:
            if path.startswith('figures/') or path.startswith('tables/Table'):continue
            (work/path).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/path,work/path)
        base.replay(work,args.full)
        call('revision_03/evidence/check.py',*(['--full'] if args.full else []))
        call('revision_03/joint/joint.py','--write')
        call('tables/build.py')
        checked=[]
        for name in names:
            if name.endswith('.csv'):
                with (work/name).open(encoding='utf-8-sig',newline='') as a,(ROOT/name).open(encoding='utf-8-sig',newline='') as b:
                    assert list(csv.reader(a))==list(csv.reader(b)),name
                checked.append(name)
        if args.output:
            out=Path(tmp)/'article'
            call('revision_03/artwork/figures.py',str(out))
            args.output.mkdir(parents=True)
            for i in range(1,6):
                for f in [work/'tables'/f'Table{i}.csv',out/f'Fig{i}.pdf']:
                    shutil.copyfile(f,args.output/f.name)
            print('Wrote the current five figures and five tables to',args.output)
        print('PASS. Verified file integrity and compared',len(checked),'CSV files in the working copy.')
        if not args.full:print('Offline mode uses deposited physical summaries and schedule certificates.')
if __name__=='__main__':main()
