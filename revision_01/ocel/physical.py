"""Traceability loss on public CiP-DMD production records; no raw files redistributed."""
import csv
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import urllib.request
import math

HERE = Path(__file__).resolve().parent
REVISION = '53cebcb638cb48b93d1f11c45f851a539994e71d'
BASE = 'https://raw.githubusercontent.com/HannesJoern/interq_data_acquisition_public/' + REVISION + '/'
FILES = dict(assembly='meta/data/pneumatic_cylinders_qc_data.csv',
             bottom_qc='meta/data/cylinder_bottoms_qc_data.csv',
             rod_qc='meta/data/piston_rods_qc_data.csv',
             anomalies='meta/data/anomalous_parts_detailed.csv',
             rod_scans='process/turning/data/all_scan_timestamps.csv',
             bottom_scans='process/sawing/data/sawing_machine_scan_timestamps.csv')


def fetch(name):
    with urllib.request.urlopen(BASE + FILES[name], timeout=20) as response:
        data=response.read()
    rows=list(csv.reader(data.decode('utf-8-sig').splitlines(),delimiter=',' if name.endswith('scans') else ';'))
    info=dict(sha256=sha256(data).hexdigest(), source=FILES[name], bytes=len(data), fields=rows[0],
              nrows=len(rows)-1,field_counts=dict(Counter(map(len,rows[1:]))))
    return name,rows[1:],info


def summarize(side,values,scans,anomalies):
    sources=Counter(values)
    by_date=defaultdict(set)
    for rec in scans:
        date=datetime.strptime(rec[1].strip().split(' ')[0],'%d-%m-%Y').isoformat()
        by_date[rec[0]].add(date)
    def date_key(i):
        if len(by_date[i])==1:
            return next(iter(by_date[i]))
        return 'unmatched'
    fields={'full':lambda i:i,'prefix5':lambda i:i[:5],'prefix4':lambda i:i[:4],'prefix3':lambda i:i[:3],
            'day':date_key,'day_prefix4':lambda i:(date_key(i),i[:4]),'none':lambda i:None}
    report=[]
    for tag,key in fields.items():
        groups=defaultdict(set)
        for idx,v in enumerate(values):groups[key(v)].add(idx)
        sizes=sorted(len(groups[key(i)]) for i in sources)
        ref=defaultdict(set)
        for idx,i in enumerate(values):ref[i].add(idx)
        links=sum(sizes)
        assert all(ref[i] <= groups[key(i)] for i in sources)
        # Distinct source IDs need not be one-to-one: sum each source's class size once.
        assert links==sum(len(rows)*len(set(values[j] for j in rows)) for rows in groups.values())
        if all(x==1 for x in sources.values()):
            assert links==sum(len(v)**2 for v in groups.values())
        queries=set(sources)&anomalies if side=='bottom' else set()
        anomaly_truth=len(set().union(*(ref[i] for i in queries))) if queries else ''
        anomaly_possible=len(set().union(*(groups[key(i)] for i in queries))) if queries else ''
        n=len(sizes)
        summary=dict(side=side,retained=tag,rows=len(values),queries=n,groups=len(groups),
                     linked=len(values),possible=links,extra=links-len(values),
                     mean=links/n,median=(sizes[(n-1)//2]+sizes[n//2])/2,p95=sizes[math.ceil(.95*n)-1],
                     maximum=max(sizes),singleton=sizes.count(1),
                     required=sum(len(rows) for rows in groups.values() if len(set(values[j] for j in rows))==1),
                     anomaly_truth=anomaly_truth,anomaly_possible=anomaly_possible)
        report.append(summary)
    return report,dict(ambiguous_dates=sum(len(by_date[i])>1 for i in sources),
                       missing_dates=sum(len(by_date[i])==0 for i in sources),
                       unique_dates=len({date_key(i) for i in sources}-{'unmatched'}),
                       n_scan_ids=len(set(row[0] for row in scans)),
                       scan_count=len(scans),raw_dates=sorted({s for v in by_date.values() for s in v}))


def main():
    with ThreadPoolExecutor(max_workers=4) as pool:
        result=list(pool.map(fetch,FILES))
    data={n:rows for n,rows,info in result}
    info={n:summary for n,rows,summary in result}
    ass=data['assembly']
    diagnostics={'revision':REVISION,'url':BASE,'inputs':info,
                 'assembly_rows':len(ass),'distinct_pairs':len(set((x[0],x[1]) for x in ass)),
                 'assembly_rework':dict(Counter(row[2] for row in ass)),
                 'anomaly_classes':dict(Counter(row[1] for row in data['anomalies']))}
    anomalies={row[0] for row in data['anomalies']}
    rows=[]
    for col,side in enumerate(['bottom','rod']):
        v=[row[col] for row in ass]
        assert all(i.isdigit() and len(i)==6 for i in v)
        qc=[row[0] for row in data[side+'_qc']]
        values,detail=summarize(side,v,data[side+'_scans'],anomalies)
        detail.update(unique_ids=len(set(v)),duplicate_excess=len(v)-len(set(v)),
                      missing_qc=len(set(v)-set(qc)),qc_not_used=len(set(qc)-set(v)),
                      anomaly_intersection=len(set(v)&anomalies),
                      anomaly_missing=len(anomalies-set(v)) if side=='bottom' else None)
        diagnostics[side]=detail
        rows.extend(values)
    (HERE/'source_audit.json').write_text(json.dumps(diagnostics,indent=2)+'\n',encoding='utf8')
    with (HERE/'physical_results.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print({k:v for k,v in diagnostics.items() if k not in ('inputs','url')})
    print((HERE/'physical_results.csv').read_text())


if __name__=='__main__':
    main()
