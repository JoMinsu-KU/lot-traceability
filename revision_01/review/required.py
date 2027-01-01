"""Direct event-tree check of required links in ordered-depletion bins.
Run with python required.py. The small cases import no research code.
"""
import csv, hashlib, json, platform, sys, time
from bisect import bisect_right
from datetime import datetime, timezone
from itertools import accumulate
from pathlib import Path

HERE=Path(__file__).resolve().parent
ASSETS=HERE.parents[1]


def compositions(total):
    if not total:
        yield ()
        return
    for head in range(total,0,-1):
        for tail in compositions(total-head):
            yield (head,*tail)


def numbers(values):
    return ' '.join(map(str,values))


def positions(mask):
    return [k+1 for k in range(mask.bit_length()) if mask>>k&1]


def bit(k):
    return 1<<(k-1)


class Forecast:
    def __init__(self,s,d):
        self.n=n=len(s)
        self.J=J=len(d)
        self.A=A=[0,*accumulate(s)]
        self.D=D=[0,*accumulate(d)]
        self.R=A[-1]-D[-1]
        assert 0<=self.R<s[-1]
        self.opened=[bisect_right(D,t)-1 for t in A[:-1]]
        # Intersection length of the cup and product ranks in the reference.
        self.ref=[max(0,min(A[i+1],D[j+1])-max(A[i],D[j])) for i in range(n) for j in range(J)]
        self.H=0
        for j in range(1,J):
            h=bisect_right(A,D[j])-1
            if D[j-1]<A[h]<D[j]:
                self.H|=bit(h)
        self.l=l=bisect_right(A,D[-2])
        self.w={i:A[i]-max(A[i-1],D[-2]) for i in range(l,n+1)}
        assert self.w[n]>self.R
        self.b=max((i for i,q in self.w.items() if q<=self.R),default=None)
        self.alternatives=range(self.b,n) if self.b else ()
        self.any_cut=sum(bit(i) for i in self.alternatives)
        self.quantity_cut=bit(n-1) if self.R and l<n else 0
        self.all=(1<<(n-1))-1
        self.support_min=self.H.bit_count()
        self.needed_min=self.support_min+bool(self.b)
        self.quantity_min=self.support_min+bool(self.quantity_cut)
        self.multiplicity=max(1,len(self.alternatives))

    def verify(self,mask,low,high):
        ref=self.ref
        assert all(x<=y<=z for x,y,z in zip(low,ref,high))
        P=all(not q or y for q,y in zip(high,ref))
        N=all(not y or q for q,y in zip(low,ref))
        Q=low==high
        assert P==(mask&self.H==self.H)
        assert N==(P and (not self.any_cut or bool(mask&self.any_cut)))
        assert Q==(P and (not self.quantity_cut or bool(mask&self.quantity_cut)))
        if P:
            a=max(self.l,mask.bit_length()+1)
            total=sum(self.w[i] for i in range(a,self.n+1))
            lo,hi=ref[:],ref[:]
            for i in range(a,self.n+1):
                lo[i*self.J-1]=max(0,self.w[i]-self.R)
                hi[i*self.J-1]=min(self.w[i],total-self.R)
            assert low==lo and high==hi
            assert N==all(self.w[i]>self.R for i in range(a,self.n+1))
            assert Q==(self.R==0 or a==self.n)
        return P,N,Q

    def fields(self):
        return dict(residual=self.R,first_final_lot=self.l,available=numbers(self.w.values()),
                    support_min=self.support_min,necessary_min=self.needed_min,quantity_min=self.quantity_min,
                    necessary_choices=self.multiplicity,support_cuts=numbers(positions(self.H)),
                    add_any_for_N=numbers(self.alternatives),add_for_Q=numbers(positions(self.quantity_cut)))


def small(s,d):
    f=Forecast(s,d)
    n,J=f.n,f.J
    # Independently generate product labels and ordered reference cup labels, one per physical pick.
    terms=[j for j,q in enumerate(d) for _ in range(q)]
    reforder=[i for i,q in enumerate(s) for _ in range(q)][:len(terms)]
    admits=[terms[reforder.index(i)] for i in range(n)]
    assert admits==f.opened
    stock=[0]*n
    current=[0]*(n*J)
    least=[None]*(f.all+1)
    most=[None]*(f.all+1)
    leaves=0

    def walk(t,next_cup,mask,inventory):
        nonlocal leaves
        if t==len(terms):
            if next_cup==n:
                assert inventory==f.R
                leaves+=1
                if least[mask] is None:
                    least[mask],most[mask]=current[:],current[:]
                else:
                    lo,hi=least[mask],most[mask]
                    for v,u in enumerate(current):
                        if u<lo[v]:
                            lo[v]=u
                        if u>hi[v]:
                            hi[v]=u
            return
        item=terms[t]
        if next_cup<n:
            if admits[next_cup]<item:
                return
            if admits[next_cup]==item:
                k=next_cup
                stock[k]=s[k]
                observed=bit(k) if k and inventory==0 else 0
                walk(t,k+1,mask|observed,inventory+s[k])
                stock[k]=0
        for i in range(next_cup):
            if stock[i]:
                cell=i*J+item
                current[cell]+=1
                stock[i]-=1
                walk(t+1,next_cup,mask,inventory-1)
                stock[i]+=1
                current[cell]-=1
    walk(0,0,0,0)
    assert least[-1]==most[-1]==f.ref
    # A history with observed empty boundaries E is allowed whenever S is a subset of E.
    for i in range(n-1):
        unit=1<<i
        for S in range(f.all+1):
            if S&unit or least[S|unit] is None:
                continue
            if least[S] is None:
                least[S]=least[S|unit][:]
                most[S]=most[S|unit][:]
            else:
                least[S]=list(map(min,least[S],least[S|unit]))
                most[S]=list(map(max,most[S],most[S|unit]))
    passing=[[],[],[]]
    for S in range(f.all+1):
        try:
            verdicts=f.verify(S,least[S],most[S])
        except AssertionError as err:
            raise AssertionError((s,d,S,least[S],most[S],f.fields())) from err
        for idx,ok in enumerate(verdicts):
            if ok:
                passing[idx].append(S)
    p,l,q=passing
    smallest=[]
    for cases in passing:
        k=min(x.bit_count() for x in cases)
        smallest.append({x for x in cases if x.bit_count()==k})
    assert smallest[0]=={f.H}
    assert smallest[1]==({f.H|bit(i) for i in f.alternatives} or {f.H})
    assert smallest[2]=={f.H|f.quantity_cut}
    return dict(pieces=sum(s),sizes=numbers(s),draws=numbers(d),events=leaves,sets=f.all+1,
                P_sets=len(p),N_sets=len(l),Q_sets=len(q),P_not_N=len(p)-len(l),N_not_Q=len(l)-len(q),
                **f.fields())


def large():
    sys.path.insert(0,str(ASSETS/'code'))
    from bounds import Ledger,margins
    cases=json.loads((ASSETS/'runs/designs.json').read_bytes())
    output=[]
    for item in cases:
        name=item['case']
        s,d=item['sizes'],item['draws']
        f=Forecast(s,d)
        assert f.opened==item['opened']
        ledger=Ledger(s,f.opened,d)
        # Every terminal-cut subset given H, H with one certificate omitted,
        # the full mask minus each required cut, zero and all.
        probes={0,f.all}
        for k in positions(f.H):
            probes.update({f.H^bit(k),f.all^bit(k)})
        for m in range(1<<(f.n-f.l)):
            probes.add(f.H|(m<<(f.l-1)))
        if name=='archive':
            probes.update(range(f.all+1))
        summary={}
        for mask in sorted(probes):
            low,high=margins(ledger,positions(mask))
            a,b=[matrix[:,:-1].ravel().tolist() for matrix in (low,high)]
            P,N,Q=f.verify(mask,a,b)
            if mask==f.H:
                summary=dict(links=sum(bool(x) for x in f.ref),required_at_H=sum(bool(x) for x in a),
                         uncertain_at_H=sum(x!=y for x,y in zip(a,b)),
                         final_lower=numbers(a[(f.l*len(d))-1::len(d)]),
                         final_upper=numbers(b[(f.l*len(d))-1::len(d)]))
        output.append(dict(case=name,n=f.n,J=f.J,checks=len(probes),**f.fields(),**summary))
    return output


def write(name,data):
    with (HERE/name).open('w',newline='',encoding='utf8') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def categories(data):
    return dict(n=len(data),residual=sum(r['residual']>0 for r in data),
                P_N_Q=sum(r['support_min']==r['quantity_min'] for r in data),
                P_N_lt_Q=sum(r['support_min']==r['necessary_min']<r['quantity_min'] for r in data),
                P_lt_N_Q=sum(r['support_min']<r['necessary_min']==r['quantity_min'] for r in data),
                nonunique_N=sum(r['necessary_choices']>1 for r in data),
                max_N_choices=max(r['necessary_choices'] for r in data))


def execute():
    started=datetime.now(timezone.utc).isoformat()
    tick=time.perf_counter()
    records=[]
    for total in range(1,8):
        for s in compositions(total):
            for remainder in range(s[-1]):
                for d in compositions(total-remainder):
                    records.append(small(s,d))
    assert len(records)==7279
    write('required_enumeration.csv',records)
    designs=large()
    write('required_designs.csv',designs)
    experiments=[r for r in designs if str(r['case']).isdigit()]
    assert len(experiments)==24
    files=[Path(__file__),HERE/'required_plan.md',ASSETS/'code/bounds.py',ASSETS/'runs/designs.json']
    out=dict(status='passed',started_utc=started,finished_utc=datetime.now(timezone.utc).isoformat(),
             elapsed_s=time.perf_counter()-tick,python=platform.python_version(),
             sha256={x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in files},
             small=categories(records),counts={col:sum(r[col] for r in records) for col in
                     ['events','sets','P_sets','N_sets','Q_sets','P_not_N','N_not_Q']},
             original24=categories(experiments),original24_masks=sum(r['checks'] for r in experiments),
             original26_masks=sum(r['checks'] for r in designs),mismatches=0)
    print(json.dumps(out,indent=2))
    (HERE/'required_summary.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    execute()

