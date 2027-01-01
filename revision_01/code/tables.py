"""Rebuild Tables 1–7 from the study alone. Check staircase correspondences and key effects."""
from pathlib import Path
import json,sys
from math import comb
from itertools import accumulate
import pandas as pd
import numpy as np
R=Path(__file__).resolve().parents[1]
D=R.parent/'runs'
O=R/'tables'
O.mkdir(exist_ok=True)
sys.path.insert(0,str(R/'review'))
from minimality import classify

def export(i,df):
    df.to_csv(O/f'Table{i}.csv',index=False)
    print(i,len(df))

j=json.loads((R.parent/'data/stator_reduced.json').read_text())
t=np.array(j['reference_including_residual'])
ledger=j['ledger']
def b(h):return f'B{h+1:02d}'
out=[]
for col,d in enumerate(ledger['draws']):
    active=[i for i,x in enumerate(ledger['opened']) if x==col]
    supply=sum(s for s,v in zip(ledger['sizes'],ledger['opened']) if v<=col)
    out.append(dict(core=col+1,opened=' '.join(map(b,active)),
        from_cups=' '.join(f'{b(i)}={v}' for i,v in enumerate(t[:,col]) if v),
        remaining=int(supply-t[:,:col+1].sum())))
assert [r['remaining'] for r in out]==[29,8,37,16]
export(1,pd.DataFrame(out))
p=pd.read_csv(R/'validation/pilot_ablation.csv',keep_default_na=False).set_index('cuts')
w=p.loc[['','2','4','5','1 4','1 2 4','1 2 3 4','1 2 4 5','1 2 3 4 5']].copy()
w.insert(0,'before',[(' '.join(b(int(v)) for v in z.split()) or 'none') for z in w.index])
w.insert(1,'K',[len(z.split()) for z in w.index])
assert w.total_width.tolist()==[336,296,180,320,64,32,32,0,0]
export(2,w.reset_index(drop=True))
timing=pd.read_csv(R/'validation/timing.csv')
summary=timing.loc[timing.seconds.ge(60)].groupby(['marker','seconds'],sort=False).agg(
    phases=('phase','size'),minimum=('possible','min'),maximum=('possible','max'),
    lists=('possible',lambda a:(a==9).sum()),counts=('width',lambda a:(a==0).sum())).reset_index()
assert summary.lists.tolist()==[60,31,0,60,74,31]
assert summary.counts.tolist()==[60,4,0,60,56,31]
assert summary.minimum.tolist()==[9,9,10,9,9,9] and summary.maximum.tolist()==[9,13,16,9,11,16]
assert (timing[timing.seconds.le(60)].width==0).all()
export(3,summary)
ds={x['case']:x for x in json.loads((D/'designs.json').read_bytes())}
x=pd.read_csv(D/'retention.csv').merge(pd.read_csv(D/'greedy.csv'),validate='1:1')
x=x[x['case'].str.fullmatch('11[0-9]{2}')].copy()
def expectation(row):
    v=ds[row['case']]
    _,edges=classify(v['sizes'],v['draws'])
    m=len(v['sizes'])-1;k=row['k']
    return row['actual']+sum(comb(m-i.bit_count(),k) for i in edges.values())/comb(m,k)
x['exact']=x.apply(expectation,axis=1)
x['win']=x.greedy>x.optimal
y=x.groupby('k').agg(uniform=('exact','mean'),even=('even','mean'),greedy=('greedy','mean'),DP=('optimal','mean'),
                  gap=('greedy_minus_optimal','mean'),median=('greedy_minus_optimal','median'),
                  maximum=('greedy_minus_optimal','max'),wins=('win','sum'),mc128=('random_mean','mean')).reset_index()
y['ties']=24-y.wins
assert y.wins.tolist()==[0,0,13,14,9,0] and y.maximum.tolist()==[0,0,15,10,2,0]
assert y.uniform.round(2).tolist()==[309.75,233.07,189.74,142.15,100.27,53.33]
assert x.all_pairs.mean()==751.25 and abs(x.actual.mean()-53-1/3)<1e-10
export(4,y)
v=pd.read_csv(R/'validation/stress.csv')
v['gain']=(v.greedy-v.best)/v.n
v['win']=v.gain>0
assert (v['win'].sum(),(v.even>v.best).sum(),(v.volume>v.best).sum(),(v[['even','volume','greedy']].min(axis=1)>v.best).sum())==(453,818,815,397)
assert v.gain.max()==1.5 and v.gain.median()==0 and v.seed.nunique()==480
assert v.filter(regex='_miss$').sum().sum()==0
s=v.groupby(['regime','pct'],sort=False).agg(per_cup=('gain','mean'),wins=('win','sum'),n=('win','size')).reset_index()
assert s.wins.tolist()==[62,55,85,48,83,75,44,1] and (s.n==120).all()
export(5,s)
h=pd.read_csv(D/'hinge_summary.csv')
assert h.possible.tolist()==[336,390,410,340,385,420]
export(6,h[['side','width','actual','necessary','possible']])
t=pd.read_csv(R/'ocel/change_results.csv').query('window==1').set_index('retained')
t=t.loc[['time_to_minute','time_to_hour','time_to_day','both','first_only','second_only','neither']]
assert t.possible.tolist()==[225,252,338,225,465,561,801] and t.required.tolist()==[225,218,218,225,0,0,0]
export(7,t.reset_index())
board=pd.read_csv(R/'field/board_budget.csv').groupby(['representation','pct']).possible_boards.sum()
assert [board[z,k] for k in (25,50) for z in ('row','placement','board')]==[832,434,432,493,432,432]
m=pd.read_csv(R/'ocel/masks.csv').query("side=='bottom'").set_index("positions")
assert [m.loc[i,'anomaly_possible'] for i in (1234,1346,2346,1256)]==[164,327,132,802]
# Dahl, Sec. 2. Compute both critical sets from the literal 2 x 2 patterns.
counts=dict(ledgers=0,positions=0,first_only=0,both=0)
for row in pd.read_csv(R/'review/minimality_enumeration.csv',dtype=str).itertuples():
    a=list(accumulate(map(int,row.sizes.split()),initial=0))
    d=list(accumulate(map(int,row.draws.split()),initial=0))
    W=[[a[i]<d[j+1] and d[j]<a[i+1] for j in range(len(d)-1)] for i in range(len(a)-1)]
    first=[w.index(True) for w in W]
    counts['ledgers']+=1
    H=[]
    for i in range(len(a)-2):
        for j in range(len(d)-2):
            c=W[i][j] and W[i+1][j+1]
            c1=c and not W[i][j+1]
            c2=c and not W[i+1][j]
            assert c2==(first[i]<first[i+1] and j==first[i+1]-1)
            assert (c1 and c2)==(a[i+1]==d[j+1])
            assert (c1 and not c2)==(d[j]<a[i+1]<d[j+1]<a[i+2])
            counts['positions']+=1
            counts['both']+=int(c1 and c2)
            if c1 and not c2:H.append(i+1)
    assert len(set(H))==int(row.support_k)
    counts['first_only']+=len(H)
assert list(counts.values())==[7279,53398,2431,9710]
(O/'staircase.json').write_text(json.dumps(counts,indent=2))
print(counts)

