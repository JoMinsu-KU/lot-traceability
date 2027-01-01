"""Fetch only the published Bitron logs. Cache outside the project tree."""
import os,zipfile,hashlib,sys,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests
ROOT=Path(__file__).resolve().parents[1]
CACHE=Path(os.environ.get('PHME_DATA',str(Path.home()/'.cache'/'pilam_phme2022')))
COMMIT='ff5c954d4fe6ce041ca9f166d39b6d0b9aa8e8ec'
URL='https://raw.githubusercontent.com/PHME-Datachallenge/Data-Challenge-2022/'+COMMIT+'/data/'
FILES=['AOI_training.csv.zip','AOI_testing.csv.zip']+[f'SPI_{part}_{i}.csv.zip' for part,n in [('testing',2),('training',4)] for i in range(n)]
def fetch(name):
    out=CACHE/name
    if not out.exists():
        dest=CACHE/(name+'.partial')
        with requests.get(URL+name,timeout=90,stream=True) as r:
            r.raise_for_status()
            with dest.open('wb') as f:
                for buf in r.iter_content(262144): f.write(buf)
        if not zipfile.is_zipfile(dest):
            raise ValueError(name)
        dest.replace(out)
    h=hashlib.sha256(out.read_bytes()).hexdigest()
    with zipfile.ZipFile(out) as z:
        member=next(x for x in z.namelist() if x.endswith('.csv') and not x.startswith('__'))
        with z.open(member) as f:
            header=f.readline().decode('utf-8-sig').rstrip()
            print(name,out.stat().st_size,header[:330],flush=True)
    return dict(file=name,sha256=h,bytes=out.stat().st_size,header=header,source=URL+name)
if __name__=='__main__':
    CACHE.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(3) as pool:
        rows=list(pool.map(fetch,FILES))
    expected=json.loads((ROOT/'protocols'/'pcb_inputs.json').read_text())
    assert rows==expected, 'input manifest mismatch'
    out=ROOT/'field'
    out.mkdir(exist_ok=True)
    (out/'sources.json').write_text(json.dumps(rows,indent=2))


