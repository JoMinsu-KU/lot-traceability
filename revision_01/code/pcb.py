"""Bitron inspection-site identifiability. No manufacturing sequence imputed."""
from pathlib import Path
from itertools import product
from math import comb
import hashlib,json
import numpy as np
import pandas as pd
from fetch import CACHE,ROOT

OUT=ROOT/'field'
OUT.mkdir(exist_ok=True)
KEY=['PanelID','FigureID','ComponentID']
P,F,C=KEY
def roster(part):
    meta=json.loads((OUT/'sources.json').read_text())
    pieces=[];incomplete=[]
    for r in meta:
        if part not in r['file']: continue
        f=CACHE/r['file']
        assert hashlib.sha256(f.read_bytes()).hexdigest()==r['sha256']
        if f.name.startswith('AOI'):
            alarms=pd.read_csv(f,keep_default_na=False,dtype=str)
            alarms[F]=alarms[F].astype('int16')
        else:
            pins=pd.read_csv(f,usecols=KEY,keep_default_na=False,dtype={P:str,C:str,F:str})
            incomplete.extend(pins.loc[pins[F]=='',[P,C]].values.tolist())
            pins=pins.loc[pins[F]!=''].copy()
            pins[F]=pd.to_numeric(pins[F])
            assert pins[F].isin(range(1,9)).all()
            pins[F]=pins[F].astype('int16')
            pieces.append(pins)
    pins=pd.concat(pieces,ignore_index=True)
    sites=pins.drop_duplicates(ignore_index=True)
    assert set(sites[F]).issubset(range(1,9))
    support=[sorted(sites[(sites[P]==panel)&(sites[C]==site)][F].astype(int).tolist()) for panel,site in incomplete]
    print('Missing figure',len(incomplete),'existing positions',support,flush=True)
    return alarms,sites,len(pins),support

def mask(sites,alarms,part,kind):
    # Only observed keys are projected. Inspection labels are for selecting queries.
    reference=alarms[KEY].drop_duplicates()
    lookup=reference.merge(sites,how='left',indicator=True,on=KEY,validate='1:1')
    missing=lookup[lookup._merge=='left_only']
    exact=lookup[lookup._merge=='both'][KEY]
    linked=alarms.merge(exact,how='inner',on=KEY,validate='m:1')
    obs=exact.drop_duplicates([P,F]).groupby(P).size()
    summary=[];panels=[]
    for keep_panel,width,keep_site in product([True,False],[1,2,4,8],[True,False]):
        keys=([P] if keep_panel else [])+(['block'] if width<8 else [])+([C] if keep_site else [])
        if not keys:
            cand=sites
        else:
            def blocks(df):
                return df.assign(block=(df[F]-1)//width)
            bank=blocks(sites)
            alarms_export=blocks(exact)[keys].drop_duplicates()
            cand=bank.merge(alarms_export,on=keys,how='inner',validate='m:1')
        board=cand[[P,F]].drop_duplicates()
        assert len(board)>=obs.sum() and len(cand)>=len(exact)
        row=dict(part=part,query=kind,panel=int(keep_panel),group=width,component=int(keep_site),
                 raw_rows=len(alarms),matched_rows=len(linked),missing_sites=len(missing),truth_sites=len(exact),
                 truth_boards=obs.sum(),truth_panels=len(obs),possible_sites=len(cand),possible_boards=len(board),
                 extra_boards=len(board)-obs.sum(),expansion=len(board)/obs.sum())
        if keep_panel and keep_site:
            by=board.groupby(P).size().reindex(obs.index)
            assert (by>=obs).all()
            add=by-obs
            row.update(median_extra=add.median(),q1_extra=add.quantile(.25),q3_extra=add.quantile(.75),expanded_panels=(add>0).sum())
            for n,(v,w) in enumerate(zip(obs,by)):
                panels.append(dict(split=part,query=kind,panel_index=n,group=width,truth=v,possible=w))
        summary.append(row)
    return summary,panels,linked

def allocate(sites,linked,part):
    support=sites.groupby([P,C])[F].nunique().rename('support')
    eligible=linked.join(support,on=[P,C]).groupby(P).support.min()
    use=linked[linked[P].isin(eligible[eligible==8].index)]
    table=use.groupby(P)[F].agg(['size','nunique'])
    cost=table['size'].to_numpy(); saving=8-table['nunique'].to_numpy()
    n=int(cost.sum());total=8*len(cost)
    optimum=np.zeros(n+1,dtype=int)
    for c,v in zip(cost,saving):
        optimum[c:]=np.maximum(optimum[c:],optimum[:-c]+v)
    def rule(rank,budget):
        return int(total-saving[rank][np.cumsum(cost[rank])<=budget].sum())
    base=[]
    for pct in (0,25,50,75,100):
        k=n*pct//100
        exp=sum(v*comb(k,int(c))/comb(n,int(c)) for v,c in zip(saving.tolist(),cost) if c<=k)
        base.append(dict(split=part,pct=pct,k=k,eligible_panels=len(cost),excluded_panels=(eligible<8).sum(),eligible_rows=n,
                   full=int(total-saving.sum()),no_ids=total,optimal=total-optimum[k],random_field_mean=total-exp,
                   smallest_first=rule(np.argsort(cost,kind='stable'),k),largest_first=rule(np.argsort(-cost,kind='stable'),k)))
    return base,table

def run():
    results=[];panel_counts=[];budgets=[];metadata=[];seen=set()
    for part in ('training','testing'):
        alarms,sites,npins,support=roster(part)
        ids=set(sites[P])
        metadata.append(dict(split=part,spi_rows=npins+len(support),missing_figures=len(support),support_missing=support,sites=len(sites),boards=len(sites[[P,F]].drop_duplicates()),panels=len(ids),
                        previous_panel_overlap=len(seen&ids),figures=sorted(map(int,sites[F].unique())),aoi=len(alarms),operator_labels=alarms.OperatorLabel.value_counts().to_dict()))
        seen|=ids
        for label,rows in [('Bad',alarms[alarms.OperatorLabel=='Bad']),('all',alarms)]:
            s,r,linked=mask(sites,rows,part,label)
            results+=s;panel_counts+=r
            if label=='Bad':
                extra,t=allocate(sites,linked,part)
                budgets+=extra
                t.to_csv(OUT/(part+'_costs.csv'),index=False)
            print(part,label,s[0],s[6],flush=True)
    (OUT/'inventory.json').write_text(json.dumps(metadata,indent=2))
    for name,rows in [('projection',results),('per_panel',panel_counts),('budget',budgets)]:
        pd.DataFrame(rows).to_csv(OUT/(name+'.csv'),index=False)
if __name__=='__main__':
    run()

