"""Sensitivity of interval-to-assembly traceability to retention of marker records."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
from pathlib import Path
from urllib.parse import quote
import requests
import pandas as pd
import numpy as np

HERE=Path(__file__).resolve().parent
AUDIT=json.loads((HERE/'source_audit.json').read_text())


def source(path):
    request=requests.get(AUDIT['url']+quote(path),timeout=25)
    request.raise_for_status()
    return request.content


def main():
    paths=['production logs/production_log_'+name+'.xlsx' for name in ('sawing','milling','turning')]
    paths.extend(AUDIT['inputs'][n]['source'] for n in ['assembly','bottom_scans'])
    with ThreadPoolExecutor(max_workers=4) as pool:
        raw=list(pool.map(source,paths))
    diagnostics=dict(files={})
    for path,content in zip(paths[:3],raw[:3]):
        frame=pd.read_excel(io.BytesIO(content),header=2).dropna(how='all')
        diagnostics['files'][path]=dict(columns=list(frame.columns),sha256=sha256(content).hexdigest(),bytes=len(content),rows=len(frame),
                                       recorded_empty=int(frame.iloc[:,2].str.contains('empty|deplet',case=False,na=False).sum()))
    for content,name in zip(raw[3:],['assembly','bottom_scans']):
        assert sha256(content).hexdigest()==AUDIT['inputs'][name]['sha256']
    changes=pd.read_excel(io.BytesIO(raw[0]),header=2).dropna(how='all')
    events=changes[changes.Event.str.strip().str.lower()=='new material']
    markers=np.sort(pd.to_datetime(events.Date.dt.strftime('%Y-%m-%d')+' '+events.Time.astype(str)).values)
    assert len(markers)==2
    diagnostics['new_material_markers']=[str(t) for t in markers]
    assembly=pd.read_csv(io.BytesIO(raw[3]),sep=';',dtype=str)
    scan=pd.read_csv(io.BytesIO(raw[4]),skiprows=1,header=None,dtype=str)
    scan.columns=['id','stamp','weight','flag']
    scan['stamp']=pd.to_datetime(scan.stamp,format='%d-%m-%Y %H:%M:%S')
    hits=scan[scan.id.isin(assembly.part_id_cylinder_bottom)].copy()
    hits['window']=np.searchsorted(markers,hits.stamp.values,side='right')
    n_bad=int((hits.groupby('id').window.nunique()>1).sum())
    diagnostics['conflicting_windows']=n_bad
    diagnostics['duplicate_scans_in_cohort']=len(hits)-hits.id.nunique()
    assert not n_bad
    hits=hits.sort_values('stamp').drop_duplicates('id')
    diagnostics['unmapped']=len(assembly)-len(hits)
    diagnostics['dated_n']=len(hits)
    diagnostics['minimum_s']= [float(np.min(abs((hits.stamp.values-t)/np.timedelta64(1,'s')))) for t in markers]
    diagnostics['within_60s']=[int((abs((hits.stamp.values-t)/np.timedelta64(1,'s'))<=60).sum()) for t in markers]
    diagnostics['within_300s']=[int((abs((hits.stamp.values-t)/np.timedelta64(1,'s'))<=300).sum()) for t in markers]
    diagnostics['same_minute']=[int((hits.stamp.dt.floor('min')==t).sum()) for t in markers]
    diagnostics['active_days']=[str(hits.stamp.min()),str(hits.stamp.max())]
    masks={'both':hits.window,'first_only':hits.window.gt(0),'second_only':hits.window.gt(1),
           'neither':hits.window*0,'scan_day':hits.stamp.dt.date,'prefix4':hits.id.str[:4],
           'positions1346':hits.id.map(lambda s:s[0]+s[2:4]+s[5])}
    report=[]
    for j in range(3):
        ref=hits.window==j
        for name,key in masks.items():
            any_hit=key.isin(key[ref])
            all_hits=~key.isin(key[~ref])
            assert (any_hit|~ref).all() and (ref|~all_hits).all()
            report.append(dict(window=j,retained=name,known=len(hits),true=int(ref.sum()),
                               required=int(all_hits.sum()),possible=int(any_hit.sum()),
                               upper_with_undated=int(any_hit.sum())+diagnostics['unmapped']))
        # Endpoint uncertainty with fully retained assembly crosswalk and approximate markers.
        for label,precision in [('time_to_day','D'),('time_to_hour','h'),('time_to_minute','min')]:
            bucket=hits.stamp.dt.floor(precision)
            boundary=pd.DatetimeIndex(markers).floor(precision)
            possible=pd.Series(True,index=hits.index);necessary=possible.copy()
            if j>0:
                possible &= bucket>=boundary[j-1]
                necessary &= bucket>boundary[j-1]
            if j<2:
                possible &= bucket<=boundary[j]
                necessary &= bucket<boundary[j]
            assert (ref|~necessary).all() and (possible|~ref).all()
            report.append(dict(window=j,retained=label,known=len(hits),true=int(ref.sum()),
                               required=int(necessary.sum()),possible=int(possible.sum()),
                               upper_with_undated=int(possible.sum())+diagnostics['unmapped']))
    df=pd.DataFrame(report)
    df.to_csv(HERE/'change_results.csv',index=False)
    (HERE/'change_audit.json').write_text(json.dumps(diagnostics,indent=2)+'\n',encoding='utf-8')
    print(diagnostics)
    print(df.to_string(index=False))


if __name__=='__main__':
    main()
