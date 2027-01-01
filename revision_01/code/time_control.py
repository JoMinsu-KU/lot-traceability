"""Separate identifier loss and loss of timing on the same stator record."""
from pathlib import Path
import csv,json,hashlib
import numpy as np
from math import floor
from scipy.optimize import linprog
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'validation'
SRC=ROOT.parents[2]/'Line_IsaacSim/full_line/schunk_line'
log=json.loads((ROOT.parent/'data/stator_reduced.json').read_bytes())
truth=np.array(log['reference_including_residual'])
s=log['ledger']['sizes']
d=log['ledger']['draws']
A=np.cumsum([0]+s).tolist()
D=np.cumsum([0]+d).tolist()+[A[-1]]
assert sum(d)<sum(s)
bank=OUT/'time_ranks.json'

def extract():
    files={}; picks=[]; batches=[]
    for j in range(len(d)):
        path=SRC/f'core{j+1}.json'
        data=path.read_bytes()
        files[path.name]=hashlib.sha256(data).hexdigest()
        assert files[path.name]==log['source_sha256'][path.name]
        events={x['station']:x for x in json.loads(data)['events']}
        picks.append([float(x['pick']) for x in events[9]['singles']])
        assert len(picks[-1])==d[j] and picks[-1]==sorted(picks[-1])
        for r in events[8]['pours']:
            assert len(r['parts'])==s[len(batches)] and log['ledger']['opened'][len(batches)]==j
            batches.append((j,r))
    all_cases=[]
    for key in ('on_bed','arrival'):
        for width in [0,1,10,30,60,120,300]:
            for phase in range(max(width,1)):
                def bin_of(t):
                    return floor((t+phase)/width) if width else t
                rank=[D[j]+sum(bin_of(t)<bin_of(r[key]) for t in picks[j]) for j,r in batches]
                assert rank==sorted(rank) and all(h<=a for h,a in zip(rank,A))
                if not width:assert rank==A[:-1],rank
                all_cases.append([key,width,phase,rank])
    content={'core_sha256':files,'cases':all_cases}
    if bank.exists(): assert json.loads(bank.read_bytes())==content
    bank.write_text(json.dumps(content,indent=None))
    return content

@lru_cache(None)
def reconstruct(rank):
    start=sorted(set(rank)|set(D))
    dif=np.diff(start)
    u=np.array(start[:-1])
    order=np.searchsorted(D[1:],u,side='right')
    n=len(s);m=len(u)
    mat=np.vstack([np.repeat(np.eye(n),m,axis=1),np.tile(np.eye(m),n)])
    rhs=s+list(dif)
    lim=[(0,None) if x>=h else (0,0) for h in rank for x in u]
    l=np.zeros_like(truth)
    z=np.zeros_like(truth)
    for i,j in np.ndindex(truth.shape):
        cost=np.zeros((n,m))
        cost[i,order==j]=1
        for sign,target in [(1,l),(-1,z)]:
            fit=linprog(sign*cost.ravel(),A_eq=mat,b_eq=rhs,bounds=lim,method='highs')
            assert fit.success and abs(fit.fun-round(fit.fun))<1e-7
            target[i,j]=round(sign*fit.fun)
    assert (l<=truth).all() and (z>=truth).all()
    # Independent unit-pick replay with tag priorities, including the inventory column.
    starts={}
    for i,time in enumerate(rank):starts.setdefault(time,[]).append(i)
    order_by_unit=[k for k,q in enumerate(d+[A[-1]-D[-2]]) for _ in range(q)]
    for i,j in np.ndindex(truth.shape):
        for prefer,expected in [(True,z[i,j]),(False,l[i,j])]:
            stock=tagged=count=0
            for t,k in enumerate(order_by_unit):
                if k>j:break
                for item in starts.get(t,[]):
                    stock+=s[item]
                    if item==i:tagged+=s[item]
                use=tagged>0 and ((prefer==(k==j)) or stock==tagged)
                if k==j:count+=int(use)
                tagged-=int(use)
                stock-=1
            assert count==expected
    return int((z[:,:-1]>0).sum()),int((l[:,:-1]>0).sum()),int((z-l)[:,:-1].sum())

if __name__=='__main__':
    data=extract() if (SRC/'core1.json').is_file() else json.loads(bank.read_bytes())
    assert all(log['source_sha256'][f]==h for f,h in data['core_sha256'].items())
    rows=[]
    for endpoint,width,phase,rank in data['cases']:
        e,n,w=reconstruct(tuple(rank))
        rows.append([endpoint,width,phase,*rank,e,n,w])
    for mode,rank in [('order',[D[j] for j in log['ledger']['opened']]),('interlock',A[:-1])]:
        rows.append([mode,'','',*rank,*reconstruct(tuple(rank))])
    assert rows[-2][-3:]==[16,6,336] and rows[-1][-3:]==[9,9,0]
    with (OUT/'timing.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['marker','seconds','phase',*[f'prior_{i+1}' for i in range(len(s))],'possible','required','width'])
        w.writerows(rows)
    print(len(rows),reconstruct.cache_info())

