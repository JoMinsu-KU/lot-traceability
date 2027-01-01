"""Independent log: trace coil labels to finished-hinge admissions, then hide packing IDs."""
from collections import Counter, defaultdict, deque
from pathlib import Path
import csv, hashlib, json, zipfile
import xml.etree.ElementTree as ET
import numpy as np
from main import OUT,dump

ARCHIVE=OUT.parent/'review/hinge.zip'


def load():
    assert hashlib.md5(ARCHIVE.read_bytes()).hexdigest()=='fe837d638e0e0788be67f076de1c3b2d'
    with zipfile.ZipFile(ARCHIVE) as z:
        root=ET.parse(z.open('socel2_hinge.xml')).getroot()
    events=[]
    for index,e in enumerate(root.find('events')):
        refs=[(r.get('object-id'),r.get('qualifier')) for r in e.find('objects')]
        events.append((e.get('type'),e.get('time'),index,refs))
    lookup={}
    for op,target,source in [('SplitSteelSheet','steelsheet','steelcoil'),('FormSteelSheet','formedpart','steelsheet'),('CuttMalePart','malepart','formedpart'),('CuttFemalePart','femalepart','formedpart')]:
        for name,t,idx,refs in events:
            if name==op:
                [origin]=[v for v,q in refs if v.startswith('o_'+source+'_')]
                [product]=[v for v,q in refs if v.startswith('o_'+target+'_')]
                assert product not in lookup
                lookup[product]=origin if source=='steelcoil' else lookup[origin]
    return events,lookup


def packing(events,lookup,side):
    timeline=[]
    for name,t,idx,refs in events:
        if name=='AssembleHinge':
            [hinge]=[v for v,q in refs if v.startswith('o_hinge_') and q=='output']
            [leaf]=[v for v,q in refs if v.startswith('o_'+side+'part_') and q=='input']
            timeline.append((t,0,idx,hinge,lookup[leaf]))
        if name=='PackHinges':
            [box]=[v for v,q in refs if q=='output']
            ids=[v for v,q in refs if q=='input' and v.startswith('o_hinge_')]
            timeline.append((t,1,idx,box,ids))
    onhand={};used=set();fifo=deque();received=Counter(); bins=[]; residual=None
    for t,op,idx,part,value in sorted(timeline):
        if op==0:
            assert part not in onhand and part not in used
            onhand[part]=value;fifo.append(value);received[value]+=1
        else:
            if not set(value)<=onhand.keys():
                raise ValueError(f'pack precedes admission: {part}')
            actual=Counter(onhand.pop(v) for v in value);used.update(value)
            fifo_ref=Counter(fifo.popleft() for _ in value)
            bins.append((part,received,len(value),actual,fifo_ref))
            received=Counter()
    residual=Counter(onhand.values())
    return bins,received,residual


def evaluate(side,bins,tail,residual,width):
    labels=sorted({lot for _,r,_,_,_ in bins for lot in r}|set(tail))
    index={v:i for i,v in enumerate(labels)}
    low=np.zeros(len(labels),dtype=int);high=low.copy()
    balance=0;rows=[];fifo_misses=0
    for start in range(0,len(bins),width):
        block=bins[start:start+width]
        arrivals=sum((x[1] for x in block),Counter())
        for pos,(box,received,q,truth,fifo) in enumerate(block):
            if pos==0:
                for lot,c in arrivals.items():
                    low[index[lot]]+=c;high[index[lot]]+=c
                balance+=sum(arrivals.values())
            balance-=q
            assert balance>=0
            lower=np.maximum(0,low-balance);upper=np.minimum(high,q)
            for lot,i in index.items():
                val=truth[lot]
                assert lower[i]<=val<=upper[i]
                rows.append(dict(side=side,width=width,box=box,coil=lot,truth=val,lo=lower[i],hi=upper[i],fifo=fifo[lot]))
                fifo_misses+=int(val>0 and fifo[lot]==0)
            low=np.maximum(0,low-q);high=np.minimum(high,balance)
    for lot in labels:
        i=index[lot]
        assert low[i]+tail[lot]<=residual[lot]<=high[i]+tail[lot]
    stat=dict(side=side,width=width,coils=len(labels),boxes=len(bins),packed=sum(x[2] for x in bins),remaining=sum(residual.values()),actual=sum(r['truth']>0 for r in rows),possible=int(sum(r['hi']>0 for r in rows)),necessary=int(sum(r['lo']>0 for r in rows)),strict_errors=0,fifo_missing=fifo_misses,fifo_extra=sum(r['fifo']>0 and r['truth']==0 for r in rows),fifo_wrong_counts=sum(r['truth']!=r['fifo'] for r in rows))
    return rows,stat


if __name__=='__main__':
    events,lookup=load();records=[];stats=[];ledgers={}
    for side in ['male','female']:
        bins,tail,residual=packing(events,lookup,side)
        ledgers[side]=dict(bins=bins,tail=tail,residual=residual)
        for width in (1,5,10):
            rows,stat=evaluate(side,bins,tail,residual,width)
            stats.append(stat);records.extend(rows)
    dump('hinge_cells.csv',records);dump('hinge_summary.csv',stats)
    (OUT/'hinge_ledgers.json').write_text(json.dumps(ledgers))
    print(stats)

