"""Capacity-sensitive receipt times. Endpoints refer to a full order."""
from itertools import accumulate
import numpy as np
from scipy.optimize import linprog
from main import OUT,dump
from pilot import case
from bounds import margins


def rank_events(log,B):
    A=[0,*accumulate(log.sizes)]; D=[0,*accumulate(log.draws)]
    starts=[]
    for i,(c,j) in enumerate(zip(log.sizes,log.opened)):
        h=max(D[j],A[i+1]-B,starts[-1] if starts else 0)
        if h>min(A[i],D[j+1]):
            raise ValueError('no capacity-feasible opening rank')
        starts.append(h)
    D.append(A[-1])
    points=sorted(set(D+starts))
    spans=[]
    for u,v in zip(points,points[1:]):
        j=np.searchsorted(D[1:],u,side='right')
        new=np.array([s if h==u else 0 for h,s in zip(starts,log.sizes)])
        spans.append((int(j),v-u,new))
    return starts,spans


def bounds(log,B):
    ranks,spans=rank_events(log,B)
    lo=np.zeros((len(log.sizes),len(log.draws)+1),dtype=int)
    hi=lo.copy()
    for col in range(lo.shape[1]):
        for maximize,out in [(True,hi),(False,lo)]:
            stock=0; tagged=np.zeros(len(log.sizes),dtype=int)
            for j,d,new in spans:
                if j>col:break
                stock+=new.sum();tagged+=new
                prefer=(j==col)==maximize
                used=np.minimum(d,tagged) if prefer else np.maximum(0,d-(stock-tagged))
                if j==col:out[:,j]+=used
                stock-=d;tagged-=used
    return ranks,lo,hi


def lp_check(log,B,lo,hi):
    ranks,spans=rank_events(log,B)
    n,p=len(log.sizes),len(spans)
    start=np.cumsum([0]+[s[1] for s in spans[:-1]])
    caps=[(0,None) if s>=r else (0,0) for r in ranks for s in start]
    matrix=np.vstack([np.repeat(np.eye(n),p,axis=1),np.tile(np.eye(p),n)])
    rhs=log.sizes+[s[1] for s in spans]
    for i,j in np.ndindex(lo.shape):
        cost=np.zeros((n,p));cost[i,:]=[s[0]==j for s in spans]
        for sign,arr in [(1,lo),(-1,hi)]:
            fit=linprog(sign*cost.ravel(),A_eq=matrix,b_eq=rhs,bounds=caps,method='highs')
            assert fit.success and abs(sign*fit.fun-arr[i,j])<1e-7


if __name__=='__main__':
    log,truth=case();rows=[];cells=[]
    for cap in range(49,101):
        try:
            ranks,lo,hi=bounds(log,cap)
        except ValueError:
            assert cap==49
            rows.append(dict(capacity=cap,feasible=False,possible='',necessary='',width='',ranks=''))
            continue
        assert np.all(lo<=truth) and np.all(truth<=hi)
        if cap==50:assert np.array_equal(lo,truth) and np.array_equal(hi,truth)
        if cap==100:assert all(np.array_equal(x,y) for x,y in zip((lo,hi),margins(log)))
        if cap in (50,51,55,60,75,100):lp_check(log,cap,lo,hi)
        rows.append(dict(capacity=cap,feasible=True,possible=int((hi[:,:-1]>0).sum()),necessary=int((lo[:,:-1]>0).sum()),width=int((hi[:,:-1]-lo[:,:-1]).sum()),ranks=' '.join(map(str,ranks))))
        for i,j in np.ndindex(truth.shape):
            cells.append(dict(capacity=cap,lot=i+1,output=j+1,truth=truth[i,j],lo=lo[i,j],hi=hi[i,j]))
    dump('capacity.csv',rows);dump('capacity_cells.csv',cells)
    print([r for r in rows if r['capacity'] in (49,50,51,55,60,75,100)])

