"""Run from the release root with assertions enabled.

python -B revision_03/reproduce.py
python -B revision_03/reproduce.py --phme --output ../article
python -B revision_03/reproduce.py --full --output ../article-full --keep-work ../local-run
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'revision_02'))
import replay as base


def csv_rows(file):
    with file.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f))


def check_phme(work, expected):
    """Hash each locally generated CSV after UTF-8 decoding and newline normalisation."""
    report = {}
    for name, target in expected.items():
        path = work/name
        digest = hashlib.sha256(path.read_text(encoding='utf-8-sig').encode('utf-8')).hexdigest()
        if digest != target:
            raise ValueError('Regenerated PHME result differs: '+name)
        report[name] = {'rows':len(csv_rows(path))-1, 'sha256_lf':digest}
    for key in ('audit','audit_aoi'):
        audit = json.loads((work/'revision_01/batches'/(key+'.json')).read_bytes())
        assert audit['mismatches']==0
    base.check_fields(work/'revision_02/fields')
    print('PHME: regenerated and checked',len(report),'CSV files,',
          sum(r['rows'] for r in report.values()),'rows across analysis conditions.',flush=True)
    return report


def main():
    if not __debug__:
        raise SystemExit('Use Python without -O')
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument('--full',action='store_true',help='Repeat all stages from the released inputs and public records.')
    modes.add_argument('--phme',action='store_true',help='Regenerate the PHME analysis and use archived results for the other experiments.')
    p.add_argument('--output',type=Path,help='New external directory for the six article tables, nine supplementary tables and six figures. Requires --full or --phme.')
    p.add_argument('--keep-work',type=Path,help='New external directory for local intermediate results. Do not redistribute the working tree.')
    args = p.parse_args()
    online = args.phme or args.full
    if args.output and not online:
        p.error('Figure 5 requires the original data. Add --phme or --full.')
    paths = [x.resolve() for x in (args.output,args.keep_work) if x]
    for path in paths:
        if path.exists() or path.is_relative_to(ROOT):
            p.error('Choose new directories outside this release.')
    if online:
        cache = Path(os.environ.get('PHME_DATA',Path.home()/'.cache'/'pilam_phme2022')).expanduser().resolve()
        if cache.is_relative_to(ROOT):
            p.error('Use an external PHME_DATA cache.')
        os.environ['PHME_DATA'] = str(cache)
        paths.append(cache)
    if any(a.is_relative_to(b) for i,a in enumerate(paths) for j,b in enumerate(paths) if i!=j):
        p.error('Output, working tree and cache must be separate directories.')
    names = base.verified_files()
    expected = json.loads((ROOT/'revision_03/phme_checksums.json').read_bytes())
    assert len(expected)==13 and not set(expected).intersection(names)
    with tempfile.TemporaryDirectory(prefix='lot-replay-') as tmp:
        work = Path(tmp)/'work'/'source'

        def call(script,*params):
            print('Running',script,flush=True)
            subprocess.run([sys.executable,'-B',script,*params],cwd=work,check=True,
                 env={**os.environ,'MPLCONFIGDIR':str(Path(tmp)/'mpl'),'PYTHONUTF8':'1','PYTHONIOENCODING':'utf8'})

        for path in names:
            if path.startswith(('figures/','tables/Table')):
                continue
            (work/path).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/path,work/path)
        assert not any((work/path).exists() for path in expected)
        # Run the full manufacturing sequence, or just rebuild the board records.
        if args.phme:
            call('revision_01/replay.py','boards')
            call('revision_02/fields/field_audit.py','--phme-only')
        base.replay(work,args.full)
        phme = check_phme(work,expected) if online else {}
        if args.full:
            # Recompute the eight evidence files without reading the stored estimates.
            call('revision_03/evidence/check.py')
            fresh = Path(tmp)/'fresh'
            call('revision_03/evidence/check.py','--full','--regenerate',str(fresh))
            assert len(list(fresh.glob('*.csv')))==8
            for file in fresh.glob('*.csv'):
                shutil.copyfile(file,work/'revision_03/evidence'/file.name)
        call('revision_03/evidence/check.py')
        call('revision_03/joint/joint.py','--write')
        call('tables/build.py')
        checked = []
        for name in names:
            if name.endswith('.csv'):
                # Multiple dual witnesses can certify the same integer optimum.
                if name.endswith('/dual_weights.csv') and args.full:
                    continue
                assert csv_rows(work/name)==csv_rows(ROOT/name),name
                checked.append(name)
        out = Path(tmp)/'article'
        if online:
            call('revision_03/supplement.py',str(out))
        if args.output:
            call('revision_03/artwork/figures.py',str(out))
            args.output.mkdir(parents=True)
            for i in range(1,6):
                for f in [work/'tables'/f'Table{i}.csv',out/f'Fig{i}.pdf']:
                    shutil.copyfile(f,args.output/f.name)
            for f in out.glob('TableS*.csv'):
                shutil.copyfile(f,args.output/f.name)
            call('revision_05/reproduce.py','--output',str(args.output.resolve()))
            print('Wrote six figures, six main tables and nine supplementary tables to',args.output)
        else:
            call('revision_05/reproduce.py')
        if args.keep_work:
            details = dict(mode='full' if args.full else 'phme' if args.phme else 'offline',
                           local_phme=phme,compared_csv=checked,python=sys.version)
            (work/'LOCAL_REPLAY.json').write_text(json.dumps(details,indent=2)+'\n',encoding='utf8')
            shutil.copytree(work,args.keep_work)
            print('Local analysis tree (not for distribution):',args.keep_work)
        print('PASS. Compared',len(checked),'deposited CSV files in the working copy.')
        if not online:
            print('Offline checks only. Use --full for the PHME and CiP source analyses and all article outputs.')


if __name__=='__main__':
    main()
