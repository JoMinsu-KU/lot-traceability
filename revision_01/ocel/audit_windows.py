"""Cross-check the window experiment with openpyxl, csv and explicit candidate sets."""
from bisect import bisect_right
import csv
import datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import urllib.request
from urllib.parse import quote
import openpyxl

ROOT=Path(__file__).resolve().parent
sources=json.loads((ROOT/'source_audit.json').read_text())
events=json.loads((ROOT/'change_audit.json').read_text())


def read(relative,checksum):
    raw=urllib.request.urlopen(sources['url']+quote(relative),timeout=30).read()
    assert sha256(raw).hexdigest()==checksum
    return raw


def table(key,separator):
    info=sources['inputs'][key]
    return list(csv.reader(read(info['source'],info['sha256']).decode().splitlines(),delimiter=separator))[1:]


def main():
    path='production logs/production_log_sawing.xlsx'
    raw=read(path,events['files'][path]['sha256'])
    wb=openpyxl.load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    markers=sorted(datetime.datetime.combine(d,t) for d,t,label in list(wb.active.values)[3:] if label=='new material')
    assert len(markers)==2
    times={key:datetime.datetime.strptime(stamp,'%d-%m-%Y %H:%M:%S') for key,stamp,*_ in table('bottom_scans',',')}
    ident=[row[0] for row in table('assembly',';')]
    known={i:times[key] for i,key in enumerate(ident) if key in times}
    unknown=set(range(len(ident)))-set(known)
    assert len(known)==801 and len(unknown)==1
    reference={i:bisect_right(markers,v) for i,v in known.items()}
    def groups(i):
        key=ident[i]
        return {'both':reference[i],'first_only':int(known[i]>=markers[0]),
                'second_only':int(known[i]>=markers[1]),'neither':'*','scan_day':known[i].date(),
                'prefix4':key[:4],'positions1346':key[0]+key[2:4]+key[5]}
    labels={i:groups(i) for i in known}
    results=[]
    with (ROOT/'change_results.csv').open() as f:
        for r in csv.DictReader(f):
            j=int(r['window']);mask=r['retained']
            exact={i for i,v in reference.items() if v==j}
            if mask.startswith('time_to_'):
                prefix={'time_to_day':10,'time_to_hour':13,'time_to_minute':16}[mask]
                edges=[str(x)[:prefix] for x in markers]
                def potential(i):
                    stamp=str(known[i])[:prefix]
                    left=sum(v<stamp for v in edges);right=sum(v<=stamp for v in edges)
                    return set(range(left,right+1))
                possible={i for i in known if j in potential(i)}
                required={i for i in known if potential(i)=={j}}
            else:
                hit={labels[i][mask] for i in exact}
                miss={labels[i][mask] for i in known if i not in exact}
                possible={i for i in known if labels[i][mask] in hit}
                required={i for i in known if labels[i][mask] not in miss}
            assert required<=exact<=possible
            assert [len(exact),len(required),len(possible),len(possible|unknown)]==[int(r[k]) for k in ['true','required','possible','upper_with_undated']]
            results.append((j,mask))
    assert len(set(results))==30
    print('Verified 30 window/redaction cells using explicit sets, including the one unknown scan.')


if __name__=='__main__':
    main()
