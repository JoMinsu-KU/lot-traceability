"""Independent exact extrema and cut policy audit. Python 3.10+. No project imports."""
from pathlib import Path
from itertools import accumulate
from collections import Counter,defaultdict,deque
from math import isclose
import csv,json,hashlib
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
CROSS=HERE.parent/'cross'
LEDGER=BASE/'data/stator_reduced.json'
CLOCK=BASE/'revision_01/validation/time_ranks.json'
GOALS='PNQ'
H=range(32)


def read(name):
    with (CROSS/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)


def scenario(row):
    return row['marker'],int(row['seconds']),int(row['phase']),int(row['capacity'])


def groups(row):
    return row['marker'],int(row['seconds']),row['goal']


def original_or_export():
    # Read the independent source files when available. In a standalone R2 package,
    # verify from R2 scenario input rows and the common ledger.
    records=list(read('ledger'))
    sizes=[int(x['size']) for x in records]
    ref=[[int(row[f'truth{j}']) for j in range(1,6)] for row in records]
    draws=list(map(sum,zip(*ref)))[:-1]
    orders=[int(x['open_order'])-1 for x in records]
    assert (sizes,draws,orders)==([50]*6,[71]*4,[0,0,1,2,2,3])
    source={}
    for r in read('inputs'):
        key=scenario(r)
        assert key not in source
        source[key]=tuple(int(r[f'prior{i}']) for i in range(1,7))
    assert len(source)==1012
    expected={(k,w,p,300) for k in ['on_bed','arrival'] for w in [60,120,300] for p in range(w)}
    expected|={('order',-1,-1,c) for c in [*range(50,101),300]}
    assert set(source)==expected
    if LEDGER.exists() and CLOCK.exists():
        study=json.loads(LEDGER.read_bytes())
        assert study['ledger']==dict(sizes=sizes,draws=draws,opened=orders)
        assert study['reference_including_residual']==ref
        clock=json.loads(CLOCK.read_bytes())
        assert all(study['source_sha256'][k]==v for k,v in clock['core_sha256'].items())
        raw={(m,s,p,300):tuple(v) for m,s,p,v in clock['cases'] if s in (60,120,300)}
        raw.update({('order',-1,-1,c):tuple(sum(draws[:j]) for j in orders) for c in [*range(50,101),300]})
        assert raw==source
    return sizes,draws,ref,source


def simulate(open_bins,cap,mask):
    # Unit-clock earliest release, with zero tests on the pre-admission count.
    stock=0
    k=0
    openings=[]
    for t in range(sum(draws)):
        while k<len(sizes):
            if t<open_bins[k] or stock+sizes[k]>cap or (k and stock and mask>>(k-1)&1):
                break
            openings.append(t)
            stock+=sizes[k]
            k+=1
        assert stock>0
        stock-=1
    assert k==len(sizes) and stock==16
    return tuple(openings)


def detour(neighbors,residual,origin,dest,limit):
    """Integer maximum flow along alternative paths, capped by the queried arc."""
    if limit==0:return 0
    graph=[r.copy() for r in residual]
    graph[origin][dest]=graph[dest][origin]=0
    sent=0
    while sent<limit:
        pred=[-1]*len(graph)
        pred[origin]=origin
        q=deque([origin])
        while q and pred[dest]<0:
            a=q.popleft()
            for b in neighbors[a]:
                if pred[b]<0 and graph[a][b]:
                    pred[b]=a
                    if b==dest:
                        break
                    q.append(b)
        if pred[dest]<0:break
        bound=limit-sent
        b=dest
        while b!=origin:
            a=pred[b]
            bound=min(bound,graph[a][b])
            b=a
        b=dest
        while b!=origin:
            a=pred[b]
            graph[a][b]-=bound
            graph[b][a]+=bound
            b=a
        sent+=bound
    return sent


def network(r):
    # Fixed net balances. Every cup node supplies s_i, every time segment
    # consumes its length. Each intermediate node has balance zero.
    A=list(accumulate(sizes,initial=0))
    D=list(accumulate(draws,initial=0))+[A[-1]]
    points=sorted(set(A+D+list(r)))
    n=len(sizes)
    m=len(D)-1
    ix=lambda i,j:n+i*m+j
    start=n+n*m
    nn=start+len(points)-1
    graph=[[0]*nn for _ in range(nn)]
    nbr=[[] for _ in range(nn)]
    req=[*sizes]+[0]*(n*m)+[a-b for a,b in zip(points,points[1:])]
    def arc(a,b,capacity,used):
        assert 0<=used<=capacity and b not in nbr[a]
        graph[a][b]=capacity-used
        graph[b][a]=used
        nbr[a].append(b)
        nbr[b].append(a)
        req[a]-=used
        req[b]+=used
    for i in range(n):
        for j in range(m):
            arc(i,ix(i,j),sizes[i],ref[i][j])
    for k,(a,b) in enumerate(zip(points,points[1:])):
        j=next(j for j in range(m) if D[j+1]>=b)
        for i,time in enumerate(r):
            if time<=a:
                arc(ix(i,j),start+k,b-a,(b-a) if A[i]<=a<A[i+1] else 0)
    assert not any(req)
    bounds={}
    p=nreq=width=0
    for i in range(n):
        for j in range(m):
            # Increase along arc i->h by routing a compensating h->i residual flow.
            # Reverse the roles to decrease that arc. The difference of any two
            # feasible flows is a circulation, so maximum detours are exact.
            h=ix(i,j)
            y=ref[i][j]
            lo=y-detour(nbr,graph,i,h,y)
            hi=y+detour(nbr,graph,h,i,sizes[i]-y)
            bounds[i+1,j+1]=y,lo,hi
            assert 0<=lo<=y<=hi<=sizes[i]
            if j<len(draws):
                p+=int(hi>0)
                nreq+=int(lo>0)
                width+=hi-lo
    return bounds,(p,nreq,width,int(p==9),int(nreq==9),int(width==0))


def label(mask):
    return ''.join(str(k+2) for k in range(5) if mask>>k&1) or '-'


def best(feasible):
    k=min(x.bit_count() for x in feasible)
    return k,{x for x in feasible if x.bit_count()==k}


def parsed(row,field='sets'):
    options=row[field].split('|')
    result={sum(1<<(int(i)-2) for i in v if i!='-') for v in options}
    assert len(result)==len(options)
    return result


def audit():
    ranks={}
    for r in read('ranks'):
        key=int(r['rank_id'])
        assert key not in ranks
        ranks[key]=tuple(int(r[f'r{i+1}']) for i in range(6))
    assert len(ranks)==len(set(ranks.values()))
    cache={}
    tests={}
    for row in read('cases'):
        key=scenario(row)
        b=key[-1]
        h=int(row['mask'])
        assert h in H and row['before']==label(h) and int(row['k'])==h.bit_count()
        r=simulate(inputs[key],b,h)
        assert ranks[int(row['rank_id'])]==r
        if r not in cache:
            cache[r]=network(r)
        assert cache[r][1]==tuple(int(row[f]) for f in ('possible','required','width','P','N','Q'))
        assert (key,h) not in tests
        tests[key,h]=cache[r][1]
    assert set(tests)=={(key,h) for key in inputs for h in H}
    assert len(cache)==len(ranks)
    cells=set()
    for row in read('bounds'):
        r=ranks[int(row['rank_id'])]
        i,j=int(row['cup']),int(row['output'])
        assert (r,i,j) not in cells
        cells.add((r,i,j))
        assert cache[r][0][i,j]==tuple(int(row[f]) for f in ('actual','L','U'))
    assert len(cells)==len(cache)*30
    # Tables of all successful masks and tied minima.
    feasible={(key,g):{h for h in H if tests[key,h][3+j]} for key in inputs for j,g in enumerate(GOALS)}
    chosen={z:best(opts) for z,opts in feasible.items()}
    compared=set()
    for row in read('minima'):
        z=scenario(row),row['goal']
        assert z not in compared
        assert chosen[z]==(int(row['k']),parsed(row))
        compared.add(z)
    assert set(chosen)==compared
    clock=defaultdict(list)
    for key,g in chosen:
        if key[0]!='order':
            clock[key[0],key[1],g].append((key,g))
    cap_count=0
    for row in read('capacity_summary'):
        key='order',-1,-1,int(row['capacity'])
        for g in GOALS:
            assert chosen[key,g]==(int(row[g]),parsed(row,g+'_sets'))
        assert tests[key,0][:3]==tuple(int(row[i]) for i in ['possible','required','width'])
        cap_count+=1
    assert cap_count==52
    checked=set()
    for row in read('time_summary'):
        grp=groups(row)
        assert grp not in checked
        checked.add(grp)
        sub=clock[grp]
        n=len(sub)
        assert int(row['n'])==n
        hist=Counter(chosen[z][0] for z in sub)
        assert all(int(row[f'k{k}'])==hist[k] for k in range(6))
        assert isclose(float(row['mean_k']),sum(v*k for k,v in hist.items())/n)
        fixed=best(set.intersection(*(feasible[z] for z in sub)))
        assert fixed==(int(row['fixed_k']),parsed(row,'fixed_sets'))
    assert checked==set(clock)
    checked=set()
    for row in read('fixed'):
        grp=groups(row)
        h=int(row['mask'])
        sub=clock[grp]
        assert (grp,h) not in checked
        checked.add((grp,h))
        assert int(row['success'])==sum(h in feasible[z] for z in sub)
    assert len(checked)==len(clock)*32
    checked=set()
    for row in read('frequency'):
        grp=groups(row)
        h=1<<(int(row['cup'])-2)
        assert (grp,h) not in checked
        checked.add((grp,h))
        share=[sum(bool(x&h) for x in chosen[z][1])/len(chosen[z][1]) for z in clock[grp]]
        assert sum(x==1 for x in share)==int(row['always'])
        assert sum(x>0 for x in share)==int(row['ever'])
        assert isclose(sum(share),float(row['fractional']))
    assert len(checked)==len(clock)*5
    rows={B:tests[('order',-1,-1,B),0][:3]+tuple(chosen[('order',-1,-1,B),g][0] for g in GOALS)
          for B in (50,51,54,70,71,100,300)}
    assert list(rows.values())==[(9,9,0,0,0,0),(16,9,19,3,0,4),(16,8,76,3,1,4),(16,8,256,3,2,4),
                                 (16,6,264,3,2,4),(16,6,336,3,3,4),(16,6,336,3,3,4)]
    result=dict(scenarios=len(inputs),mask_evaluations=len(tests),distinct_ranks=len(cache),
                checked_cells_including_inventory=len(cells),lower_upper_checks=2*len(cells),
                complete_minimum_sets_compared=len(chosen),all_phase_minimum_sets=len(clock),
                fixed_mask_coverage_rows=len(clock)*32,cup_frequency_rows=len(checked),
                timing_phase_groups_per_goal=6,reviewer_capacity_columns=['P_links','N_links','width','kP','kN','kQ'],
                reviewer_capacity_summary=rows,mismatches=0)
    result['sha256']={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in
        [Path(__file__),*(CROSS/(s+'.csv') for s in
        ['inputs','ledger','ranks','cases','bounds','minima','capacity_summary','time_summary','fixed','frequency'])]}
    (HERE/'flow_check.json').write_text(json.dumps(result,indent=2)+'\n')
    print({k:v for k,v in result.items() if k!='sha256'})


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable Python assertions.')
    sizes,draws,ref,inputs=original_or_export()
    audit()

