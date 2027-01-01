"""Independent cross-check of each nested AOI outcome projection using membership counts."""
from pathlib import Path
import os
import pandas as pd
import json
from collections import Counter

D = Path(__file__).resolve().parent
raw = Path(os.environ.get('PHME_DATA',Path.home()/'.cache'/'pilam_phme2022'))
names = dict(P='PanelID',F='FigureID',C='ComponentID',A='AOILabel',M='MachineID',N='PinNumber')
summary = pd.read_csv(D/'summary.csv')
checked=0
for part in ['training','testing']:
    table=pd.read_csv(raw/f'AOI_{part}.csv.zip',dtype='str',keep_default_na=False)
    for marker,criteria in [('Bad',table.OperatorLabel=='Bad'),('NotPossibleToRepair',table.RepairLabel=='NotPossibleToRepair')]:
        for key in summary.key.unique():
            attrs=[names[t] for t in key]
            records=table.assign(positive=criteria.astype(int))
            matched=records.groupby(attrs,sort=False).positive
            positives=matched.transform('sum')
            total=matched.transform('size')
            for level,suffix in [('boards','PF'),('locations','PFC')]:
                base=[names[c] for c in suffix]
                within=records.groupby(list(dict.fromkeys([*attrs,*base])),sort=False).positive.transform('size')
                possible=records[positives.gt(0)][base].drop_duplicates()
                required=records[(total-within).lt(positives)][base].drop_duplicates()
                truth=records[criteria][base].drop_duplicates()
                delta=possible.PanelID.value_counts()-truth.PanelID.value_counts()
                assert not delta.isna().any()
                ref=summary[(summary.split==part)&(summary.outcome==marker)&(summary.key==key)&(summary.level==level)].iloc[0]
                out=dict(truth=len(truth),possible=len(possible),required=len(required),extra=len(possible)-len(truth),
                         max_extra=delta.max(),expanded_panels=delta.gt(0).sum(),positive_panels=len(delta),
                         positive_alerts=criteria.sum(),panels=table.PanelID.nunique(),n_alerts=len(table))
                for metric,value in out.items():
                    assert ref[metric]==value,(metric,value,ref.to_dict())
                    checked+=1
                if marker=='Bad':
                    # Panel names are sorted in the primary sampler.
                    import numpy as np
                    v=delta.sort_index().to_numpy()
                    rng=np.random.default_rng(20270101)
                    pts=np.percentile(rng.choice(v,(10000,len(v)),replace=True).mean(axis=1),[2.5,97.5])
                    assert np.allclose([ref.q025,ref.q975],pts,rtol=0,atol=1.e-12)
                    checked+=2
(D/'audit_aoi.json').write_text(json.dumps(dict(rows=len(summary),independent_checks=checked,mismatches=0),indent=2))
print(len(summary),checked)


