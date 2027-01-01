"""Fixed design sweep and fixed-budget retention of verified empty records."""
from itertools import accumulate, combinations
from math import gcd
from pathlib import Path
import csv, json, time
import numpy as np
from bounds import Ledger, margins

OUT = Path(__file__).resolve().parents[1]/'runs'
OUT.mkdir(exist_ok=True)


def dump(name,rows):
    with (OUT/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def ordered(sizes, draws):
    a=np.cumsum([0,*sizes])
    d=np.cumsum([0,*draws])
    bins=np.searchsorted(d[1:],a[:-1],side='right')
    if max(bins)>=len(draws):
        raise ValueError("a supply was never opened")
    truth=np.maximum(0,np.minimum(a[1:,None],d[None,1:])-np.maximum(a[:-1,None],d[None,:-1]))
    return Ledger(sizes,bins.tolist(),draws),truth


def sweep():
    rows=[]
    for c,q in [(c,q) for c in range(9,39) for q in range(9,39)]+[(50,71)]:
        g=gcd(c,q)
        m,n=c//g,q//g
        log,truth=ordered([c]*n,[q]*m)
        lo,hi=margins(log)
        possible=int((hi[:,:-1]>0).sum()); actual=int((truth>0).sum())
        assert actual==m+n-1 and possible==(m*n+m+n-1)//2
        assert np.all(lo[:,:-1]<=truth) and np.all(truth<=hi[:,:-1])
        rows.append(dict(cup=c,product=q,gcd=g,lots=n,orders=m,actual=actual,possible=possible,excess=possible-actual))
    dump('periods.csv',rows)


def segment_costs(log):
    """Count possible shipped incidences for each contiguous range of lots."""
    n=len(log.sizes)
    supply=np.cumsum([0,*log.sizes])
    d=np.cumsum([0,*log.draws])
    cost=np.zeros((n+1,n+1),dtype=int)
    groups=np.array(log.opened)
    sizes=np.array(log.sizes)
    for a in range(n):
        for b in range(a+1,n+1):
            arrivals=np.bincount(groups[a:b],weights=sizes[a:b],minlength=len(log.draws)).astype(int)
            newlots=np.bincount(groups[a:b],minlength=len(log.draws))
            draws=np.maximum(0,np.minimum(d[1:],supply[b])-np.maximum(d[:-1],supply[a]))
            stock=active=0
            for qty,count,demand in zip(arrivals,newlots,draws):
                active+=count
                stock+=qty-demand
                if demand>0:
                    cost[a,b]+=active
                assert stock>=0
                if stock==0:
                    active=0
    return cost


def cost_at(table,cuts):
    points=[0,*cuts,len(table)-1]
    return int(sum(table[i,j] for i,j in zip(points,points[1:])))


def best_paths(table):
    n=len(table)-1
    dp=np.full((n+1,n+1),10**9,dtype=int)
    pred=np.zeros_like(dp)
    dp[0,0]=0
    for k in range(1,n+1):
        for b in range(k,n+1):
            options=dp[k-1,k-1:b]+table[k-1:b,b]
            a=k-1+int(options.argmin())
            dp[k,b]=dp[k-1,a]+table[a,b];pred[k,b]=a
    paths={}
    for k in range(n):
        j=n;cuts=[]
        for h in range(k+1,1,-1):
            j=int(pred[h,j]);cuts.append(j)
        paths[k]=(int(dp[k+1,n]),sorted(cuts))
    return paths


def experiment(key,log,truth,seed):
    table=segment_costs(log)
    paths=best_paths(table)
    n=len(log.sizes)
    rows=[]; samples=[]
    for k in sorted({i for i in [0,1,2,4,8,n-1] if i<n}):
        best,cuts=paths[k]
        equi=np.rint(np.arange(1,k+1)*n/(k+1)).astype(int).tolist()
        assert len(set(equi))==k
        equal=cost_at(table,equi)
        rng=np.random.default_rng(np.random.SeedSequence([seed,k]))
        random=[]
        for rep in range(128):
            picks=sorted(rng.choice(np.arange(1,n),k,replace=False).tolist())
            val=cost_at(table,picks)
            random.append(val)
            samples.append(dict(case=key,k=k,rep=rep,cuts=' '.join(map(str,picks)),possible=val))
        lo,hi=margins(log,cuts)
        assert best==int((hi[:,:-1]>0).sum()) and best<=min(equal,min(random))
        assert np.all(lo[:,:-1]<=truth) and np.all(truth<=hi[:,:-1])
        if k==n-1:
            assert np.array_equal(lo[:,:-1],truth) and np.array_equal(hi[:,:-1],truth)
        if n<=7:
            assert best==min(cost_at(table,list(s)) for s in combinations(range(1,n),k))
        rows.append(dict(case=key,lots=n,orders=len(log.draws),actual=int((truth>0).sum()),all_pairs=truth.size,k=k,optimal=best,even=equal,random_mean=np.mean(random),random_min=min(random),random_max=max(random),cuts=' '.join(map(str,cuts))))
    return rows,samples


def retention():
    cases=[('archive',[50]*6,[71]*4,1),('50x71',[50]*71,[71]*50,2)]
    for seed in range(1101,1125):
        rng=np.random.default_rng(seed)
        sizes=rng.integers(18,71,30).tolist()
        left=sum(sizes);draws=[]
        while True:
            d=int(rng.integers(25,81))
            if d>left:
                if left>=sizes[-1]:
                    draws.append(left)
                break
            draws.append(d);left-=d
        cases.append((str(seed),sizes,draws,seed))
    ledger=[];rows=[];samples=[]
    for key,s,d,seed in cases:
        log,truth=ordered(s,d)
        ledger.append(dict(case=key,**vars(log)))
        vals,rand=experiment(key,log,truth,seed)
        rows.extend(vals);samples.extend(rand)
    (OUT/'designs.json').write_text(json.dumps(ledger))
    dump('retention.csv',rows)
    dump('random_controls.csv',samples)


if __name__=='__main__':
    started=time.perf_counter()
    sweep();retention()
    print('periods and retention finished',round(time.perf_counter()-started,3),'seconds')

