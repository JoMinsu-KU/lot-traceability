"""Benchmark fresh alert answers and summarize all archived randomized blocks."""
from pathlib import Path
import argparse,gc,random,math,statistics,platform,time,sys,hashlib,json
from collections import defaultdict
from alerts import MODES,RUNS,policies,build,lookup,direct,read,write,dump
REPS=dict(build_query=5,direct=5,indexed=512)
def bench(root,dest):
    dest.mkdir(parents=True,exist_ok=False)
    blocks=[]
    rng=random.Random(711023)
    # The marker, identifier and sorted-tuple return type are identical across timing tests.
    for label in RUNS:
        packets={name:b for name,b,_ in policies(root/label)}
        indexes={k:build(v) for k,v in packets.items()}
        assert all(direct(packets[k],i)==indexes[k][i] for k in packets for i in range(1,24))
        for block in range(-3,25):
            alerts=list(range(1,24));rng.shuffle(alerts)
            trials=[(name,task) for name in MODES for task in REPS];rng.shuffle(trials)
            for position,(name,task) in enumerate(trials):
                payload=packets[name];index=indexes[name]
                sequence=alerts*REPS[task]
                result=None
                gc.disable()
                try:
                    if task=='build_query':
                        t=time.perf_counter_ns()
                        for i in sequence:result=lookup(build(payload),i)
                        ns=time.perf_counter_ns()-t
                    elif task=='direct':
                        t=time.perf_counter_ns()
                        for i in sequence:result=direct(payload,i)
                        ns=time.perf_counter_ns()-t
                    else:
                        t=time.perf_counter_ns()
                        for i in sequence:result=lookup(index,i)
                        ns=time.perf_counter_ns()-t
                finally:gc.enable()
                assert result==index[sequence[-1]] and ns>0
                if block>=0:
                    blocks.append(dict(run=label,block=block,position=position,policy=name,mode=task,
                            calls=len(sequence),wall_ns=ns))
    write(dest/'timing_blocks.csv',blocks)
    dump(dest/'host.json',dict(python=platform.python_version(),system=platform.system(),release=platform.release(),
        arch=platform.machine(),cpu=platform.processor(),clock=vars(time.get_clock_info('perf_counter')),
        random_seed=711023,measured=25,warmup=3,per_block_repeats=REPS,
        sha256={n:hashlib.sha256((Path(__file__).parent/n).read_bytes()).hexdigest() for n in ['latency.py','alerts.py']}))
def stats(records,out):
    data=read(records/'timing_blocks.csv')
    info=json.loads((records/'host.json').read_bytes())
    assert info['sha256']=={n:hashlib.sha256((Path(__file__).parent/n).read_bytes()).hexdigest() for n in ['latency.py','alerts.py']}
    groups=defaultdict(dict)
    for row in data:
        k=(row['policy'],row['mode']);block=(row['run'],int(row['block']))
        assert block not in groups[k] and int(row['calls'])==23*REPS[row['mode']]
        groups[k][block]=int(row['wall_ns'])/int(row['calls'])/1000
    result=[]
    assert len(data)==4*25*len(MODES)*len(REPS)
    for name in MODES:
        for task in REPS:
            a=groups[name,task];t=groups['selected',task]
            assert a.keys()==t.keys()=={(r,b) for r in RUNS for b in range(25)}
            times=sorted(a.values());med=statistics.median(times)
            gains=[100*(1-t[b]/a[b]) for b in a]
            result.append(dict(policy=name,mode=task,blocks=len(a),median_us=round(med,7),
                p95_us=round(times[math.ceil(len(times)*.95)-1],7),ratio_of_medians_pct=round(100*(1-statistics.median(t.values())/med),4),
                paired_median_pct=round(statistics.median(gains),4),selected_faster_blocks=sum(g>0 for g in gains)))
    out.mkdir(parents=True,exist_ok=True)
    write(out/'latency_summary.csv',result)
    print('Verified',len(data),'timing blocks and',sum(int(r['calls']) for r in data),'queries.')
if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable Python assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--measure',type=Path,help='New external directory for an optional local benchmark')
    args=parser.parse_args()
    if args.measure:bench(args.data,args.measure)
    stats(args.measure or args.data/'timing',args.output)
