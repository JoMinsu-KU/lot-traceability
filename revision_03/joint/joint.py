"""Joint timing and capacity sensitivity. Python 3.12, standard library. Run with -B."""
from pathlib import Path
import csv,io,sys,json
from functools import lru_cache
from collections import Counter
from itertools import accumulate
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'revision_02/method'))
import criteria as theory
def read(name):
    with (ROOT/'revision_02/cross'/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def output(name,rows):
    s=io.StringIO(newline='')
    w=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    if '--write' in sys.argv:(HERE/name).write_bytes(s.getvalue().encode())
    else:assert (HERE/name).read_bytes()==s.getvalue().encode(),name
def label(x):return ''.join(str(i+2) for i in range(5) if x>>i&1) or '-'
s=[50]*6;d=[71]*4;goals='PNQ'
truth=json.loads((ROOT/'data/stator_reduced.json').read_bytes())['reference_including_residual']
@lru_cache(None)
def evaluate(r):
    # For each tagged cup, use it preferentially before (for L) or in (for U)
    # the queried order. All non-tagged pieces are interchangeable.
    t=sorted(set(r)|{71,142,213,284})
    slabs=[(a,b-a,50*sum(o<=a for o in r)-a,a//71) for a,b in zip(t,t[1:])]
    p=n=q=True
    for i,start in enumerate(r):
        for j in range(4):
            ends=[]
            for upper in [False,True]:
                stock=used=0
                for a,count,on_hand,prod in slabs:
                    if prod>j:break
                    if a==start:stock+=50
                    take=min(count,stock) if (prod==j)==upper else max(0,count-(on_hand-stock))
                    stock-=take
                    if prod==j:used+=take
                ends.append(used)
            lo,hi=ends;v=truth[i][j]
            assert 0<=lo<=v<=hi,(lo,v,hi,i,j,r,slabs)
            p &= hi==0 or v>0
            n &= lo>0 or v==0
            q &= hi==lo
    return p,n,q
@lru_cache(None)
def mask_options(r):
    fam=theory.families(s,d,r)
    opts=[set() for g in goals]
    for mask in range(32):
        v=tuple(accumulate((max(a,50*i if i and mask>>(i-1)&1 else 0) for i,a in enumerate(r)),max))
        outcome=evaluate(v)
        for k,g in enumerate(goals):
            assert theory.meets(fam[g],mask)==outcome[k],(r,g,mask)
            if outcome[k]:opts[k].add(mask)
    return opts
def minimum(a):
    k=min(x.bit_count() for x in a)
    return k,'|'.join(label(x) for x in sorted(a) if x.bit_count()==k)
if not __debug__:raise SystemExit('Enable assertions')
clock={(x['marker'],int(x['seconds']),int(x['phase'])):tuple(int(x[f'prior{i}']) for i in range(1,7)) for x in read('inputs.csv') if x['marker']!='order'}
assert len(clock)==960
old={(x['marker'],int(x['seconds']),x['goal']):x for x in read('time_summary.csv')}
out=[];changed=Counter()
for m in ['on_bed','arrival']:
    for w in (60,120,300):
        ref=[mask_options(clock[m,w,i]) for i in range(w)]
        for b in [*range(50,101),300]:
            cases=[mask_options(tuple(accumulate((max(t,(j+1)*50-b) for j,t in enumerate(clock[m,w,i])),max))) for i in range(w)]
            for k,g in enumerate(goals):
                for base,z in zip(ref,cases):
                    assert base[k]<=z[k]
                    if b>50:changed[g]+=int(base[k]!=z[k])
                hist=Counter(minimum(z[k])[0] for z in cases)
                fixed,sets=minimum(set.intersection(*(z[k] for z in cases)))
                out.append(dict(marker=m,seconds=w,capacity=b,goal=g,**{f'k{i}':hist[i] for i in range(6)},max_adaptive=max(hist),fixed_k=fixed,fixed_sets=sets))
                if b==300:
                    row=old[m,w,g]
                    assert [hist[i] for i in range(6)]==[int(row[f'k{i}']) for i in range(6)] and fixed==int(row['fixed_k']) and sets==row['fixed_sets']
assert len(out)==936
output('joint_summary.csv',out)
print('49920 combined conditions, 1597440 subsets, 4792320 decisions.',mask_options.cache_info(),evaluate.cache_info(),dict(changed))
