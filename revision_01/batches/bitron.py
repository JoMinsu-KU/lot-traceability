"""Paired redaction of real PHME 2022 Bitron inspection dispositions."""
from collections import Counter, defaultdict
from pathlib import Path
import os
import hashlib, csv, io, json, zipfile
import numpy as np
import requests

D = Path(__file__).resolve().parent
RAW = Path(os.environ.get('PHME_DATA',Path.home()/'.cache'/'pilam_phme2022'))
RAW.mkdir(exist_ok=True)
BASE = 'https://raw.githubusercontent.com/PHME-Datachallenge/Data-Challenge-2022/ff5c954d4fe6ce041ca9f166d39b6d0b9aa8e8ec/data/'
FIELDS = dict(P='PanelID',F='FigureID',C='ComponentID',A='AOILabel',M='MachineID',N='PinNumber')
MASKS = ['PFCAMN','PFC','PF','PCAMN','PCA','PC','PA','PM','P']
SOURCES = {}
def source(file):
    fname = 'AOI_'+file+'.csv.zip'
    path = RAW / fname
    if not path.exists():
        response = requests.get(BASE+fname,timeout=30)
        response.raise_for_status()
        path.write_bytes(response.content)
    payload = path.read_bytes()
    expected = dict(training='a1bfec7626dfce694fe3f8a0a3e087a533d83d15c3530786bfcaf7723fea9c11',
                    testing='02352e3a44d2343bf34d9c5ca18e94644e54bbf6606520d4b380b1da863b2b87')
    assert hashlib.sha256(payload).hexdigest()==expected[file]
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        data = archive.read(fname[:-4])
    records = list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))
    assert all(r['PanelID'] and r['FigureID'] and r['ComponentID'] for r in records)
    assert all(len(r)==8 for r in records)
    raw_counts = {k:dict(Counter(r[k] for r in records)) for k in ['OperatorLabel','RepairLabel','MachineID']}
    SOURCES[file] = dict(url=BASE+fname, sha256=hashlib.sha256(payload).hexdigest(),
        bytes=len(payload),csv_sha256=hashlib.sha256(data).hexdigest(),fields=list(records[0].keys()),n=len(records),
        panels=len(set(r['PanelID'] for r in records)),
        boards=len(set((r['PanelID'],r['FigureID']) for r in records)),
        locations=len(set((r['PanelID'],r['FigureID'],r['ComponentID']) for r in records)),
        raw_counts=raw_counts,
        duplicates=len(records)-len(set(tuple(r.values()) for r in records)),
        operator_repair_counts={str(k):v for k,v in Counter((r['OperatorLabel'],r['RepairLabel']) for r in records).items()})
    return records


def candidates(alerts, masked, positive):
    # Each grouping key has a fixed number of positive calls and no row-order link.
    observed = defaultdict(list)
    targets = Counter()
    reference = set()
    for entry in alerts:
        group = tuple(entry[FIELDS[k]] for k in masked)
        location = (entry['FigureID'], entry['ComponentID'])
        observed[group].append(location)
        if positive(entry):
            targets[group] += 1
            reference.add(location)
    out=[]
    for typ in ('boards','locations'):
        view = (lambda v:v[0]) if typ=='boards' else (lambda v:v)
        true = set(map(view,reference))
        possible,required=set(),set()
        for group,npos in targets.items():
            sizes = Counter(map(view,observed[group]))
            possible.update(sizes)
            required.update(k for k,n in sizes.items() if len(observed[group])-n < npos)
        assert required <= true <= possible
        if 'F' in masked and typ=='boards':
            assert required == true == possible
        if all(x in masked for x in 'FC'):
            assert required == true == possible
        out.append(dict(level=typ,truth=len(true),possible=len(possible),required=len(required),
                        extra=len(possible-true),missed=len(true-possible)))
    return out


def evaluate(data, split):
    by_panel=defaultdict(list)
    for row in data:
        by_panel[row['PanelID']].append(row)
    summaries=[];panel_rows=[]
    for outcome, positive in [('Bad',lambda r:r['OperatorLabel']=='Bad'),('NotPossibleToRepair',lambda r:r['RepairLabel']=='NotPossibleToRepair')]:
        used={p:rows for p,rows in by_panel.items() if any(positive(r) for r in rows)}
        for key in MASKS:
            grouped=defaultdict(list)
            for p,rows in sorted(used.items()):
                for row in candidates(rows,key,positive):
                    grouped[row['level']].append(row)
                    panel_rows.append(dict(split=split,outcome=outcome,key=key,
                        panel_hash=hashlib.sha256(p.encode()).hexdigest()[:16],**row))
            for level, rows in grouped.items():
                fields=['truth','possible','required','extra','missed']
                result={f:sum(row[f] for row in rows) for f in fields}
                result['ratio']=result['possible']/result['truth']
                result['expanded_panels']=sum(row['extra']>0 for row in rows)
                result['max_extra']=max(row['extra'] for row in rows)
                result['mean_extra']=result['extra']/len(used)
                if outcome=='Bad':
                    rng=np.random.default_rng(20270101)
                    # The same panel indices recur under each mask on a given split.
                    values=np.array([row['extra'] for row in rows])
                    resamples=np.concatenate([values[rng.integers(0,len(used),(200,len(used)))].mean(axis=1) for _ in range(50)])
                    left,right=np.quantile(resamples,[.025,.975])
                    result.update(q025=left,q975=right)
                else:
                    result.update(q025='',q975='')
                summaries.append(dict(split=split,outcome=outcome,key=key,level=level,
                         n_alerts=len(data),positive_alerts=sum(positive(r) for r in data),
                         panels=len(by_panel),positive_panels=len(used),**result))
    return summaries,panel_rows


def write(name,rows):
    with (D/name).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


if __name__=='__main__':
    inputs={s:source(s) for s in ['training','testing']}
    overlap = {r['PanelID'] for r in inputs['training']} & {r['PanelID'] for r in inputs['testing']}
    SOURCES['panel_overlap']=len(overlap)
    summaries=[];panel_rows=[]
    for split,data in inputs.items():
        summary,rows=evaluate(data,split)
        summaries.extend(summary);panel_rows.extend(rows)
    write('summary.csv',summaries);write('panel_cells.csv',panel_rows)
    (D/'sources.json').write_text(json.dumps(SOURCES,indent=2),encoding='utf8')
    print('Overlap',len(overlap))
    print('Raw',json.dumps(SOURCES))
    print([(r['split'],r['outcome'],r['key'],r['truth'],r['possible'],r['required'],r['expanded_panels']) for r in summaries if r['level']=='boards'])


