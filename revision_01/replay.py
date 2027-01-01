"""Run a clean copy of the study from this file. No private archive needed."""
from pathlib import Path
import argparse,subprocess,sys,os,json,hashlib,time
R=Path(__file__).resolve().parent
P=R.parent
commands=[
('original',P,'code/pilot.py code/main.py code/hinges.py code/greedy_control.py code/capacity.py review/main_audit.py code/figures.py'),
('transport',R,'review/minimality.py review/required.py code/stress.py review/stress_audit.py'),
('boards',R,'code/fetch.py code/pcb.py batches/verify_field.py batches/bitron.py batches/verify_aoi.py code/board_budget.py'),
('cylinders',R,'ocel/physical.py ocel/independent_check.py ocel/changes.py ocel/audit_windows.py'),
('timing',R,'code/time_control.py'),('plot',R,'code/plots.py code/tables.py')]
if __name__=='__main__':
    opts=argparse.ArgumentParser()
    opts.add_argument('steps',nargs='*',help='original transport boards cylinders timing plot (default all)')
    opts.add_argument('--log',type=Path,help='Write a JSON execution log at this path')
    args=opts.parse_args()
    if set(args.steps)-{v[0] for v in commands}:opts.error('Unknown step')
    history=[]
    for step,cwd,cmds in commands:
        if args.steps and step not in args.steps:continue
        for cmd in cmds.split():
            print(step,cmd,flush=True)
            start=time.perf_counter()
            proc=subprocess.run([sys.executable,'-B',cmd],cwd=cwd,env={**os.environ,'PYTHONIOENCODING':'utf-8'},capture_output=True)
            history.append(dict(step=step,command=cmd,source_sha256=hashlib.sha256((cwd/cmd).read_bytes()).hexdigest(),
                 elapsed_s=round(time.perf_counter()-start,3),exit=proc.returncode))
            if cmd=='code/fetch.py':
                print(proc.stdout.decode('utf8',errors='replace').strip().replace('\r\n','\n'),flush=True)
            if args.log:args.log.write_text(json.dumps(history,indent=2))
            if proc.returncode:
                print(proc.stdout.decode('utf8',errors='replace')[-700:],proc.stderr.decode('utf8',errors='replace')[-1600:])
                sys.exit(proc.returncode)
    print(len(history),'completed')


