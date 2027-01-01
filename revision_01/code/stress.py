"""Fixed schedule stress tests and independent capacity enumeration."""
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
from bisect import bisect_right
from itertools import accumulate
from math import gcd
import json
import numpy as np
import pandas as pd
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parent/'code'))
sys.path.insert(0,str(ROOT/'review'))
from minimality import compositions, classify, mask_positions
from main import ordered, best_paths, segment_costs, cost_at
from bounds import margins, Ledger
from greedy_control import greedy_paths
from capacity import bounds
OUT=ROOT/'validation'
OUT.mkdir(exist_ok=True)

def reach(s,d,B,cuts):
    """Union of cells reached by any unit pick and interleaved whole-cup admission."""
    j_of=[j for j,x in enumerate(d) for _ in range(x)]
    opened=[j_of[x] for x in [0,*accumulate(s[:-1])]]
    @lru_cache(None)
    def step(t,lot,tray):
        if t==len(j_of):
            return 0 if lot==len(s) else -1
        j=j_of[t]
        active=sum(tray)
        result=-1
        if lot<len(s) and opened[lot]<j: return -1
        if (lot<len(s) and opened[lot]==j and active+s[lot]<=B and
            (lot not in cuts or not active)):
            result=step(t,lot+1,tray+(s[lot],))
        for i,left in enumerate(tray):
            if left:
                v=step(t+1,lot,tray[:i]+(left-1,)+tray[i+1:])
                if v>=0: result=max(0,result)|v|(1<<(i*len(d)+j))
        return result
    return step(0,0,())

def capacity_tests():
    tests=[]
    for t in range(1,7):
        for s in compositions(t):
            for full in compositions(t):
                for d in [full]+([full[:-1]] if len(full)>1 and full[-1]<s[-1] else []):
                    log,truth=ordered(list(s),list(d))
                    for B in [max(s),max(s)+1]:
                        mandatory={i for i in range(1,len(s)) if s[i]==B}
                        for mask in range(1<<(len(s)-1)):
                            selected=set(mask_positions(mask))
                            support=reach(s,d,B,selected)
                            _,hi=margins(log,selected|mandatory)
                            predicted=sum(1<<i for i,v in enumerate(hi[:,:-1].ravel()) if v)
                            assert support==predicted,(s,d,B,mask)
                            tests.append([t,sum(d),len(s),B,mask,support.bit_count()])
    pd.DataFrame(tests,columns=['pieces','issued','lots','capacity','cut_mask','possible']).to_csv(OUT/'bounded_checks.csv',index=False)
    grid=[]
    for c,q in [(i,j) for i in range(9,39) for j in range(9,39)]+[(50,71)]:
        m,n=c//gcd(c,q),q//gcd(c,q)
        log,ref=ordered([c]*n,[q]*m)
        _,_,one=bounds(log,c+1);_,free=margins(log)
        assert np.array_equal(one>0,free>0)
        grid.append(dict(c=c,q=q,links=int((one>0).sum()),actual=int((ref>0).sum())))
    pd.DataFrame(grid).to_csv(OUT/'one_extra.csv',index=False)
    print('exhaustive capacity',len(tests),'grid',len(grid),flush=True)

def volume(s,k):
    A=np.cumsum(s)
    choices=set(range(1,len(s)))
    cuts=[]
    for t in range(1,k+1):
        best=min(choices,key=lambda i:(abs(A[i-1]*(k+1)-t*A[-1]),i))
        choices.remove(best);cuts.append(best)
    return sorted(cuts)

def stress():
    rows=[];cases=[]
    regimes={'baseline':(18,70,25,80),'similar':(45,55,45,55),
             'large':(64,96,12,32),'small':(12,32,64,96)}
    for r,(reg,(a,b,x,y)) in enumerate(regimes.items()):
        for n in (12,30,60):
            for rep in range(40):
                seed=1700000+r*100000+n*100+rep
                rng=np.random.default_rng(seed)
                s=rng.integers(a,b+1,n).tolist()
                d=[];left=sum(s)
                while left:
                    issued=min(left,int(rng.integers(x,y+1)))
                    d.append(issued);left-=issued
                log,actual=ordered(s,d);truth=int((actual>0).sum())
                paths=segment_costs(log);opt=best_paths(paths);empty=int(paths[0,n])
                required,extra=classify(s,d)
                assert empty-truth==len(extra) and cost_at(paths,mask_positions(required))==truth
                cases.append(dict(seed=seed,regime=reg,s=s,d=d))
                ks=[max(2,round((n-1)*rho)) for rho in [.1,.25]]
                greedy=greedy_paths(paths,ks)
                for pct,k in zip([10,25],ks):
                    best,cuts=opt[k]
                    rank_cuts=np.rint(np.arange(1,k+1)*n/(k+1)).astype(int).tolist()
                    volume_cuts=volume(s,k)
                    by_rank=cost_at(paths,rank_cuts)
                    by_volume=cost_at(paths,volume_cuts)
                    score=greedy[k][0]
                    assert best<=min(score,by_volume,by_rank)
                    # Predict the remaining edges by interval exclusion independently.
                    mask=sum(1<<(i-1) for i in cuts)
                    assert best==truth+sum(not mask&v for v in extra.values())
                    audit={}
                    for label,chosen,pred in [('dp',cuts,best),('greedy',greedy[k][1],score),
                                              ('rank',rank_cuts,by_rank),('volume',volume_cuts,by_volume)]:
                        _,hi=margins(log,chosen)
                        assert (hi[:,:-1]>0).sum()==pred
                        audit[label+'_miss']=int(((actual>0)&(hi[:,:-1]==0)).sum())
                        assert not audit[label+'_miss']
                        if label!='dp': audit[label+'_cuts']=' '.join(map(str,chosen))
                    rows.append(dict(regime=reg,n=n,seed=seed,pct=pct,k=k,actual=truth,none=empty,
                        all_cuts=int(opt[n-1][0]),minimum=required.bit_count(),best=best,greedy=score,
                        even=by_rank,volume=by_volume,optimal_cuts=' '.join(map(str,cuts)),
                        saved_fraction=(empty-best)/(empty-truth) if empty>truth else None,
                        miss=audit['dp_miss'],**audit))
    pd.DataFrame(rows).to_csv(OUT/'stress.csv',index=False)
    (OUT/'schedules.json').write_text(json.dumps(cases))
    print('stress',len(rows),flush=True)

def pilot():
    raw=json.loads((ROOT.parent/'data/stator_reduced.json').read_text())
    log=Ledger(**raw['ledger']);ref=np.array(raw['reference_including_residual'])
    rows=[]
    for mask in range(32):
        cuts=mask_positions(mask)
        lo,hi=margins(log,cuts)
        assert np.all(lo<=ref) and np.all(hi>=ref)
        rows.append(dict(cuts=' '.join(map(str,cuts)),possible=int((hi[:,:-1]>0).sum()),
                    required=int((lo[:,:-1]>0).sum()),ambiguous=int((hi[:,:-1]!=lo[:,:-1]).sum()),
                    total_width=int((hi[:,:-1]-lo[:,:-1]).sum())))
    pd.DataFrame(rows).to_csv(OUT/'pilot_ablation.csv',index=False)

if __name__=='__main__':
    pilot();capacity_tests();stress()



