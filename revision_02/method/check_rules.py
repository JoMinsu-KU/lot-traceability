"""Enumerate admissible label sequences at each base release vector, then compare all subsets."""
from pathlib import Path
from itertools import accumulate
from collections import Counter,defaultdict
from functools import lru_cache
from bisect import bisect_right
import csv,json,time
from criteria import earliest,families,bounds,minimum,meets,as_cuts
HERE=Path(__file__).resolve().parent
C=HERE.parent/'cross'

def compositions(n):
    if n==0:yield ()
    for i in range(1,n+1):
        for rest in compositions(n-i):yield (i,*rest)

def admissible(A,D,h=()):
    if len(h)==len(A)-1:
        yield h
        return
    a=A[len(h)]
    for t in range(max(h[-1] if h else 0,D[bisect_right(D,a)-1]),a+1):
        yield from admissible(A,D,h+(t,))

def enumerate_labels(s,d,r):
    """Directly enumerate all picks. Every label list inherits exactly its true prefix depletions."""
    n=len(s);A=list(accumulate(s));tally=[0]*(n*len(d))
    cols=[j for j,v in enumerate(d) for _ in range(v)]
    count=0;left=list(s)
    sizes=1<<(n-1)
    L=[[sum(s)+1]*len(tally) for _ in range(sizes)]
    U=[[0]*len(tally) for _ in range(sizes)]
    def visit(p,valid):
        nonlocal count
        if p==len(cols):
            count+=1
            low=L[valid];high=U[valid]
            for k,x in enumerate(tally):
                if low[k]>x:low[k]=x
                if high[k]<x:high[k]=x
            return
        for i in range(n):
            if r[i]>p:break
            if not left[i]:continue
            k=i*len(d)+cols[p]
            left[i]-=1;tally[k]+=1
            allowed=valid
            for h in range(i):
                if p<A[h]:allowed&=~(1<<h)
            visit(p+1,allowed)
            left[i]+=1;tally[k]-=1
    visit(0,sizes-1)
    for h in range(n-1):
        flag=1<<h
        for a in range(sizes):
            if not a&flag:
                L[a]=list(map(min,L[a],L[a|flag]))
                U[a]=list(map(max,U[a],U[a|flag]))
    return [(a,list(zip(l,u))) for a,(l,u) in enumerate(zip(L,U))],count

def case(s,d):
    A=list(accumulate(s,initial=0));D=list(accumulate(d,initial=0))
    truth=[max(0,min(y,v)-max(x,u)) for x,y in zip(A,A[1:]) for u,v in zip(D,D[1:])]
    n=len(s)
    cnt=Counter(ledgers=1)
    @lru_cache(None)
    def oracle(h):return bounds(s,d,h)
    for r in admissible(A,D):
        families0=families(s,d,r)
        allcases,tot=enumerate_labels(s,d,r)
        cnt.update(vectors=1,label_sequences=tot)
        best={g:n for g in 'PNQ'}
        for mask,result in allcases:
            expected=oracle(earliest(s,r,as_cuts(mask,n)))
            assert result==expected,(s,d,r,mask,result,expected)
            P=all(x or not h for x,(l,h) in zip(truth,result))
            N=all(not x or l>0 for x,(l,h) in zip(truth,result))
            Q=all(l==h==x for x,(l,h) in zip(truth,result))
            for g,b in zip('PNQ',[P,N,Q]):
                assert meets(families0[g],mask)==b,(g,s,d,r,mask,families0[g])
                if b:best[g]=min(best[g],mask.bit_count())
            cnt.update(subsets=1,shipped_cells=len(truth),N_without_P=int(N and not P),P_without_N=int(P and not N))
        for g,F in families0.items():
            assert len(minimum(F))==best[g] and meets(F,sum(1<<(v-1) for v in minimum(F)))
    return cnt

def small():
    output=Counter()
    for n in range(1,7):
        for s in compositions(n):
            for d in compositions(n):
                output.update(case(s,d))
                if len(d)>1 and d[-1]<s[-1]:output.update(case(s,d[:-1]))
        print(n,output,flush=True)
    return dict(output)

def read(name):
    with (C/(name+'.csv')).open(newline='') as f:return list(csv.DictReader(f))

def paper():
    data=read('ledger')
    s=[int(i['size']) for i in data]
    d=[sum(int(i['truth'+str(j)]) for i in data) for j in range(1,5)]
    results=read('cases')
    groups=defaultdict(list);ranks=defaultdict(list)
    for z in results:groups[tuple(z[k] for k in ('marker','seconds','phase','capacity'))].append(z)
    for z in read('bounds'):
        if int(z['output'])<=len(d):ranks[int(z['rank_id'])].append((int(z['L']),int(z['U'])))
    fresh=0
    for z in read('ranks'):
        r=[int(z['r'+str(j)]) for j in range(1,7)]
        assert bounds(s,d,r)==ranks[int(z['rank_id'])]
        fresh+=1
    allintervals=defaultdict(list)
    for entry in read('inputs'):
        key=tuple(entry[k] for k in ('marker','seconds','phase','capacity'))
        r=earliest(s,[int(entry['prior'+str(i)]) for i in range(1,7)],capacity=int(entry['capacity']))
        sets=families(s,d,r)
        assert len(groups[key])==32
        for g,F in sets.items():
            for z in groups[key]:
                assert meets(F,int(z['mask']))==bool(int(z[g])),(key,g,z)
            assert len(minimum(F))==min(int(z['k']) for z in groups[key] if int(z[g]))
            if key[0]!='order':allintervals[key[0],key[1],g]+=F
    selected=[]
    for e in read('time_summary'):
        k=(e['marker'],e['seconds'],e['goal'])
        F=allintervals[k]
        best=minimum(F)
        chosen=''.join(str(i+1) for i in best) or '-'
        assert len(best)==int(e['fixed_k']) and chosen in e['fixed_sets'].split('|')
        selected.append(dict(marker=k[0],seconds=k[1],goal=k[2],minimal_example_before=chosen,
                             distinct_intervals_after=sorted(set(F))))
    return dict(all_cases=len(results),conditions=len(groups),tested_goals=len(results)*3,distinct_release_vectors=fresh,
                matched_shipped_cells=fresh*len(s)*len(d),fixed_sets=selected)
if __name__=='__main__':
    report={'small':small(),'stator':paper(),'discrepancies':0}
    (HERE/'criteria_check.json').write_text(json.dumps(report,indent=2))
    print(report['stator']['tested_goals'])

