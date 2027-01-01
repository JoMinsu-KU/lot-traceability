from pathlib import Path
import csv, json
from collections import Counter
import numpy as np
from bounds import Ledger, margins

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT.parents[1]/'Line_IsaacSim/full_line/schunk_line'
OUT = ROOT/'runs'
OUT.mkdir(exist_ok=True)

def case():
    if not SRC.is_dir():
        portable = json.loads((ROOT/'data/stator_reduced.json').read_text())
        print('Using packaged reduced stator ledger and reference counts')
        return Ledger(**portable['ledger']), np.array(portable['reference_including_residual'],dtype=int)
    lots, bins, truth_ids, sizes = {}, [], [], []
    for j in range(4):
        doc = json.loads((SRC/f'core{j+1}.json').read_text())
        events = {e['station']: e for e in doc['events']}
        for item in events[8]['pours']:
            idx = len(sizes)
            for x in item['parts']:
                assert x not in lots
                lots[x] = idx
            sizes.append(len(item['parts']))
            bins.append(j)
        truth_ids.append([s['part'] for s in events[9]['singles']])
    shipping = json.loads((SRC/'cup_line.json').read_text())
    assert all(set(p['sheet_ids']) == set(ids) for p, ids in zip(shipping['shipment']['placements'],truth_ids))
    log = Ledger(sizes,bins,[len(ids) for ids in truth_ids])
    truth_ids.append(shipping['remaining_tray_ids'])
    assert sorted(lots) == sorted(v for ids in truth_ids for v in ids)
    truth = np.array([[Counter(lots[x] for x in ids)[i] for ids in truth_ids] for i in range(len(sizes))])
    return log, truth

if __name__ == '__main__':
    log, truth = case()
    (OUT/'case_input.json').write_text(json.dumps(vars(log),indent=2))
    records = []
    for label, cuts in [('coarse',()),('all',range(1,len(log.sizes)))]:
        lo, hi = margins(log,cuts)
        assert np.all(lo <= truth) and np.all(truth <= hi)
        if label == 'all':
            assert np.array_equal(lo,truth) and np.array_equal(hi,truth)
        for (i,j), val in np.ndenumerate(truth):
            records.append((label,i+1,j+1 if j<len(log.draws) else 'remainder',val,lo[i,j],hi[i,j]))
        print(label, 'possible', int((hi[:,:-1]>0).sum()), 'necessary',int((lo[:,:-1]>0).sum()),'truth',int((truth[:,:-1]>0).sum()))
    with (OUT/'pilot.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['mode','lot','product','truth','lo','hi']);w.writerows(records)

