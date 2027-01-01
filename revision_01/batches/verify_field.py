"""Reconstruct SPI candidate rosters with Python csv, set intersections and inverse DP.
Run after ../code/pcb.py using the same downloaded PHME archives.
"""
import csv, io, math, zipfile, json, hashlib
from pathlib import Path
import os
from collections import Counter,defaultdict
from itertools import product
import numpy as np

D=Path(__file__).resolve().parent
FIELD=D.parent/'field'
CACHE=Path(os.environ.get('PHME_DATA',Path.home()/'.cache'/'pilam_phme2022'))
manifest={entry['file']:entry['sha256'] for entry in json.loads((FIELD/'sources.json').read_text())}

def raw(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest[path.name]
    with zipfile.ZipFile(path) as z:
        with io.TextIOWrapper(z.open(z.namelist()[0]),encoding='utf8',newline='') as f:
            reader=csv.reader(f)
            fields=next(reader)
            assert fields[0:2]==['PanelID','FigureID']
            yield fields
            yield from reader

def roster(split):
    byboard=defaultdict(set)
    n=0; missing=[]
    for path in sorted(CACHE.glob('SPI_'+split+'_*.zip')):
        rows=raw(path); header=next(rows); position=header.index('ComponentID')
        for row in rows:
            if not row[1]:
                missing.append((row[0],row[position]))
                continue
            f=float(row[1])
            assert f.is_integer() and 1<=f<=8
            byboard[row[0],int(f)].add(row[position]); n+=1
    aset=raw(CACHE/('AOI_'+split+'.csv.zip'))
    header=next(aset)
    alerts=[(r[0],int(r[1]),r[header.index('ComponentID')],r[header.index('OperatorLabel')]) for r in aset]
    return byboard,n,alerts,missing

def projection(bank, rows, part, query):
    exact=Counter((p,f,c) for p,f,c,_ in rows if c in bank.get((p,f),set()))
    missing={(p,f,c) for p,f,c,_ in rows if (p,f,c) not in exact}
    true=Counter(p for p,f in {(p,f) for p,f,c in exact})
    stats=[];by_panel={}
    for P,k,C in product([1,0],[1,2,4,8],[1,0]):
        def key(p,f):
            return (p if P else '',(f-1)//k)
        targets=defaultdict(set)
        for p,f,c in exact:targets[key(p,f)].add(c)
        nsites=0;counts=Counter()
        for (p,f),components in bank.items():
            allowed=targets.get(key(p,f))
            if not allowed:continue
            sites=len(components & allowed) if C else len(components)
            if sites:
                counts[p]+=1;nsites+=sites
        nboards=sum(counts.values());nactual=sum(true.values())
        row=dict(part=part,query=query,panel=P,group=k,component=C,raw_rows=len(rows),matched_rows=sum(exact.values()),missing_sites=len(missing),truth_sites=len(exact),truth_boards=nactual,truth_panels=len(true),possible_sites=nsites,possible_boards=nboards,extra_boards=nboards-nactual,expansion=nboards/nactual)
        if P and C:
            extra=[counts[p]-true[p] for p in sorted(true)]
            assert min(extra)>=0
            q1,med,q3=np.percentile(extra,[25,50,75])
            row.update(median_extra=med,q1_extra=q1,q3_extra=q3,expanded_panels=sum(x>0 for x in extra))
            by_panel.update({(i,k):(true[p],counts[p]) for i,p in enumerate(sorted(true))})
        stats.append(row)
    return stats,by_panel,exact

def retention(bank,exact,split):
    costs=Counter(); seen=defaultdict(set); exclude=set()
    for (p,f,c),n in exact.items():
        if any(c not in bank.get((p,t),set()) for t in range(1,9)):exclude.add(p)
        costs[p]+=n;seen[p].add(f)
    table=[(costs[p],8-len(seen[p])) for p in sorted(set(costs)-exclude)]
    rows=sum(c for c,v in table); total=8*len(table)
    # Inverse DP minimizes retained field count for an exact number of exclusions.
    minimum={0:0}
    for c,v in table:
        snapshot=minimum.copy()
        for saved,k in snapshot.items():
            minimum[saved+v]=min(k+c,minimum.get(saved+v,rows+1))
    result=[]
    for pct in [0,25,50,75,100]:
        k=pct*rows//100
        def sequential(order):
            left=k;possible=total
            for cost,saving in order:
                if left<cost:break
                left-=cost;possible-=saving
            return possible
        optimum=total-max(v for v,cost in minimum.items() if cost<=k)
        random=total-sum(v*math.prod((k-j)/(rows-j) for j in range(c)) for c,v in table if c<=k)
        result.append(dict(split=split,pct=pct,k=k,eligible_panels=len(table),excluded_panels=len(exclude),eligible_rows=rows,full=total-sum(v for c,v in table),no_ids=total,optimal=optimum,random_field_mean=random,smallest_first=sequential(sorted(table,key=lambda t:t[0])),largest_first=sequential(sorted(table,key=lambda t:-t[0]))))
    return result

def rows(name):
    with (FIELD/name).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))

def compare(original,independent):
    count=0
    for k,v in independent.items():
        if isinstance(v,str):
            assert original[k]==v,(k,original,v)
        else:
            assert abs(float(original[k])-v)<1e-8,(k,original,v)
            count+=1
    return count

def main():
    counts=[];nchecks=0;groups=[];budget=[];panels={};seen=set()
    for part in ['training','testing']:
        bank,n,alerts,missing=roster(part)
        ps={p for p,f in bank}
        inv=dict(split=part,spi_rows=n+len(missing),missing_figures=len(missing),support_missing=[[j for j in range(1,9) if c in bank.get((p,j),set())] for p,c in missing],sites=sum(map(len,bank.values())),boards=len(bank),panels=len(ps),previous_panel_overlap=len(seen & ps),figures=sorted({f for p,f in bank}),aoi=len(alerts),operator_labels=dict(Counter(a[-1] for a in alerts)))
        counts.append(inv);seen|=ps
        for query,items in [('Bad',[r for r in alerts if r[-1]=='Bad']),('all',alerts)]:
            summary,scores,exact=projection(bank,items,part,query)
            groups.extend(summary);panels.update({(part,query,i,k):v for (i,k),v in scores.items()})
            if query=='Bad':budget.extend(retention(bank,exact,part))
    check={'inventory':counts,'independent_reconstruction':groups,'budget':budget}
    (D/'field_reconstructed.json').write_text(json.dumps(check,indent=2))
    assert json.loads((FIELD/'inventory.json').read_text())==counts
    original=rows('projection.csv')
    assert len(original)==len(groups)
    for l,r in zip(original,groups):nchecks+=compare(l,r)
    ref=rows('budget.csv')
    assert len(ref)==len(budget)
    for l,r in zip(ref,budget):nchecks+=compare(l,r)
    rp=rows('per_panel.csv')
    kset={(r['split'],r['query'],int(r['panel_index']),int(r['group'])):(int(r['truth']),int(r['possible'])) for r in rp}
    assert kset==panels and len(kset)==len(rp)
    audit=dict(method='csv + board component set intersections, inverse 0/1 DP, random-field expectation via descending products',splits=counts,projection_rows=len(groups),budget_rows=len(budget),projected_numeric_fields=nchecks,panel_rows=len(rp),mismatches=0)
    print(audit)
    (D/'audit.json').write_text(json.dumps(audit,indent=2))

if __name__=='__main__':main()


