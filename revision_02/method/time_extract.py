"""Audit the six replenishments and 284 pick times, with an offline derivative.
No raw serial numbers, geometry or controller files are copied.
"""
from pathlib import Path
import hashlib,csv,json,math
from collections import Counter
H=Path(__file__).resolve().parent
P=H.parents[1]
S=P.parents[1]/'Line_IsaacSim/full_line/schunk_line'
ref=json.loads((P/'data/stator_reduced.json').read_bytes())
def rows(file):
    with (H/file).open(newline='') as f:return list(csv.DictReader(f))
def write(file,keys,data):
    with (H/file).open('w',newline='') as f:
        w=csv.writer(f);w.writerow(keys);w.writerows(data)
def raw(f):
    x=(S/f).read_bytes()
    assert hashlib.sha256(x).hexdigest()==ref['source_sha256'][f]
    return json.loads(x)
def extract():
    # Item tokens have no relation to public manufacturer IDs.
    token={};openings=[];picks=[];remaining=[]
    shipment=raw('cup_line.json')['shipment']
    for j in range(1,5):
        d={e['station']:e for e in raw(f'core{j}.json')['events']}
        for a in d[8]['pours']:
            cup=len(openings)+1
            assert a['cup']==f'B{cup:02}' and len(a['parts'])==50
            openings.append((cup,j,a['on_bed'],a['arrival']))
            for k,p in enumerate(a['parts']):
                assert p not in token
                token[p]=(cup,k+1)
        ids=[q['part'] for q in d[9]['singles']]
        assert set(shipment['placements'][j-1]['sheet_ids'])==set(ids)
        for q in d[9]['singles']:picks.append((len(picks)+1,j,q['pick'],*token[q['part']]))
    for p in raw('cup_line.json')['remaining_tray_ids']:remaining.append(token[p])
    write('admissions.csv',['cup','order','on_bed','arrival'],openings)
    write('picks.csv',['rank','order','pick','reference_cup','local_piece'],picks)
    write('remaining.csv',['reference_cup','local_piece'],remaining)
if __name__=='__main__':
    if (S/'core1.json').is_file():extract()
    openings=rows('admissions.csv')
    picks=rows('picks.csv')
    left=rows('remaining.csv')
    assert len(openings)==6 and len(picks)==284 and len(left)==16
    assert [int(x['rank']) for x in picks]==list(range(1,285))
    assert [float(x['pick']) for x in picks]==sorted(float(x['pick']) for x in picks)
    tokens={(int(z['reference_cup']),int(z['local_piece'])) for z in picks+left}
    assert tokens=={(c,k) for c in range(1,7) for k in range(1,51)}
    assert all(int(x['reference_cup'])==i//50+1 for i,x in enumerate(picks))
    counts=Counter((int(z['reference_cup']),int(z.get('order',5))) for z in picks+left)
    assert [[counts[c,j] for j in range(1,6)] for c in range(1,7)]==ref['reference_including_residual']
    # No scoring field is used to obtain the ranks.
    clock=[(int(x['order']),float(x['pick'])) for x in picks]
    old=json.loads((P/'revision_01/validation/time_ranks.json').read_bytes())['cases']
    for label,w,offset,values in old:
        def time(t):return math.floor((t+offset)/w) if w else t
        counts=[sum((j,time(t))<(int(a['order']),time(float(a[label]))) for j,t in clock) for a in openings]
        assert counts==values
    print('Source-linked time series verified:',len(old),'clock vectors, 284 picks and 16 retained pieces.')


