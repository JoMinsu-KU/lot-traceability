"""Independent equality-pair replay and sensitivity on recorded production identities."""
import hashlib
import itertools
import io
import json
from math import comb
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import requests
import numpy as np

HERE=Path(__file__).resolve().parent
AUDIT=json.loads((HERE/'source_audit.json').read_text())
BASE=AUDIT['url']


def retrieve(name):
    reference=AUDIT['inputs'][name]
    data=requests.get(BASE+reference['source'],timeout=30)
    data.raise_for_status()
    assert hashlib.sha256(data.content).hexdigest()==reference['sha256']
    if name.endswith('scans'):
        raw=pd.read_csv(io.BytesIO(data.content),skiprows=1,header=None,dtype=str)
        raw=raw[[0,1]].rename(columns={0:'part_id',1:'stamp'})
        raw['day']=pd.to_datetime(raw.stamp,format='%d-%m-%Y %H:%M:%S').dt.date.astype(str)
        assert raw.groupby('part_id').day.nunique().max()==1
        return raw.drop_duplicates('part_id').set_index('part_id').day
    return pd.read_csv(io.BytesIO(data.content),sep=';',dtype=str)


def field_values(q,side):
    ids=q[side]
    day=q[side+'_day'].fillna('unmatched')
    return {'full':ids,'prefix5':ids.str[:5],'prefix4':ids.str[:4],'prefix3':ids.str[:3],
            'day':day,'day_prefix4':day+'#'+ids.str[:4],'none':pd.Series('none',index=q.index)}


def calculate(keys,flags):
    idx=pd.factorize(keys,sort=True)[0]
    pairs=idx[:,None]==idx[None,:]
    assert np.all(np.diag(pairs)) and (idx>=0).all()
    sizes=pairs.sum(axis=1)
    n=len(idx)
    summary=dict(groups=len(set(idx)),possible=int(pairs.sum()),mean=float(sizes.mean()),
                 median=float(np.median(sizes)),p95=int(np.quantile(sizes,0.95,method='inverted_cdf')),
                 maximum=int(max(sizes)),singleton=int(np.sum(sizes==1)),required=int(np.sum(sizes==1)))
    if flags is not None:
        a=int(flags.sum())
        group_sizes=np.bincount(idx)
        expected=sum(int(s)*(1-comb(n-int(s),a)/comb(n,a)) for s in group_sizes)
        union=int(pairs[flags].any(axis=0).sum())
        necessary=n-int(pairs[~flags].any(axis=0).sum())
        assert necessary<=a<=union
        summary.update(anomaly_truth=a,anomaly_possible=union,anomaly_required=necessary,
                       uniform_expected=expected)
    return summary


def main():
    with ThreadPoolExecutor(max_workers=4) as pool:
        inputs=dict(zip(AUDIT['inputs'],pool.map(retrieve,AUDIT['inputs'])))
    table=inputs['assembly'].rename(columns={'part_id_cylinder_bottom':'bottom','part_id_piston_rod':'rod'})
    for side in ('bottom','rod'):
        assert table[side].nunique()==len(table)
        table[side+'_day']=table[side].map(inputs[side+'_scans'])
        table[side+'_qc']=table[side].isin(inputs[side+'_qc'].part_id)
    anomalies=inputs['anomalies'][['part_id','anomaly_class']].dropna()
    cls=anomalies.groupby('part_id').anomaly_class.agg(lambda entries:','.join(sorted(set(entries))))
    table['anomaly_class']=table.bottom.map(cls)
    ref=pd.read_csv(HERE/'physical_results.csv').set_index(['side','retained'])
    masks=[]; checks=[];queries=[]
    complete=table[table.bottom_day.notna()&table.rod_day.notna()&table.rod_qc&table.bottom_qc]
    for side in ('bottom','rod'):
        for subset,q in [('all',table),('without_rework',table[table.rework=='n']),
                         ('with_side_qc',table[table[side+'_qc']]),('with_side_scan',table[table[side+'_day'].notna()]),
                         ('both_sides_complete',complete)]:
            flags=q.anomaly_class.notna().to_numpy() if side=='bottom' else None
            for label,key in field_values(q,side).items():
                results=calculate(key,flags)
                if subset=='all':
                    for metric,value in results.items():
                        if metric in ref.columns:
                            assert np.isclose(value,ref.loc[(side,label),metric]),(side,label,metric)
                checks.append(dict(side=side,cohort=subset,n=len(q),retained=label,**results))
                if subset=='all' and side=='bottom':
                    for marker in sorted(set(q.anomaly_class.dropna())):
                        stats=calculate(key,(q.anomaly_class==marker).to_numpy())
                        queries.append(dict(retained=label,marker=marker,**{k:v for k,v in stats.items() if k.startswith('anomaly_') or k=='uniform_expected'}))
        flags=table.anomaly_class.notna().to_numpy() if side=='bottom' else None
        for positions in itertools.combinations(range(6),4):
            key=table[side].map(lambda s:''.join(s[i] for i in positions))
            masks.append(dict(side=side,positions=''.join(str(i+1) for i in positions),**calculate(key,flags)))
    for filename,rows in [('sensitivity.csv',checks),('masks.csv',masks),('anomaly_classes.csv',queries)]:
        pd.DataFrame(rows).to_csv(HERE/filename,index=False)
    audit=dict(n_primary_comparisons=14,source_sha256_verified=6,all_primary_matches=True,
                anomaly_rows=len(anomalies),anomaly_unique=anomalies.part_id.nunique(),
                matched_classes=table.anomaly_class.value_counts().to_dict(),
                unknown_rod_days=int(table.rod_day.isna().sum()),
                missing_rod_qc=int((~table.rod_qc).sum()),
                both_sides_complete=len(complete))
    (HERE/'check.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8')
    print(audit)
    print(pd.DataFrame(masks).groupby('side')[['groups','mean','possible','anomaly_possible']].agg(['min','max']).to_string())
    print(pd.DataFrame(checks).query("side == 'bottom' and (cohort=='all' or retained == 'prefix4')").to_string(index=False))


if __name__=='__main__':
    main()
