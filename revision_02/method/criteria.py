"""Determine the minimum set of depletion observations. No enumeration in the solver.
All cut positions are one-based, AFTER cup h. The CSV reporting layer uses BEFORE cup h+1.
r[i] = earliest number of finished picks before the admission of cup i+1 (0-based array).
"""
from itertools import accumulate
from bisect import bisect_right

def reference(s,d,r):
    A=list(accumulate(s,initial=0));D=list(accumulate(d,initial=0))
    assert len(s)==len(r) and min(s)>0 and min(d)>0 and A[-2]<D[-1]<=A[-1]
    assert all(isinstance(x,int) for x in [*s,*d,*r])
    assert sorted(r)==list(r)
    for a,t in zip(A,r):
        assert D[bisect_right(D,a)-1]<=t<=a
    return A,D

def earliest(s,r,cuts=(),capacity=None):
    x=0;out=[];a=0
    B=capacity if capacity is not None else sum(s)
    assert max(s)<=B
    for i,(q,base) in enumerate(zip(s,r)):
        x=max(x,base,a+q-B,a if i in cuts else 0)
        assert x<=a
        out.append(x);a+=q
    return tuple(out)

def families(s,d,r):
    """P = exclude extra links. N = prove every positive reference link. Q = fix all quantities."""
    A,D=reference(s,d,r)
    n=len(s)
    def corners(points):
        needed=[]
        for l,v in zip(points,points[1:-1]):
            h=bisect_right(A,v)-1
            if l<A[h]<v and r[h]<A[h]:needed.append((h,h))
        return needed
    P=corners(D)
    Q=corners(D+[A[-1]]) if D[-1]<A[-1] else P.copy()
    N=[]
    def insert(indices):
        assert indices and list(range(indices[0],indices[-1]+1))==indices
        N.append((indices[0],indices[-1]))
    for i,supply in enumerate(s,1):
        for u,v in zip(D,D[1:]):
            if max(u,A[i-1])>=min(v,A[i]):continue
            z=min(supply,max(0,u-r[i-1]))
            # Rightmost picks in successive constant-availability spans suffice.
            g=0
            for h in range(i,n+1):
                t=min(v,r[h] if h<n else v)
                if t>u:g=max(g,t-A[h]+supply)
                if t==v:break
            if z==supply:
                insert([k for k in range(1,i) if A[k]>u-supply])
            if z>=g:
                left=[k for k in range(1,i) if g>0 and A[k]>u-g]
                right=[k for k in range(i,n) if A[k]<=v]
                insert(left+right)
    return {g:sorted(set(x)) for g,x in zip('PNQ',[P,N,Q])}

def minimum(intervals):
    """Right endpoint of the uncovered interval finishing first."""
    ans=[]
    for a,b in sorted(set(intervals),key=lambda v:(v[1],v[0])):
        if not ans or ans[-1]<a:ans.append(b)
    return ans

def meets(intervals,mask):
    return all(mask & ((1<<b)-(1<<(a-1))) for a,b in intervals)

def as_cuts(mask,n):
    return [i+1 for i in range(n-1) if mask&(1<<i)]

def bounds(s,d,r):
    """Prefix-deficit identity, excluding residual from reported cells."""
    A,D=reference(s,d,r)
    out=[]
    for i,count in enumerate(s):
        # Under the earliest vector a non-tagged item is available at pick t when r_k < t.
        deficits=[0]+[t-sum(q for k,q in enumerate(s) if k!=i and r[k]<t) for t in range(1,D[-1]+1)]
        for u,v in zip(D,D[1:]):
            z=min(count,max(0,u-r[i]))
            g=max([0]+deficits[u+1:v+1])
            lo=max(0,g-z)
            hi=min(count-max(deficits[:u+1]),max(0,v-max(r[i],u)))
            out.append((lo,hi))
    return out

if __name__=='__main__':
    s=[50]*6;d=[71]*4
    for B in [50,51,54,70,71,100,300]:
        F=families(s,d,earliest(s,[0,0,71,142,142,213],capacity=B))
        print('B',B,'one minimum set per goal (before cups)',{g:[i+1 for i in minimum(f)] for g,f in F.items()})

