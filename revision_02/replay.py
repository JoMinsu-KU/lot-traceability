"""Run from the extracted ESM_1 archive. The default mode needs only Python."""
from pathlib import Path
import argparse,csv,hashlib,json,os,shutil,subprocess,sys,tempfile
BASE=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())

def verified_files():
    manifest=BASE/'MANIFEST.sha256'
    if not manifest.is_file():raise SystemExit("Use the extracted Online Resource 1 archive.")
    paths=[]
    for line in manifest.read_text(encoding="utf8").splitlines():
        digest,name=line.split('  ',1)
        item=(BASE/name).resolve()
        if not item.is_relative_to(BASE) or not item.is_file() or sha(item)!=digest:
            raise ValueError('SHA-256 verification failed for '+name)
        paths.append(name)
    print('Verified',len(paths),'files against MANIFEST.sha256.',flush=True)
    return paths

def check_fields(folder):
    def rows(name):
        with (folder/(name+'.csv')).open(encoding='utf-8-sig',newline='') as src:
            return list(csv.DictReader(src))
    record=load(folder/'verified.json')
    assert record['all_checks_passed'] and record['shuffled_views_identical']
    assert all(sha(folder/k)==v for k,v in record['output_sha256'].items())
    hist=rows('aoi_board_histograms')
    for b in rows('aoi_bounds'):
        part=b['split']
        eligible=[x for x in hist if x['key']==b['key'] and (part=='total' or x['split']==part)]
        for field,stat in [('lo','required'),('hi','possible')]:
            assert sum(int(x['boards']) for x in eligible if int(x[field])>0)==int(b[stat])
    bad=next(x for x in rows('aoi_operator_repair') if x['split']=='total' and x['operator']=='Bad')
    good=next(x for x in rows('aoi_operator_repair') if x['split']=='total' and x['operator']=='Good')
    assert int(bad['NA'])==0 and int(bad['total'])==1978
    assert int(good['NA'])==int(good['total'])==43323
    a=next(x for x in rows('aoi_recovery') if x['split']=='total')
    assert int(a['row_errors'])==0 and int(a['recovered_boards'])==432
    cov=rows('cylinder_coverage')
    assert sum(int(x['matched']) for x in cov)==132 and sum(int(x['listed']) for x in cov)==151
    pairs={x['positions']:(int(x['required']),int(x['possible'])) for x in rows('cylinder_bounds') if x['scope']=='all'}
    assert pairs['1234']==(107,164) and pairs['1346']==(7,327)
    print('Verified stored board histograms, label recovery and cylinder summary.',flush=True)

def replay(root,full):
    R=root/'revision_02'
    def run(script):
        print('Running',script,flush=True)
        if script=='revision_01/replay.py':
            subprocess.run([sys.executable,'-B',str(root/script)],cwd=root,check=True,
                           env={**os.environ,'PYTHONIOENCODING':'utf-8','PYTHONUTF8':'1'})
            return
        sub=subprocess.run([sys.executable,'-B',str(root/script)],cwd=root,capture_output=True,
                           env={**os.environ,'PYTHONIOENCODING':'utf-8','PYTHONUTF8':'1'})
        if sub.returncode:
            print((sub.stdout+sub.stderr).decode('utf8',errors='replace')[-2500:])
            raise SystemExit(sub.returncode)
    if full:
        run('revision_01/replay.py')
        run('revision_02/cross/cross.py')
        run('revision_02/fields/field_audit.py')
        run('revision_02/method/figures.py')
    for script in ['method/time_extract.py','method/check_rules.py','cross/goal_check.py',
                   'audit/verify_flow.py','audit/verify_capacity.py','demo/build_demo.py']:
        run('revision_02/'+script)
    for key in ['method/criteria_check.json','audit/flow_check.json','audit/occupancy_check.json']:
        assert load(R/key)==load(BASE/'revision_02'/key),key
    assert sha(R/'demo/stator.html')==sha(BASE/'revision_02/demo/stator.html')
    if full:
        check_fields(R/'fields')
        for group in ['cross','fields']:
            for file in (BASE/'revision_02'/group).glob('*.csv'):
                assert file.read_bytes()==(R/group/file.name).read_bytes(),file.name
        for key in ['runs/hinge_summary.csv','runs/retention.csv','runs/greedy.csv',
                    'revision_01/validation/stress.csv',
                    'revision_01/ocel/masks.csv',
                    'revision_01/ocel/change_results.csv']:
            a,b=root/key,BASE/key
            assert a.read_text(encoding='utf8')==b.read_text(encoding='utf8'),key
    print('PASS. Checked 1,012 scenarios, 32,384 observation subsets, 68,190 distinct cell intervals,')
    print('all 3,036 goal-specific minima, 18 common minima and 134,366 two-capacity checks.')

def main():
    if not __debug__:raise SystemExit('Enable assertions and do not pass Python -O.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full',action='store_true',help='Fetch the two public industrial datasets and repeat all experimental stages.')
    parser.add_argument('--verify-only',action='store_true',help='Check the archive manifest only.')
    args=parser.parse_args()
    paths=verified_files()
    if args.verify_only:return
    # Keep the distributed, hashed files unchanged during every replay.
    with tempfile.TemporaryDirectory(prefix='trace-replay-') as tmp:
        root=Path(tmp)/'work'/'study'
        for name in paths:
            (root/name).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(BASE/name,root/name)
        replay(root,args.full)
if __name__=='__main__':main()

