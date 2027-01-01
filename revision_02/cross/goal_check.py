"""Post-experiment checks of timing-aware goal criteria via remaining tagged stock.

This reads the finite joint experiment and verifies every cell and mask again
using stock slack at release boundaries. It does not run either primary solver.
"""
from itertools import accumulate
from pathlib import Path
from collections import defaultdict
from csv import DictReader

HERE=Path(__file__).resolve().parent
def read(name):
    with (HERE/(name+'.csv')).open(newline='') as stream:
        yield from DictReader(stream)

def check():
    ledger=list(read('ledger'))
    n=len(ledger)
    s=[0]+[int(r['size']) for r in ledger]
    A=list(accumulate(s))
    d=[sum(int(r['truth'+str(j)]) for r in ledger) for j in range(1,6)]
    D=list(accumulate(d,initial=0))
    assert A[-1]==D[-1]
    actual={(i,j):int(ledger[i-1]['truth'+str(j)]) for i in range(1,n+1) for j in range(1,len(d)+1)}
    rankings={int(r['rank_id']):[0]+[int(r['r'+str(i)]) for i in range(1,n+1)]+[A[n]] for r in read('ranks')}
    def slack(i,t,r):
        return min([s[i]]+[A[h]-min(t,r[h+1]) for h in range(i,n+1)])
    def first(i,t,r):
        return min(s[i],max(t-r[i],0))
    def intervals(i,j,r):
        u,v=D[j-1:j+1]
        lo=max(0,s[i]-slack(i,v,r)-first(i,u,r))
        hi=min(slack(i,u,r),max(v-max(u,r[i]),0))
        return lo,hi
    opt={}
    for row in read('bounds'):
        rid,i,j=map(int,(row['rank_id'],row['cup'],row['output']))
        Y=intervals(i,j,rankings[rid])
        assert Y==(int(row['L']),int(row['U']))
        assert actual[i,j]==int(row['actual'])
        opt[rid,i,j]=Y
    def family(r):
        p=[];q=[];cert={}
        for h in range(1,n):
            for j in range(1,len(d)):
                if D[j-1]<A[h]<D[j]<A[h+1] and r[h+1]<A[h]:
                    q.append(h)
                    if j<len(d)-1:p.append(h)
        for (i,j),x in actual.items():
            if not x or j==len(d):continue
            u,v=D[j-1:j+1]
            c=slack(i,v,r)
            def left(threshold):
                return {h for h in range(1,i) if s[i]-min(s[i],max(u-A[h],0))>threshold}
            a=s[i]-first(i,u,r)
            parts=[]
            if a==0:parts.append(left(0))
            if a<=c:parts.append(left(c)|{h for h in range(i,n) if A[h]<=v})
            for I in parts:
                assert I and max(I)-min(I)+1==len(I)
            cert[i,j]=parts
        return set(p),set(q),cert
    conditions={}
    partial=0
    def key(row):
        return tuple(row[k] for k in ('marker','seconds','phase','capacity'))
    rows=list(read('cases'))
    for row in rows:
        rid,mask=map(int,(row['rank_id'],row['mask']))
        if mask==0:conditions[key(row)]=family(rankings[rid])
    N_individual=0
    for row in rows:
        rid,mask=map(int,(row['rank_id'],row['mask']))
        S={k for k in range(1,n) if mask&(1<<(k-1))}
        p,q,cert=conditions[key(row)]
        assert (p<=S)==bool(int(row['P'])) and (q<=S)==bool(int(row['Q']))
        N=True
        for (i,j),parts in cert.items():
            needed=all(bool(S&I) for I in parts)
            assert needed==(opt[rid,i,j][0]>0)
            N_individual+=1
            N &= needed
        assert N==bool(int(row['N']))
        if row['marker']=='order':
            e=int(row['capacity'])-50
            b=set(row['before'])
            if not S:
                assert opt[rid,2,2][0]==max(0,29-e-min(e,8))
                assert opt[rid,3,3][0]==max(0,8-2*e)
                assert opt[rid,5,4][0]==max(0,37-e-min(e,16))
            if b in [{'3'},{'4'},{'5'}]:assert opt[rid,3,3][0]==max(0,8-e)
            if b in [{'3','4'},{'3','5'}]:assert opt[rid,3,3][0]==8
            if b=={'3','5'}:assert opt[rid,2,2][0]==max(0,29-e)
            partial+=1
    assert len(rows)==32384 and len(opt)==68190
    assert len(conditions)==1012 and N_individual==9*len(rows)
    print(len(opt),'cell intervals,',len(rows)*3,'goal comparisons,',N_individual,'individual presence tests,',partial,'order-only masks')
    # Shared P and Q minima equal the union of the individually indispensable positions.
    for row in read('time_summary'):
        if row['goal']=='N':continue
        union=set()
        for (marker,w,z,_),(p,q,_) in conditions.items():
            if (marker,w)==(row['marker'],row['seconds']):
                union|=p if row['goal']=='P' else q
        assert (''.join(str(k+1) for k in sorted(union)) or '-')==row['fixed_sets']
    print('Common P and Q choices confirmed.')

if __name__=='__main__':check()

