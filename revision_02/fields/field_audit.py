"""R2. Rebuild masked aggregate exports and test the observed repair-label channel.
Run with Python 3.12 and requests. No private data or reviewer files required.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from math import comb
from itertools import combinations
import io, os, json, csv, hashlib, zipfile, random, platform
import requests

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
OLD=ROOT/'revision_01'
CACHE=Path(os.environ.get('PHME_DATA',Path.home()/'.cache'/'pilam_phme2022'))
F=['PanelID','FigureID','ComponentID']
KEYS={'PFC':(0,1,2),'PF':(0,1),'PC':(0,2),'P':(0,)}
LABELS=['NA','FalseScrap','NotPossibleToRepair','NotYetClassified']
sha=lambda x:hashlib.sha256(x).hexdigest()
read=lambda p:json.loads(p.read_bytes())

def load_inputs(boards_only=False):
    source=read(HERE/'pinned_inputs.json')
    if (OLD/'protocols'/'pcb_inputs.json').is_file():
        for doc in read(OLD/'protocols'/'pcb_inputs.json'):
            if doc['file'].startswith('AOI'):
                assert source[doc['file']]['sha256']==doc['sha256']
                assert source[doc['file']]['url']==doc['source']
    if (OLD/'ocel'/'source_audit.json').is_file():
        ref=read(OLD/'ocel'/'source_audit.json')
        for x in ('anomalies','assembly'):
            assert source[x]['sha256']==ref['inputs'][x]['sha256']
            assert source[x]['url']==ref['url']+ref['inputs'][x]['source']
    def download(name):
        ref=source[name]
        if name.startswith('AOI') and (CACHE/name).is_file():
            payload=(CACHE/name).read_bytes()
        else:
            res=requests.get(ref['url'],timeout=45)
            res.raise_for_status()
            payload=res.content
        assert sha(payload)==ref['sha256'],name
        if name.endswith('.zip'):
            with zipfile.ZipFile(io.BytesIO(payload)) as z:
                payload=z.read(name[:-4])
            sep=','
        else:sep=';'
        return name,list(csv.DictReader(io.StringIO(payload.decode('utf-8-sig')),delimiter=sep))
    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(download,[k for k in source if not boards_only or k.startswith('AOI')]))

def csvbytes(header,rows):
    stream=io.StringIO()
    writer=csv.writer(stream,lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode('utf8')

def retain(t,idx):
    return tuple(t[i] for i in idx)

def views(records,key):
    """Seller. Only hand two grouped CSV byte strings to the recipient."""
    idx=KEYS[key]
    roster=Counter(tuple(r[col] for col in F) for r in records)
    calls=Counter(tuple(r[F[i]] for i in idx) for r in records if r['OperatorLabel']=='Bad')
    return (
      csvbytes([*F,'alerts'],[(*k,v) for k,v in sorted(roster.items())]),
      csvbytes([*[F[i] for i in idx],'bad_count'],[(*k,v) for k,v in sorted(calls.items())])
    )

def receive(roster_blob,call_blob,key):
    """Buyer. No original labels, order, row keys, or alternative linking variables."""
    roster=csv.reader(io.StringIO(roster_blob.decode('utf8')))
    calls=csv.reader(io.StringIO(call_blob.decode('utf8')))
    idx=KEYS[key]
    assert next(roster)==[*F,'alerts']
    assert next(calls)==[*[F[i] for i in idx],'bad_count']
    group=defaultdict(Counter)
    for p,f,c,n in roster:
        assert p and f and c and int(n)>0
        group[retain((p,f,c),idx)][p,f]+=int(n)
    by_key={tuple(row[:-1]):int(row[-1]) for row in calls}
    assert set(by_key)<=set(group)
    lower=Counter()
    upper=Counter()
    enumerated=0
    for k,boards in group.items():
        b=by_key.get(k,0)
        m=sum(boards.values())
        assert 0<=b<=m
        for j,h in boards.items():
            lower[j]+=max(0,b+h-m)
            upper[j]+=min(h,b)
        # Enumerate choices of individual alerts within groups of at most 12.
        if m<=12:
            alternatives=[set(q) for q in combinations(boards.elements(),b)]
            assert set.intersection(*alternatives)=={j for j,h in boards.items() if b>m-h}
            assert set.union(*alternatives)=={j for j in boards if b>0}
            enumerated+=1
    assert set(lower)==set(upper)
    assert all(0<=lower[k]<=upper[k] for k in lower)
    required={x for x,v in lower.items() if v>0}
    possible={x for x,v in upper.items() if v>0}
    histogram=Counter((lower[z],upper[z]) for z in lower)
    meta=dict(alert_groups=roster_blob.count(b'\n')-1,bad_groups=len(by_key),
              all_aggregate_keys=len(group),enumerated_keys=enumerated,
              roster_sha256=sha(roster_blob),calls_sha256=sha(call_blob))
    return required,possible,histogram,meta

def audit_aois(data):
    masks=[];digest=[];hist_rows=[];cross=[];recover=[]
    all_panels=set()
    for split in ['training','testing']:
        records=data[f'AOI_{split}.csv.zip']
        assert set(records[0])==set(F+['MachineID','PinNumber','AOILabel','OperatorLabel','RepairLabel'])
        panels={r['PanelID'] for r in records}
        assert not (panels&all_panels)
        all_panels.update(panels)
        x=Counter((r['OperatorLabel'],r['RepairLabel']) for r in records)
        assert set(o for o,p in x)=={'Good','Bad'} and set(p for o,p in x)==set(LABELS)
        for o in ('Good','Bad'):
            cross.append(dict(split=split,operator=o,**{k:x[o,k] for k in LABELS},
                              total=sum(x[o,k] for k in LABELS)))
        pairs=lambda r:(r['PanelID'],r['FigureID'])
        truth={pairs(r) for r in records if r['OperatorLabel']=='Bad'}
        positive=sum(r['OperatorLabel']=='Bad' for r in records)
        # Leakage control. Input to the rule is the P,F pair and literal RepairLabel only.
        leaked=[(pairs(r),r['RepairLabel']) for r in records]
        by_rule=[p!='NA' for k,p in leaked]
        predicted={k for k,v in leaked if v!='NA'}
        errors=sum(y!=(r['OperatorLabel']=='Bad') for y,r in zip(by_rule,records))
        assert errors==0 and predicted==truth
        recover.append(dict(split=split,alerts=len(records),positives=positive,
                    row_errors=errors,actual_boards=len(truth),recovered_boards=len(predicted),
                    board_missed=len(truth-predicted),board_extra=len(predicted-truth)))
        shuffled=records.copy()
        random.Random(7179).shuffle(shuffled)
        for key in KEYS:
            roster,calls=views(records,key)
            assert (roster,calls)==views(shuffled,key)
            required,possible,hist,meta=receive(roster,calls,key)
            assert required<=truth<=possible
            digest.append(dict(split=split,key=key,**meta))
            hist_rows+=[dict(split=split,key=key,lo=u,hi=v,boards=n) for (u,v),n in sorted(hist.items())]
            masks.append(dict(split=split,key=key,reference=len(truth),required=len(required),
                              possible=len(possible),extra=len(possible-truth),missed=len(truth-possible)))
    for label in ['Good','Bad']:
        subset=[r for r in cross if r['operator']==label]
        cross.append(dict(split='total',operator=label,**{k:sum(r[k] for r in subset) for k in LABELS+['total']}))
    assert [cross[-1][k] for k in LABELS]==[0,204,1477,297]
    assert [cross[-2][k] for k in LABELS]==[43323,0,0,0]
    recover.append(dict(split='total',**{k:sum(r[k] for r in recover) for k in recover[0] if k!='split'}))
    for key,expected in zip(KEYS,[(432,432),(432,432),(384,582),(68,1867)]):
        subset=[r for r in masks if r['key']==key]
        rollup=dict(split='total',key=key,**{k:sum(r[k] for r in subset) for k in ('reference','required','possible','extra','missed')})
        assert (rollup['required'],rollup['possible'])==expected
        assert rollup['reference']==432
        masks.append(rollup)
    return {'aoi_operator_repair':cross,'aoi_recovery':recover,'aoi_bounds':masks,
            'aoi_export_digests':digest,'aoi_board_histograms':hist_rows}

def audit_cylinders(data):
    ass=data['assembly']; ann=data['anomalies']
    a=[r['part_id_cylinder_bottom'] for r in ass]; rod=[r['part_id_piston_rod'] for r in ass]
    assert len(ass)==len(set(a))==len(set(rod))==802
    assert all(z.isdigit() and len(z)==6 for z in a+rod)
    labels={r['part_id']:r['anomaly_class'] for r in ann}
    assert len(ann)==len(labels)==151
    classes={r['anomaly_classes']:r['anomaly_description'] for r in ann if r['anomaly_classes']}
    assert set(classes)==set(labels.values())
    tags=set(labels)&set(a)
    assert len(tags)==132
    asc=[]
    for k,v in sorted(classes.items()):
        listed={z for z,t in labels.items() if t==k}
        asc.append(dict(type=k,description=v,listed=len(listed),matched=len(listed&tags),
                        unmatched=len(listed-tags)))
    assert [r['unmatched'] for r in asc]==[8,4,7]
    allrows=[]
    for scope,parts in [('all',a),('no_rework',[z for z,r in zip(a,ass) if r['rework']=='n'])]:
        hits=set(parts)&tags
        assert hits==tags
        T=len(parts); q=len(hits)
        masks=[''.join(v) for v in combinations('123456',4)]+['123','12345','123456'] if scope=='all' else ['1234']
        for mask in masks:
            digit=lambda z:''.join(z[int(k)-1] for k in mask)
            sizes=Counter(digit(z) for z in parts)
            marked=Counter(digit(z) for z in hits)
            candidate=sum(n for k,n in sizes.items() if marked[k]>0)
            required=sum(n for k,n in sizes.items() if marked[k]==n)
            outside={digit(z) for z in parts if z not in hits}
            assert required==sum(digit(z) not in outside for z in parts)
            assert required<=q<=candidate
            mean=sum(n*n for n in sizes.values())/T
            choices=comb(T,q)
            exp=sum(n*(choices-comb(T-n,q)) for n in sizes.values())/choices
            allrows.append(dict(scope=scope,positions=mask,assemblies=T,linked=q,groups=len(sizes),mean_single=round(mean,8),
                                required=required,possible=candidate,uniform_mean=round(exp,8)))
    select={(r['scope'],r['positions']):(r['required'],r['possible']) for r in allrows}
    for key,wanted in [('1234',(107,164)),('1346',(7,327)),('2346',(132,132)),('123',(69,370))]:
        assert select['all',key]==wanted
    assert select['no_rework','1234']==(107,164)
    return {'cylinder_coverage':asc,'cylinder_bounds':allrows}

def main():
    if not __debug__:raise RuntimeError('Assertions must be enabled.')
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--phme-only',action='store_true')
    args=parser.parse_args()
    data=load_inputs(args.phme_only)
    results=audit_aois(data)
    if not args.phme_only:
        results.update(audit_cylinders(data))
    hashes={}
    for key,rows in results.items():
        raw=csvbytes(list(rows[0]),[list(row.values()) for row in rows])
        path=HERE/(key+'.csv');path.write_bytes(raw);hashes[path.name]=sha(raw)
    evidence=dict(python=platform.python_version(),requests=requests.__version__,source_sha256=sha(Path(__file__).read_bytes()),
                    input_manifest_sha256=sha((HERE/'pinned_inputs.json').read_bytes()),output_sha256=hashes,
                    source_order_shuffle_seed=7179,shuffled_views_identical=True,all_checks_passed=True)
    (HERE/'verified.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf8')
    print('Aggregate checks passed',len(hashes),'files')

if __name__=='__main__':main()
