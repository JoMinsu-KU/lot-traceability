"""R2 Proposition 3 verification by full unbounded event trees classified by peak occupancy."""
from pathlib import Path
from itertools import accumulate, combinations
from collections import Counter
import csv, json, hashlib
HERE = Path(__file__).resolve().parent


def compositions(t):
    for size in range(t):
        for bars in combinations(range(1,t),size):
            yield tuple(b-a for a,b in zip((0,)+bars,bars+(t,)))


def verify(s,d):
    n=len(s)
    M=1<<(n-1)
    J=len(d)
    t=sum(s)
    b0=max(s)
    bmax=max(b0+1,t)
    picks=[j for j,q in enumerate(d) for _ in range(q)]
    assigned=[picks[r] for r in accumulate((0,)+s[:-1])]
    hits=[[0]*M for _ in range(bmax+1)]
    tray=[0]*n
    histories=0

    def step(r,k,amount,mask,peak,links):
        nonlocal histories
        if r==len(picks):
            if k==n:
                histories+=1
                hits[peak][mask]|=links
            return
        col=picks[r]
        if k<n:
            if assigned[k]<col:
                return
            if assigned[k]==col:
                tray[k]=s[k]
                observed=(1<<(k-1)) if not amount and k else 0
                step(r,k+1,amount+s[k],mask|observed,max(peak,amount+s[k]),links)
                tray[k]=0
        for i in range(k):
            if tray[i]:
                tray[i]-=1
                step(r+1,k,amount-1,mask,peak,links|(1<<(i*J+col)))
                tray[i]+=1

    step(0,0,0,0,0,0)
    comparable=0
    tests=0
    for cap in range(b0,bmax+1):
        row=hits[cap]
        for i in range(n-1):
            bit=1<<i
            for key in range(M):
                if key&bit:
                    row[key^bit]|=row[key]
        if cap>b0:
            for key in range(M):
                row[key]|=hits[cap-1][key]
    for cap in range(b0,bmax+1):
        forced=sum(1<<(k-1) for k in range(1,n) if s[k]==cap)
        for mask in range(M):
            opened=hits[cap][mask]
            unlimited=hits[bmax][mask|forced]
            assert opened and opened==unlimited,(s,d,cap,mask,opened,unlimited)
            tests+=1
            if cap<=b0+1:
                comparable+=1
    return Counter(ledgers=1,with_residual=int(sum(d)<t),histories=histories,
                   masks=M,two_capacities=comparable,capacities_extended=tests,
                   physical_range=bmax==t and tests or tests-M)


def main():
    groups=[]
    totals=Counter()
    for total in range(1,8):
        group=Counter()
        parts=list(compositions(total))
        for s in parts:
            for d in parts:
                group.update(verify(s,d))
                if len(d)>1 and d[-1]<s[-1]:
                    group.update(verify(s,d[:-1]))
        totals.update(group)
        if total==6:
            assert totals['two_capacities']==22392
        groups.append(dict(pieces=total,**group))
    assert totals['ledgers']==7279
    assert totals['histories']==1336395
    assert totals['masks']==67183
    assert totals['two_capacities']==134366
    with (HERE/'occupancy_by_total.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=groups[0].keys())
        w.writeheader()
        w.writerows(groups)
    info=dict(**totals,mismatches=0,
              source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (HERE/'occupancy_check.json').write_text(json.dumps(info,indent=2)+'\n')
    print(info)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable Python assertions.')
    main()

