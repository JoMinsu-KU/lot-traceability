"""Independent recomputation with cumulative ranks and an interval-coverage DP."""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import datetime, timezone
from fractions import Fraction
from hashlib import sha256
from itertools import accumulate
from math import gcd, isclose
from pathlib import Path
from statistics import median
import csv
import json
import time
import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'validation'


def read(name):
    with (DATA/name).open(newline='') as stream:
        return list(csv.DictReader(stream))


def write(name, rows):
    with (HERE/name).open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


class Geometry:
    def __init__(self,s,d):
        self.s,self.d=s,d
        self.A=list(accumulate(s))
        self.D=list(accumulate(d))
        self.n=len(s)
        self.b=[bisect_right(self.D,x) for x in [0]+self.A[:-1]]
        self.e=[min(len(d)-1,bisect_left(self.D,x)) for x in self.A]
        self.zeros=[x for x in self.A if x in self.D]
        self.t=[]
        self.prior=[0]
        for i,j in enumerate(self.e):
            segment=bisect_left(self.zeros,self.A[i])
            limit=self.zeros[segment] if segment<len(self.zeros) else self.D[-1]
            self.t.append(bisect_left(self.D,limit))
            self.prior.append(self.A.index(self.zeros[segment-1])+1 if segment else 0)
        self.truth={(i,j) for i in range(self.n) for j in range(self.b[i],self.e[i]+1)}
        self.free=sum(last-first+1 for last,first in zip(self.t,self.b))

    def possible(self,cuts):
        boundaries=sorted(set(cuts)|{self.n})
        return {(i,j) for i in range(self.n)
                for j in range(self.b[i],min(self.t[i],self.e[boundaries[bisect_right(boundaries,i)]-1])+1)}

    def gain(self,previous,k):
        return (k-max(previous,self.prior[k]))*(self.t[k-1]-self.e[k-1])

    def best(self,budget):
        # Gain from successive certificates equals the number of newly covered intervals.
        opt={0:0}
        costs={0:self.free}
        for level in range(1,budget+1):
            opt={k:max(v+self.gain(a,k) for a,v in opt.items() if a<k)
                 for k in range(level,self.n)}
            costs[level]=self.free-max(opt.values())
        return costs

    def greedy(self,budget):
        # Independently group all extra links by their admissible certificate interval.
        intervals=defaultdict(int)
        for i in range(self.n):
            for j in range(self.e[i]+1,self.t[i]+1):
                endpoint=bisect_right(self.A,self.D[j-1])
                intervals[i+1,endpoint]+=1
        selected=set()
        paths={}
        for step in range(1,budget+1):
            delta=[0]*(self.n+1)
            for (a,b),weight in intervals.items():
                delta[a]+=weight
                delta[b+1]-=weight
            coverage=list(accumulate(delta))
            chosen=max((i for i in range(1,self.n) if i not in selected),key=coverage.__getitem__)
            selected.add(chosen)
            intervals={pair:w for pair,w in intervals.items() if not pair[0]<=chosen<=pair[1]}
            paths[step]=set(selected)
        return paths

    def volume(self,k):
        chosen=set()
        for idx in range(1,k+1):
            target=Fraction(self.A[-1]*idx,k+1)
            point=min((abs(target-v),i+1) for i,v in enumerate(self.A[:-1]) if i+1 not in chosen)
            chosen.add(point[1])
        return chosen


def rotate(g,i,j,cap,certificates):
    series=[lot for lot,size in enumerate(g.s) for _ in range(size)]
    start=g.A[i]-1
    arrival=g.D[j-1]
    series.insert(arrival,series.pop(start))
    assert series[arrival]==i
    next_lot=0
    inventory=[0]*g.n
    # A one-piece tagged cup and its successor may both open before the same draw.
    admissions=[r-int(start<r<=arrival) for r in [0,*g.A[:-1]]]
    for pick,source in enumerate(series[:g.D[-1]]):
        while next_lot<g.n and admissions[next_lot]==pick:
            assert g.b[next_lot]==bisect_right(g.D,pick)
            if next_lot in certificates:
                assert sum(inventory)==0
            inventory[next_lot]+=g.s[next_lot]
            assert sum(inventory)<=cap
            next_lot+=1
        assert inventory[source]>0
        inventory[source]-=1
    assert next_lot==g.n


def ordered_compositions(total):
    for mask in range(1<<(total-1)):
        cuts=[0,*[bit+1 for bit in range(total-1) if (mask>>bit)&1],total]
        yield [b-a for a,b in zip(cuts,cuts[1:])]


def check_bounds():
    data=read('bounded_checks.csv')
    cursor=iter(data)
    tested=rotations=0
    for total in range(1,7):
        for s in ordered_compositions(total):
            for full in ordered_compositions(total):
                variants=[full]
                if len(full)>1 and full[-1]<s[-1]:
                    variants.append(full[:-1])
                for d in variants:
                    g=Geometry(s,d)
                    for B in (max(s),max(s)+1):
                        forced={k for k in range(1,len(s)) if s[k]==B}
                        for mask in range(1<<(len(s)-1)):
                            selected={k for k in range(1,len(s)) if (mask>>(k-1))&1}
                            possible=g.possible(selected|forced)
                            for i,j in possible-g.truth:
                                rotate(g,i,j,B,selected)
                                rotations+=1
                            row=next(cursor)
                            actual=[int(row[k]) for k in ['pieces','issued','lots','capacity','cut_mask','possible']]
                            assert actual==[total,sum(d),len(s),B,mask,len(possible)]
                            tested+=1
    assert tested==len(data)
    grid=read('one_extra.csv')
    assert {(int(row['c']),int(row['q'])) for row in grid}=={(a,b) for a in range(9,39) for b in range(9,39)}|{(50,71)}
    for row in grid:
        c,q=int(row['c']),int(row['q'])
        m,n=c//gcd(c,q),q//gcd(c,q)
        assert int(row['links'])==(m*n+m+n-1)//2 and int(row['actual'])==m+n-1
    return dict(bounds_rows=tested,extra_link_witnesses=rotations,grid_rows=len(grid))


def check_stress():
    designs=json.loads((DATA/'schedules.json').read_text())
    rows=read('stress.csv')
    indexed={(int(r['seed']),int(r['pct'])):r for r in rows}
    regimes={'baseline':(18,70,25,80),'similar':(45,55,45,55),
             'large':(64,96,12,32),'small':(12,32,64,96)}
    expected={1700000+100000*r+n*100+p for r in range(4) for n in (12,30,60) for p in range(40)}
    assert len(designs)==len(expected)==480
    assert {case['seed'] for case in designs}==expected
    assert len(rows)==len(indexed)==960
    result=[]
    for case in designs:
        s,d,seed,regime=(case[k] for k in ('s','d','seed','regime'))
        lo,hi,a,b=regimes[regime]
        n=len(s)
        assert 0<=seed-1700000-100000*list(regimes).index(regime)-n*100<40
        rng=np.random.default_rng(seed)
        assert s==rng.integers(lo,hi+1,n).tolist()
        assert sum(s)==sum(d)
        sizes=rng.integers(a,b+1,len(d)).tolist()
        assert sizes[:-1]==d[:-1] and 0<d[-1]<=sizes[-1]
        g=Geometry(s,d)
        quota={p:max(2,round(Fraction((n-1)*p,100))) for p in (10,25)}
        best=g.best(max(quota.values()))
        greedy=g.greedy(max(quota.values()))
        for pct,k in quota.items():
            row=indexed[seed,pct]
            assert row['regime']==regime and int(row['k'])==k and int(row['n'])==n
            optimal=set(map(int,row['optimal_cuts'].split()))
            positions={'none':set(),'all_cuts':set(range(1,n)),'best':optimal,'greedy':greedy[k],
                       'even':{round(Fraction(u*n,k+1)) for u in range(1,k+1)},'volume':g.volume(k)}
            n_missing=0
            for rule,cuts in positions.items():
                if rule not in ('none','all_cuts'):
                    assert len(cuts)==k and min(cuts)>0 and max(cuts)<n
                cells=g.possible(cuts)
                assert len(cells)==int(row[rule]),(seed,rule,len(cells),row[rule])
                n_missing+=len(g.truth-cells)
            assert n_missing==int(row['miss'])==0
            assert int(row['actual'])==len(g.truth)==int(row['all_cuts'])
            assert int(row['minimum'])==len({a for a,t in zip(g.e,g.t) if t>a})
            assert int(row['best'])==best[k]
            if g.free>len(g.truth):
                fraction=(g.free-best[k])/(g.free-len(g.truth))
                assert isclose(float(row['saved_fraction']),fraction,abs_tol=1e-13)
            else:
                assert not row['saved_fraction']
                fraction=None
            result.append(dict(regime=regime,n=n,seed=seed,pct=pct,k=k,effective_pct=100*k/(n-1),
                               actual=len(g.truth),initial_excess=g.free-len(g.truth),
                               residual_excess=best[k]-len(g.truth),fraction=fraction,miss=n_missing,
                               **{f'{rule}_gap':int(row[rule])-best[k] for rule in ['greedy','even','volume']}))
    write('stress_audit_rows.csv',result)
    stats=[]
    for pct in (10,25):
        for name in ['all',*regimes]:
            data=[r for r in result if r['pct']==pct and (name=='all' or r['regime']==name)]
            for rule in ('greedy','even','volume'):
                differences=[r[f'{rule}_gap'] for r in data]
                per_lot=[r[f'{rule}_gap']/r['n'] for r in data]
                fractions=[r['fraction'] for r in data if r['fraction'] is not None]
                assert min(differences)>=0
                stats.append(dict(target_pct=pct,regime=name,comparator=rule,n=len(data),
                                  improved=sum(v>0 for v in differences),ties=differences.count(0),
                                  median_gap=median(differences),min_gap=min(differences),max_gap=max(differences),
                                  median_per_lot=median(per_lot),min_per_lot=min(per_lot),max_per_lot=max(per_lot),
                                  saved_n=len(fractions),saved_med=median(fractions),saved_min=min(fractions),
                                  saved_max=max(fractions)))
    write('stress_audit_by_budget.csv',stats)
    print([row for row in stats if row['regime']=='all'])
    return dict(schedules=len(designs),budget_rows=len(rows),sets_verified=len(rows)*6,
                independently_counted_misses=sum(r['miss'] for r in result))


if __name__=='__main__':
    tick=time.perf_counter()
    status={'started_utc':datetime.now(timezone.utc).isoformat()}
    status.update(check_bounds())
    status.update(check_stress())
    files=[DATA/f for f in ['bounded_checks.csv','one_extra.csv','stress.csv','schedules.json']]
    status['sha256']={f.name:sha256(f.read_bytes()).hexdigest() for f in [*files,Path(__file__),HERE/'stress_audit_plan.md']}
    status['duration_seconds']=time.perf_counter()-tick
    status['finished_utc']=datetime.now(timezone.utc).isoformat()
    (HERE/'stress_audit.json').write_text(json.dumps(status,indent=2))
    print(status)

