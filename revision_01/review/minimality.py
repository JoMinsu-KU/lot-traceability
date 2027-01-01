"""Exact logical checks for the minimal depletion-record sets. Read minimality_plan.md."""
from bisect import bisect_left, bisect_right
from itertools import accumulate
from pathlib import Path
from math import gcd
import argparse
import csv
import hashlib
import json
import platform
import sys
from datetime import datetime,timezone
from time import perf_counter

import numpy as np


HERE = Path(__file__).resolve().parent


def compositions(n):
    for mask in range(1 << (n-1)):
        cuts = [0] + [k for k in range(1,n) if mask & (1 << (k-1))] + [n]
        yield tuple(b-a for a,b in zip(cuts,cuts[1:]))


def classify(sizes,draws):
    """Return predicted forced set (10...0 bit mask) and interval for each extra cell."""
    A,D=list(accumulate(sizes)),list(accumulate(draws))
    starts=[bisect_right(D,rank) for rank in [0]+A[:-1]]
    ends=[min(bisect_left(D,rank),len(D)-1) for rank in A]
    resets=[j for j,rank in enumerate(D) if rank in A]+[len(D)-1]
    latest={}
    extra={}
    for i,(start,end) in enumerate(zip(starts,ends)):
        reset=resets[bisect_left(resets,start)]
        if end<reset:
            latest[end]=i
        for j in range(end+1,reset+1):
            past=bisect_right(A,D[j-1])
            extra[i,j]=(1<<past)-(1<<i)
    return sum(1<<i for i in latest.values()),extra


def mask_positions(mask):
    return [i+1 for i in range(mask.bit_length()) if mask & (1<<i)]


def small_case(sizes,draws):
    """Generate all lot sequences with opening-bin releases. Certify prefixes by enumeration."""
    n,J=len(sizes),len(draws)
    remaining=sum(sizes)-sum(draws)
    columns=draws+((remaining,) if remaining else ())
    A=list(accumulate(sizes))
    product=[j for j,d in enumerate(columns) for _ in range(d)]
    ready=[product[r] for r in [0]+A[:-1]]
    permitted=[tuple(i for i,r in enumerate(ready) if r<=j) for j in product]
    count=[[0]*len(columns) for _ in sizes]
    ref=[[0]*len(columns) for _ in sizes]
    for r,j in enumerate(product):
        ref[bisect_right(A,r)][j]+=1
    exact_cuts,extra=classify(sizes,draws)
    qty_cuts,all_extra=classify(sizes,columns)
    all_masks=1<<(n-1)
    possible=[0]*all_masks
    differs=[False]*all_masks
    levels=[0]*all_masks
    balance=list(sizes)
    end_cut={a-1:i for i,a in enumerate(A[:-1])}

    def encode(i,j):
        return 1<<(len(columns)*i+j)

    def visit(r,largest,valid,present):
        if r==len(product):
            levels[valid]+=1
            possible[valid]|=present
            differs[valid]|=(count!=ref)
            return
        j=product[r]
        for i in permitted[r]:
            if balance[i]==0:
                continue
            balance[i]-=1
            count[i][j]+=1
            latest=max(i,largest)
            boundary=end_cut.get(r)
            certified=1<<boundary if boundary is not None and latest<=boundary else 0
            visit(r+1,latest,valid|certified,present|encode(i,j))
            count[i][j]-=1
            balance[i]+=1

    visit(0,-1,0,0)
    sequences=sum(levels)
    # Each sequence compatible with V certifies every subset of V.
    for i in range(n-1):
        bit=1<<i
        for S in range(all_masks):
            if S&bit==0:
                possible[S]|=possible[S|bit]
                differs[S]|=differs[S|bit]
    actual=sum(encode(i,j) for i in range(n) for j in range(len(columns)) if ref[i][j])
    shipped=sum(encode(i,j) for i in range(n) for j in range(J))
    for S in range(all_masks):
        expected=actual|sum(encode(i,j) for (i,j),interval in all_extra.items() if not S&interval)
        assert possible[S]==expected, (sizes,draws,S,'interval')
        assert (possible[S]&shipped)==((actual&shipped)|sum(encode(i,j) for (i,j),interval in extra.items() if not S&interval))
        assert ((possible[S]&shipped)==(actual&shipped))==((S&exact_cuts)==exact_cuts)
        assert (not differs[S])==((S&qty_cuts)==qty_cuts), (sizes,draws,S,'quantities')
    return {'total':sum(sizes),'sizes':' '.join(map(str,sizes)), 'draws':' '.join(map(str,draws)),
            'residual':remaining,'histories':sequences,'subsets':all_masks,'excess':len(extra),
            'support_k':exact_cuts.bit_count(),'quantity_k':qty_cuts.bit_count()}


def check_designs(assets):
    sys.path.insert(0,str(assets/'code'))
    from bounds import Ledger, margins
    designs=json.loads((assets/'runs/designs.json').read_bytes())
    records=[]
    for case in designs:
        key=case['case']
        s,d=case['sizes'],case['draws']
        left=sum(s)-sum(d)
        log=Ledger(s,case['opened'],d)
        support,extra=classify(s,d)
        quantity,_=classify(s,d+([left] if left else []))
        truth,_=margins(log,range(1,len(s)))
        checks={0,support,quantity}
        for mask in [support,quantity]:
            checks.update(mask^(1<<(i-1)) for i in mask_positions(mask))
        for mask in checks:
            lo,hi=margins(log,mask_positions(mask))
            exact_support=np.array_equal(hi[:,:-1]>0,truth[:,:-1]>0)
            exact_qty=np.array_equal(lo[:,:-1],hi[:,:-1])
            assert exact_support==((mask&support)==support)
            assert exact_qty==((mask&quantity)==quantity)
            assert int((hi[:,:-1]>0).sum()-(truth[:,:-1]>0).sum())==sum(not mask&v for v in extra.values())
        records.append(dict(case=key,lots=len(s),products=len(d),residual=left,support_k=support.bit_count(),
                            quantity_k=quantity.bit_count(),eligible=len(s)-1,
                            support_positions=' '.join(map(str,mask_positions(support))),
                            quantity_positions=' '.join(map(str,mask_positions(quantity))),
                            checks=len(checks)))
    return records


def table(rows,name):
    with (HERE/name).open('w',newline='',encoding='utf8') as f:
        out=csv.DictWriter(f,fieldnames=rows[0])
        out.writeheader()
        out.writerows(rows)


def execute(assets):
    started=datetime.now(timezone.utc).isoformat()
    tick=perf_counter()
    cases=[]
    for n in range(1,8):
        for supply in compositions(n):
            for demands in compositions(n):
                cases.append(small_case(supply,demands))
                if len(demands)>1 and demands[-1]<supply[-1]:
                    cases.append(small_case(supply,demands[:-1]))
    table(cases,'minimality_enumeration.csv')
    grids=[]
    for c,q in [(c,q) for c in range(9,39) for q in range(9,39)]+[(50,71)]:
        m,n=c//gcd(c,q),q//gcd(c,q)
        forced,_=classify([c]*n,[q]*m)
        assert forced.bit_count()==min(m-1,n-1)
        grids.append(dict(c=c,q=q,m=m,n=n,required=forced.bit_count()))
    table(grids,'minimality_periods.csv')
    designs=check_designs(assets)
    table(designs,'minimality_designs.csv')
    results={'status':'passed','started_utc':started,'finished_utc':datetime.now(timezone.utc).isoformat(),
             'elapsed_s':perf_counter()-tick,'python':platform.python_version(),'numpy':np.__version__,
             'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             'plan_sha256':hashlib.sha256((HERE/'minimality_plan.md').read_bytes()).hexdigest(),
             'ledgers':len(cases),'with_remainder':sum(bool(r['residual']) for r in cases),
             'ledger_subset_tests':sum(r['subsets'] for r in cases),
             'label_histories_including_notional_sink':sum(r['histories'] for r in cases),
             'more_cuts_for_counts':sum(r['support_k']<r['quantity_k'] for r in cases),
             'grid_checks':len(grids),'original_schedules':len(designs),
             'original_masks':sum(r['checks'] for r in designs),'mismatches':0}
    (HERE/'minimality_summary.json').write_text(json.dumps(results,indent=2),encoding='utf8')
    print(results)
    print(designs[:2])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--assets',type=Path,default=HERE.parents[1],help='Root containing original code/bounds.py and runs/designs.json')
    execute(parser.parse_args().assets.resolve())

