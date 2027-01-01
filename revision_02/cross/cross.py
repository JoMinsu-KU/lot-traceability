"""R2 pilot reanalysis. See protocol.md for the design fixed before implementation."""
from pathlib import Path
import csv,json,hashlib
from functools import lru_cache
from itertools import accumulate
from fractions import Fraction
from time import perf_counter
from datetime import datetime,timezone
import numpy as np
import scipy
from scipy.optimize import linprog

HERE=Path(__file__).resolve().parent
PROJ=HERE.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
LFILE=PROJ/'data/stator_reduced.json'
TFILE=PROJ/'revision_01/validation/time_ranks.json'
ledger=json.loads(LFILE.read_bytes())
times=json.loads(TFILE.read_bytes())
assert len(times['core_sha256'])==4 and all(ledger['source_sha256'][f]==h for f,h in times['core_sha256'].items())
sizes=ledger['ledger']['sizes']
orders=ledger['ledger']['opened']
draws=ledger['ledger']['draws']
truth=np.array(ledger['reference_including_residual'])
A=list(accumulate(sizes,initial=0))
D=list(accumulate(draws,initial=0))+[A[-1]]
assert len(sizes)==6 and len(draws)==4 and 0<D[-1]-D[-2]<sizes[-1]
assert truth.sum(axis=1).tolist()==sizes
assert truth.sum(axis=0).tolist()==np.diff(D).tolist()
goal_names='PNQ'
choices=list(range(32))
observations=lambda m: ''.join(str(i+2) for i in range(5) if (m>>i)&1) or '-'
def write(name,rows):
    with (HERE/(name+'.csv')).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def earliest(clock,B,mask):
    h=[]
    for i,r in enumerate(clock):
        if i and mask & (1<<(i-1)):r=max(r,A[i])
        u=max(r,A[i+1]-B,h[-1] if h else 0)
        assert D[orders[i]]<=clock[i]<=u<=A[i]<D[orders[i]+1]
        h.append(u)
    return tuple(h)

def unit_priority(h):
    # Each row of each array represents a different tagged-lot experiment.
    n=len(sizes)
    incoming=np.zeros((A[-1],n),dtype=int)
    for i,r in enumerate(h):incoming[r,i]=sizes[i]
    total=np.cumsum(incoming.sum(axis=1))-np.arange(A[-1])
    assert np.all(total>0)
    lower=np.zeros_like(truth)
    upper=np.zeros_like(truth)
    # Rows of the priority matrix are all alternative target columns.
    tags=np.zeros((2,len(D)-1,n),dtype=int)
    pref=np.array([False,True]).reshape(2,1,1)
    target=np.arange(len(D)-1).reshape(1,-1,1)
    for j,(start,stop) in enumerate(zip(D,D[1:])):
        take_first=(target==j)==pref
        for u in range(start,stop):
            tags+=incoming[u]
            used=(tags>0)&(take_first|(tags==total[u]))
            lower[:,j]+=used[0,j]
            upper[:,j]+=used[1,j]
            tags-=used
    assert not tags.any()
    assert np.all((lower<=truth)&(truth<=upper))
    return lower,upper

def lp(h):
    """Separate transportation LP over blocks split by admissions and order ends."""
    points=sorted(set(h)|set(D))
    n=len(sizes)
    nb=len(points)-1
    M=np.vstack([np.repeat(np.eye(n),nb,axis=1),np.tile(np.eye(nb),n)])
    rhs=np.array(sizes+np.diff(points).tolist())
    caps=[(0,None) if t>=u else (0,0) for u in h for t in points[:-1]]
    ans=np.zeros((2,n,len(D)-1),dtype=int)
    for i,j in np.ndindex(truth.shape):
        if h[i]>=D[j+1]:continue
        f=np.zeros((n,nb))
        f[i]=[int(D[j]<=t<D[j+1]) for t in points[:-1]]
        for idx,sign in enumerate([1,-1]):
            fit=linprog(sign*f.ravel(),A_eq=M,b_eq=rhs,bounds=caps,method='highs')
            assert fit.success and abs(fit.fun-round(fit.fun))<1e-8
            ans[idx,i,j]=sign*round(fit.fun)
    return ans

def minima(sets):
    k=min(m.bit_count() for m in sets)
    best=sorted([m for m in sets if m.bit_count()==k],key=observations)
    return k,best,'|'.join(observations(m) for m in best)

def run():
    tick=perf_counter()
    def stamp():return datetime.now(timezone.utc).isoformat()
    first=stamp()
    inputs=[]
    receipt=[]
    valid={}
    for m,w,z,h in times['cases']:
        if w in (60,120,300):inputs.append((m,w,z,300,h))
    capacities=list(range(50,101))+[300]
    for B in capacities:inputs.append(('order',-1,-1,B,[D[j] for j in orders]))
    assert len(inputs)==1012 and len(set(tuple(r[:4]) for r in inputs))==1012
    for key in ('on_bed','arrival'):
        for sec in (60,120,300):
            assert [r[2] for r in inputs if r[0]==key and r[1]==sec]==list(range(sec))
    write('inputs',[dict(marker=m,seconds=w,phase=z,capacity=B,**{f'prior{i+1}':a for i,a in enumerate(h)}) for m,w,z,B,h in inputs])
    write('ledger',[dict(cup=i+1,size=sizes[i],open_order=1+orders[i],**{f'truth{j+1}':int(v) for j,v in enumerate(truth[i])}) for i in range(6)])
    ranked={}
    intervals=[]
    byrank=[]
    def identify(h):
        if h not in ranked:
            rid=ranked[h]=len(ranked)
            lo,hi=unit_priority(h)
            for i,j in np.ndindex(truth.shape):
                intervals.append(dict(rank_id=rid,cup=i+1,output=j+1,actual=int(truth[i,j]),L=int(lo[i,j]),U=int(hi[i,j])))
            possible=int((hi[:,:-1]>0).sum())
            required=int((lo[:,:-1]>0).sum())
            width=int((hi[:,:-1]-lo[:,:-1]).sum())
            assert required<=9<=possible
            scores=dict(possible=possible,required=required,width=width,P=int(possible==9),N=int(required==9),Q=int(width==0))
            byrank.append((scores,lo,hi))
        return ranked[h]
    cases=[];mins=[];cap=[]
    for m,w,z,B,h in inputs:
        base=dict(marker=m,seconds=w,phase=z,capacity=B)
        rows=[]
        for mask in choices:
            rid=identify(earliest(h,B,mask))
            score,L,U=byrank[rid]
            for b in range(5):
                if mask&(1<<b):
                    _,l0,u0=byrank[rows[mask^(1<<b)]['rank_id']]
                    assert np.all((l0<=L)&(U<=u0))
            row=dict(**base,mask=mask,before=observations(mask),k=mask.bit_count(),rank_id=rid,**score)
            cases.append(row)
            rows.append(row)
        assert rows[-1]['Q']==1
        cr=dict(capacity=B,**{a:rows[0][a] for a in ('possible','required','width')})
        for g in goal_names:
            good=[r['mask'] for r in rows if r[g]]
            k,best,sets=minima(good)
            mins.append(dict(**base,goal=g,k=k,sets=sets))
            if m!='order':valid.setdefault((m,w,g),[]).append((set(good),best))
            else:cr[g]=k;cr[g+'_sets']=sets
        if m=='order':cap.append(cr)
    assert len(cases)==32384
    write('cases',cases)
    write('bounds',intervals)
    write('ranks',[dict(rank_id=rid,**{f'r{i+1}':pos for i,pos in enumerate(h)}) for h,rid in ranked.items()])
    write('minima',mins)
    write('capacity_summary',cap)
    known=[(50,9,9,0,0,0,0),(51,16,9,19,3,0,4),(54,16,8,76,3,1,4),(70,16,8,256,3,2,4),(71,16,6,264,3,2,4),(100,16,6,336,3,3,4),(300,16,6,336,3,3,4)]
    for obs in known:
        r=next(i for i in cap if i['capacity']==obs[0])
        assert tuple(r[f] for f in ('capacity','possible','required','width','P','N','Q'))==obs
    assert [(r['possible'],r['required'],r['width']) for r in cases if r['marker']=='order' and r['capacity']==300 and r['before'] in ('25','35')]==[(10,8,64),(10,8,148)]
    t=[];freq=[];fixed=[]
    for (m,w,g),records in valid.items():
        base=dict(marker=m,seconds=w,goal=g)
        k,best,sets=minima(set.intersection(*(a for a,_ in records)))
        ks=[b[0].bit_count() for _,b in records]
        assert len(ks)==w
        sums=[ks.count(i) for i in range(6)]
        t.append(dict(**base,n=w,**{f'k{i}':v for i,v in enumerate(sums)},mean_k=sum(ks)/w,fixed_k=k,fixed_sets=sets))
        for i in range(5):
            shares=[Fraction(sum(int(bool(v&(1<<i))) for v in b),len(b)) for _,b in records]
            freq.append(dict(**base,cup=i+2,always=shares.count(1),ever=w-shares.count(0),fractional=float(sum(shares))))
        for mask in choices:
            fixed.append(dict(**base,mask=mask,before=observations(mask),k=mask.bit_count(),success=sum(mask in a for a,_ in records),n=w))
    write('time_summary',t)
    write('frequency',freq)
    write('fixed',fixed)
    print('Elapsed',round(perf_counter()-tick,2),'ranks',len(ranked),flush=True)
    for i,row in enumerate(t):print(row,flush=True)
    for h,rid in ranked.items():
        lo,hi=lp(h)
        assert np.array_equal(lo,byrank[rid][1]) and np.array_equal(hi,byrank[rid][2]),h
        if rid%250==0:print('LP',rid,round(perf_counter()-tick,2),flush=True)
    audit=dict(start_utc=first,end_utc=stamp(),elapsed_seconds=round(perf_counter()-tick,3),joint=len(cases),clock=960*32,capacity=len(capacities)*32,
               earliest_vectors=len(ranked),checked_intervals=len(intervals),checked_bounds=2*len(intervals),mismatches=0,
               numpy=np.__version__,scipy=scipy.__version__,sha256={p.name:sha(p) for p in [Path(__file__),LFILE,TFILE,HERE/'protocol.md',*sorted(HERE.glob('*.csv'))]})
    print('Verified',audit['checked_bounds'],'bounds')
    (HERE/'execution.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':run()

