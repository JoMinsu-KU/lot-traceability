"""Trace-payload and suspect-source evaluation. No private inputs or simulator needed."""
import argparse,csv,json,hashlib,zlib,struct,math,statistics as st
from collections import Counter,defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import accumulate,combinations
from bisect import bisect_left
from pathlib import Path

RUNS=('nominal','slow','pause','both')
MODES=('order','pieces','edges','all','spaced','greedy','selected','quantities','trusted')
HEAD=struct.Struct('<4sBBHHH')
ORDER=struct.Struct('<HH')
ROW=struct.Struct('<HHH')
def read(f):
    with Path(f).open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
def write(f,rows):
    with Path(f).open('w',encoding='utf8',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def dump(f,d):
    Path(f).write_text(json.dumps(d,indent=2,sort_keys=True)+'\n',encoding='utf8')

def endpoints(orders,cups,cut_lots):
    """Last possible order of each source. All cuts here name the incoming lot."""
    ends=list(accumulate(d for j,d in orders))
    total=list(accumulate(s for i,b,s in cups))
    upper=len(orders)
    last=[upper]*len(cups)
    for i in range(len(cups)-2,-1,-1):
        r=bisect_left(ends,total[i])
        if i+2 in cut_lots or total[i]==ends[r]:
            upper=r+1
        last[i]=upper
    return last
def ranges(orders,cups,cut_lots):
    last=endpoints(orders,cups,cut_lots)
    return {i:tuple(range(b,last[i-1]+1)) for i,b,s in cups}
def packet(policy,orders,cups,extra):
    return b''.join([HEAD.pack(b'LOT1',1,MODES.index(policy),len(orders),len(cups),len(extra)),
        *(ORDER.pack(*x) for x in orders),*(ROW.pack(*x) for x in cups),*(ROW.pack(*x) for x in extra)])
def view(buf):
    magic,ver,tag,m,n,z=HEAD.unpack_from(buf)
    split=HEAD.size+ORDER.size*m
    pos=split+ROW.size*n
    if magic!=b'LOT1' or ver!=1 or pos+z*ROW.size!=len(buf):raise ValueError('Invalid trace packet')
    return MODES[tag],m,n,split,pos
def build(buf):
    policy,m,n,split,pos=view(buf)
    events=ROW.iter_unpack(buf[pos:])
    if policy in ('pieces','edges'):
        ix=defaultdict(set)
        for i,j,v in events:ix[i].add(j)
        return {i:tuple(sorted(ix[i])) for i in range(1,n+1)}
    orders=list(ORDER.iter_unpack(buf[HEAD.size:split]))
    cups=list(ROW.iter_unpack(buf[split:pos]))
    cuts=set(range(2,n+1)) if policy=='trusted' else {i for i,j,v in events if v==0}
    return ranges(orders,cups,cuts)
def direct(buf,source):
    """One alert only; no complete reverse index."""
    policy,m,n,split,pos=view(buf)
    if policy in ('pieces','edges'):
        return tuple(sorted({j for i,j,v in ROW.iter_unpack(buf[pos:]) if i==source}))
    start=ROW.unpack_from(buf,split+ROW.size*(source-1))[1]
    stop=source+1 if policy=='trusted' else next((i for i,j,v in ROW.iter_unpack(buf[pos:]) if i>source and v==0),n+1)
    ends=list(accumulate(d for j,d in ORDER.iter_unpack(buf[HEAD.size:split])))
    total=0;last=m
    for k,b,s in ROW.iter_unpack(buf[split:pos]):
        total+=s
        if k>=source and k<n and (k+1==stop or total in ends):
            last=bisect_left(ends,total)+1;break
    return tuple(range(start,last+1))
def lookup(index,source):return index[source]

def gather(folder,limit=16):
    cups=[(int(x['lot']),int(x['order']),50) for x in read(folder/'cups.csv') if int(x['order'])<=limit]
    pieces=[(int(x['lot']),int(x['order']),int(x['part'])) for x in read(folder/'picks.csv') if int(x['order'])<=limit]
    orders=[(j,71) for j in range(1,limit+1)]
    counts=Counter((i,j) for i,j,v in pieces)
    assert counts=={(int(x['lot']),int(x['order'])):int(x['sheets']) for x in read(folder/'exposures.csv') if int(x['order'])<=limit}
    assert len({v for _,_,v in pieces})==len(pieces)==71*limit
    assert all(i==k and b==min(j for l,j,_ in pieces if l==i) for k,(i,b,s) in enumerate(cups,1))
    assert all(int(z['balance'])==0 and int(z['verified'])==int(int(z['lot'])>1) for z in read(folder/'cups.csv'))
    # Keep emitted certificates for nonterminal orders. Shorter horizons here are sensitivity analyses.
    selected=tuple(int(x['lot']) for x in read(folder/'cups.csv') if int(x['selected']) and int(x['order'])<limit)
    assert selected==tuple(i for i,b,s in cups if i>1 and b<limit and 0<71*b-50*(i-1)<s)
    return orders,cups,pieces,counts,selected

@lru_cache(None)
def masks(m,n,selected):
    k=len(selected);all_cuts=tuple(range(2,n+1))
    spaced=tuple(1+round(Fraction(j*n,k+1)) for j in range(1,k+1))
    greedy=set()
    orders=[(i,71) for i in range(1,m+1)]
    cups=[(i,(i-1)*50//71+1,50) for i in range(1,n+1)]
    for _ in range(k):
        greedy.add(min((x for x in all_cuts if x not in greedy),
            key=lambda x:(sum(endpoints(orders,cups,greedy|{x})),x)))
    return dict(all=all_cuts,spaced=spaced,greedy=tuple(sorted(greedy)),selected=selected,
                quantities=tuple(sorted(set(selected)|{n})))
def policies(folder,limit=16):
    orders,cups,pieces,counts,selected=gather(folder,limit)
    variants=masks(len(orders),len(cups),selected)
    for policy in MODES:
        if policy=='pieces':extra=pieces
        elif policy=='edges':extra=[(i,j,c) for (i,j),c in sorted(counts.items())]
        else:extra=[(i,cups[i-1][1],0) for i in variants.get(policy,())]
        yield policy,packet(policy,orders,cups,extra),[MODES.index(policy),orders,cups,extra]
def combine(idx,query):return set().union(*(idx[i] for i in query))
def run(root,dst):
    dst.mkdir(parents=True,exist_ok=True)
    summaries=[];detail=[];sensitivity=[];settings={};tables={}
    for label in RUNS:
        folder=root/label
        orders,cups,pieces,counts,sel=gather(folder)
        truth={i:{j for k,j in counts if i==k} for i,b,s in cups}
        n=len(cups);m=len(orders);assert (n,m)==(23,16)
        for limit in (4,8,12,16):
            for name,b,fields in policies(folder,limit):
                l=len(fields[2]);idx=build(b)
                assert all(direct(b,k)==idx[k] for k in idx)
                yes={i:{j for j in truth[i] if j<=limit} for i in idx}
                assert all(y<=set(idx[i]) for i,y in yes.items())
                v=dict(run=label,stacks=limit,policy=name,lots=l,optional_rows=len(fields[-1]),bytes=len(b),
                       candidates=sum(map(len,idx.values())),actual=sum(map(len,yes.values())))
                sensitivity.append(v)
                if limit!=16:continue
                if name in ('order','all','selected','quantities','pieces','edges','trusted'):
                    assert v['candidates']==(201 if name=='order' else 38)
                if label=='nominal':tables[name]=idx
                payload=json.dumps(fields,separators=(',',':')).encode()
                count=len(fields[-1])
                assert len(b)==12+4*m+6*n+6*count
                bm=''
                if name in ('selected','all','spaced','greedy','quantities'):
                    flags=sum(1<<(i-2) for i,j,x in fields[-1])
                    bm=len(b)-6*count+len(flags.to_bytes(math.ceil((n-1)/8),'little'))
                for z in [1,2]:
                    nums=[]
                    for subset in combinations(range(1,n+1),z):
                        y=combine(truth,subset);s=combine(idx,subset)
                        assert y<=s
                        nums.append((len(y),len(s)))
                        detail.append(dict(run=label,policy=name,query=' '.join(map(str,subset)),lots=z,
                                actual=len(y),candidates=len(s),extra=len(s-y),missed=len(y-s)))
                    summaries.append(dict(run=label,policy=name,alert_lots=z,queries=len(nums),optional_rows=count,
                        rows=m+n+count,bytes=len(b),bitmap_bytes=bm,zlib_bytes=len(zlib.compress(b,6)),json_bytes=len(payload),
                        actual=sum(x[0] for x in nums),candidates=sum(x[1] for x in nums),max_candidates=max(x[1] for x in nums),
                        missed=0,sha256=hashlib.sha256(b).hexdigest()))
        settings[label]=masks(m,n,sel)
    # Exact, finite comparator: every subset of the same size.
    hist=Counter()
    for subset in combinations(range(2,n+1),len(sel)):
        hist[sum(endpoints(orders,cups,set(subset)))-sum(b-1 for i,b,s in cups)]+=1
    assert sum(hist.values())==math.comb(n-1,len(sel)) and hist[min(hist)]==1 and min(hist)==38
    write(dst/'matched_budget.csv',[dict(candidates=k,subsets=hist[k]) for k in sorted(hist)])
    write(dst/'scope.csv',summaries);write(dst/'query_lists.csv',detail);write(dst/'prefixes.csv',sensitivity)
    dump(dst/'placement.json',dict(settings=settings,exact_uniform_mean=sum(k*v for k,v in hist.items())/sum(hist.values()),
         exact_uniform_total=sum(hist.values()),best=min(hist),ties=hist[min(hist)],worst=max(hist)))
    # Independent nominal-stack recomputation of the executed S10 virtual gauge.
    gauge=read(root/'gauge.csv');exposure=Counter((i,j) for i,j,p in gather(root/'nominal')[2])
    assert len(gauge)==1120
    cases=set();reject=defaultdict(set)
    for g in gauge:
        i,u,j=[int(g[k]) for k in ('lot','increment_um','order')]
        assert (i,u,j) not in cases;cases.add((i,u,j))
        assert int(g['exposed_sheets'])==exposure[i,j]
        um=26390+u*exposure[i,j];bad=int(not 24800<=um<=26500)
        assert (um,bad,1480)==tuple(int(g[k]) for k in ('height_um','outside','gauge_ms'))
        if bad:reject[u].add((i,j))
    assert cases=={(i,u,j) for u in (0,10,30,60) for i in ([0] if not u else range(1,24)) for j in range(1,17)}
    measured=[]
    for name,idx in tables.items():
        pairs={(i,j) for i in idx for j in idx[i]}
        for u in (10,30,60):
            assert reject[u]<=pairs
            measured.append(dict(policy=name,increment_um=u,alerts=23,exposed=len(exposure),listed=len(pairs),
                            height_rejects=len(reject[u]),missed=len(reject[u]-pairs),gauge_ms_per_alert=round(1480*len(pairs)/23,4)))
    write(dst/'gauge_summary.csv',measured)
    for row in summaries[:len(MODES)*2:2]:
        print(*(row[k] for k in ('policy','optional_rows','bytes','zlib_bytes','json_bytes','candidates')))
    print('Uniform',sum(k*v for k,v in hist.items())/sum(hist.values()),'height failures',[len(reject[k]) for k in (10,30,60)])
if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable Python assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path);parser.add_argument('out',type=Path)
    a=parser.parse_args();run(a.data,a.out)
