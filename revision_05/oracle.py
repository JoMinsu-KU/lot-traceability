"""Independent integer-flow audit of order-only traceability (standard library).

Usage: python -B oracle.py DATA_ROOT OUT_DIR
Each retained event is recorded BEFORE the indicated incoming cup. The solver
uses receipt orders, marginal counts and retained cuts. It sees neither the
withdrawal identities nor exact timestamps. The true picks are used for scoring.
"""
import argparse
from bisect import bisect_right
from collections import Counter, deque
import csv
import hashlib
import json
from pathlib import Path

N, J, SUPPLY, DEMAND = 23, 16, 50, 71
SHIPPED = J * DEMAND
TOTAL = N * SUPPLY
LOTS = range(1, N+1)
ORDERS = range(1, J+1)
CELLS = [(i,j) for i in LOTS for j in range(1,J+2)]
RUNS = ('nominal','slow','pause','both')


def read(path):
    with path.open('r',encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def save(path, rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def flow(graph, s, t, limit, exclude=None):
    """Edmonds-Karp on integer residual capacities. Return amount and residual."""
    g=[node.copy() for node in graph]
    if exclude is not None:
        i,j=exclude
        g[i][j]=g[j][i]=0
    value=0
    while value<limit:
        prev={s:None}
        q=deque([s])
        while q and t not in prev:
            u=q.popleft()
            for v,c in g[u].items():
                if c and v not in prev:
                    prev[v]=u
                    q.append(v)
        if t not in prev:
            break
        x=limit-value
        v=t
        while v!=s:
            u=prev[v]
            x=min(x,g[u][v])
            v=u
        v=t
        while v!=s:
            u=prev[v]
            g[u][v]-=x
            g[v][u]=g[v].get(u,0)+x
            v=u
        value+=x
    return value,g


def flow_bounds(opening, before):
    # The first h receipts cannot cross a retained depletion at 50*h picks.
    # Splitting an order there makes at most one piece of it reachable from
    # each cup. The last demand node represents the 14 unissued sheets.
    cuts=sorted(t-1 for t in before)
    edges=sorted({0,TOTAL,*[j*DEMAND for j in ORDERS],*[h*SUPPLY for h in cuts]})
    atoms=list(zip(edges,edges[1:]))
    target=N+len(atoms)+1
    g=[{} for _ in range(target+1)]
    arcs={}
    for i in LOTS:
        g[0][i]=SUPPLY
    for v,(a,b) in enumerate(atoms,N+1):
        order=a//DEMAND+1
        g[v][target]=b-a
        for i in LOTS:
            if opening[i]>order:
                continue
            if any((i<=h)!=(b<=h*SUPPLY) for h in cuts):
                continue
            assert (i,order) not in arcs
            arcs[i,order]=v
            g[i][v]=min(SUPPLY,b-a)
    amount,residual=flow(g,0,target,TOTAL)
    assert amount==TOTAL, ('infeasible', before)
    # Starting with any feasible allocation, increasing i->v by x is
    # equivalent to routing x from v back to i without using this edge.
    # Decreasing it uses the reverse circulation. All capacities are integral.
    bounds={cell:(0,0) for cell in CELLS}
    for (i,j),v in arcs.items():
        used=residual[v].get(i,0)
        spare=residual[i][v]
        down=flow(residual,i,v,used,(i,v))[0] if used else 0
        up=flow(residual,v,i,spare,(i,v))[0] if spare else 0
        bounds[i,j]=(used-down,used+up)
    return bounds


def prefix_bounds(opening, before):
    # A separate calculation over unit withdrawals. At t, the shortage
    # of all other supplies forces an issue of at least that many tagged
    # units by t. A retained cut delays this and all subsequent receipts.
    earliest={}
    barrier=0
    for i in LOTS:
        if i in before:
            barrier=(i-1)*SUPPLY
        earliest[i]=max(barrier,(opening[i]-1)*DEMAND)
    starts=sorted(earliest.values())
    available=[SUPPLY*bisect_right(starts,t-1) for t in range(TOTAL+1)]
    bounds={}
    for i,start in earliest.items():
        need=[max(0,t-available[t]+(SUPPLY if t>start else 0)) for t in range(TOTAL+1)]
        forced=0
        for j in range(1,J+2):
            a=(j-1)*DEMAND
            b=min(j*DEMAND,TOTAL)
            peak=max(need[a+1:b+1])
            lower=max(0,peak-min(SUPPLY,max(0,a-start)))
            upper=min(SUPPLY-forced,max(0,b-max(a,start)))
            bounds[i,j]=(lower,upper)
            forced=max(forced,peak)
    return bounds


def candidate_pairs(opening, before):
    # Direct interval test. No internal order boundary is an exact multiple
    # of 50 in this design. For a given lot the first later cut ends exposure.
    return {(i,j) for i in LOTS for j in ORDERS if opening[i]<=j and
            not any(i<k and (k-1)*SUPPLY<=(j-1)*DEMAND for k in before)}


def audit(data, dest):
    # For each internal order boundary take the last cup boundary strictly
    # before it, and store the identifier of the *next* cup.
    assert all(j*DEMAND%SUPPLY for j in range(1,J))
    required=frozenset(j*DEMAND//SUPPLY+1 for j in range(1,J))
    assert len(required)==15 and N not in required
    scenarios=[('none',frozenset()),('all',frozenset(range(2,N+1))),
               ('selected',required)]
    scenarios.extend((f'drop_B{k:02d}',required-{k}) for k in sorted(required))
    scenarios.append(('selected_plus_last',required|{N}))
    summary=[]
    detail=[]
    hashes={}
    designs=set()
    for run in RUNS:
        for fname in ('cups.csv','picks.csv'):
            path=data/run/fname
            hashes[run+'/'+fname]=hashlib.sha256(path.read_bytes()).hexdigest()
        cups=read(data/run/'cups.csv')
        picks=read(data/run/'picks.csv')
        assert [int(x['lot']) for x in cups]==list(LOTS)
        assert [int(x['rank']) for x in picks]==list(range(1,SHIPPED+1))
        assert len({x['part'] for x in picks})==SHIPPED
        opening={int(x['lot']):int(x['order']) for x in cups}
        designs.add(tuple(opening[i] for i in LOTS))
        assert opening=={i:1+(i-1)*SUPPLY//DEMAND for i in LOTS}
        assert {int(x['lot']) for x in cups if int(x['selected'])}==required
        assert all(int(x['balance'])==0 and int(x['verified'])==int(i>1)
                   for i,x in enumerate(cups,1))
        assert all(int(x['order'])==rank//DEMAND+1 and int(x['lot'])==rank//SUPPLY+1
                   for rank,x in enumerate(picks))
        assert all(float(a['time_s'])<float(b['time_s']) for a,b in zip(picks,picks[1:]))
        assert all(float(c['release_s'])<=float(c['arrival_s'])<=float(picks[k*SUPPLY]['time_s'])
                   for k,c in enumerate(cups))
        actual=Counter((int(x['lot']),int(x['order'])) for x in picks)
        assert all(1<=i<=N and 1<=j<=J for i,j in actual)
        assert all(sum(actual[i,j] for i in LOTS)==DEMAND for j in ORDERS)
        truth=set(actual)
        received=data/run/'exposures.csv'
        if received.exists():
            logged=read(received)
            assert len(logged)==len(truth)
            assert {(int(x['lot']),int(x['order'])):int(x['sheets']) for x in logged}==actual
            hashes[run+'/exposures.csv']=hashlib.sha256(received.read_bytes()).hexdigest()
        for i in LOTS:
            actual[i,J+1]=SUPPLY-sum(actual[i,j] for j in ORDERS)
            assert actual[i,J+1]>=0
        assert sum(actual[i,J+1] for i in LOTS)==TOTAL-SHIPPED
        for name,before in scenarios:
            via_flow=flow_bounds(opening,before)
            via_prefix=prefix_bounds(opening,before)
            for (i,j),(lo,hi) in via_flow.items():
                assert (lo,hi)==via_prefix[i,j],(run,name,i,j,lo,hi,via_prefix[i,j])
                assert 0<=lo<=actual[i,j]<=hi<=SUPPLY,(run,name,i,j,lo,hi,actual[i,j])
                detail.append(dict(run=run,scenario=name,lot=i,order=j if j<=J else 'inventory',
                                   actual=actual[i,j],lower=lo,upper=hi))
            hi_set={(i,j) for (i,j),(lo,hi) in via_flow.items() if j<=J and hi>0}
            lo_set={(i,j) for (i,j),(lo,hi) in via_flow.items() if j<=J and lo>0}
            assert hi_set==candidate_pairs(opening,before)
            assert lo_set<=truth<=hi_set
            width=sum(hi-lo for (i,j),(lo,hi) in via_flow.items() if j<=J)
            left=sum(hi-lo for (i,j),(lo,hi) in via_flow.items() if j==J+1)
            P,N_goal,Q=(hi_set==truth),(lo_set==truth),(width==0)
            if name.startswith('drop_'):
                assert not P
            if name in ('all','selected_plus_last'):
                assert P and N_goal and Q and left==0
            if name=='selected':
                assert P
            summary.append(dict(run=run,scenario=name,records=len(before),
                                before_lots=' '.join(map(str,sorted(before))),
                                actual=len(truth),possible=len(hi_set),required=len(lo_set),
                                extra=len(hi_set-truth),missed=len(truth-hi_set),
                                shipped_width=width,inventory_width=left,P=int(P),
                                N=int(N_goal),Q=int(Q)))
    dest.mkdir(parents=True,exist_ok=True)
    save(dest/'oracle_cases.csv',summary)
    save(dest/'oracle_bounds.csv',detail)
    stats=dict(runs=len(RUNS),patterns_per_run=len(scenarios),cases=len(summary),
               primary_patterns_per_run=len(scenarios)-1,
               unique_order_designs=len(designs),
               cells=len(detail),shipped_cells=len(summary)*N*J,
               inventory_cells=len(summary)*N,endpoints=2*len(detail),
               pair_decisions=len(summary)*N*J,dropped_cut_failures_of_P=len(RUNS)*len(required),
               mismatches=0,missed=sum(x['missed'] for x in summary),
               source_sha256=hashes)
    (dest/'oracle_summary.json').write_text(json.dumps(stats,indent=2)+'\n',encoding='utf8')
    print('PASS:',len(summary),'run-pattern pairs,',len(detail),'cells,',2*len(detail),
          'flow endpoints. The four runs share an order design.')
    for row in summary[:len(scenarios)]:
        if not row['scenario'].startswith('drop_'):
            print(row['scenario'],*(f"{k}={row[k]}" for k in ('possible','required','shipped_width','P','N','Q')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Use Python with assertions enabled')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    audit(args.data,args.output)
