"""Download and authenticate the eight original PHME archives outside this project.

Source: D. Giordano and M. Trevisan, PHME Data Challenge (2022).
https://creativecommons.org/licenses/by-nc-sa/4.0/
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import zipfile

import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get('PHME_DATA', Path.home()/'.cache'/'pilam_phme2022')).expanduser().resolve()
COMMIT = 'ff5c954d4fe6ce041ca9f166d39b6d0b9aa8e8ec'
URL = 'https://raw.githubusercontent.com/PHME-Datachallenge/Data-Challenge-2022/'+COMMIT+'/data/'


def validate(path, ref):
    with path.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    if path.stat().st_size != ref['bytes'] or digest != ref['sha256']:
        raise ValueError(f"PHME checksum or size mismatch: {path}. Use a clean external cache.")
    with zipfile.ZipFile(path) as z:
        if z.namelist() != [ref['file'][:-4]]:
            raise ValueError('Unexpected ZIP member in '+ref['file'])
        with z.open(ref['file'][:-4]) as stream:
            if stream.readline().decode('utf-8-sig').rstrip() != ref['header']:
                raise ValueError('Unexpected CSV fields in '+ref['file'])


def fetch(ref):
    name = ref['file']
    if name != Path(name).name or ref['source'] != URL+name:
        raise ValueError('Unexpected PHME source path')
    out = CACHE/name
    mode = 'cached'
    if out.exists():
        validate(out,ref)
    else:
        for attempt in range(3):
            try:
                with tempfile.TemporaryDirectory(dir=CACHE) as work:
                    payload = Path(work)/name
                    with requests.get(ref['source'], timeout=(20,120), stream=True) as response:
                        response.raise_for_status()
                        with payload.open('wb') as handle:
                            for block in response.iter_content(262144):
                                handle.write(block)
                    validate(payload, ref)
                    payload.replace(out)
                mode = 'downloaded'
                break
            except (requests.RequestException, ValueError, zipfile.BadZipFile):
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
    print(mode, name, ref['bytes'], ref['sha256'], flush=True)
    return ref


if __name__=='__main__':
    if CACHE.is_relative_to(ROOT.parent):
        raise SystemExit('Choose a PHME_DATA directory outside the release')
    CACHE.mkdir(exist_ok=True,parents=True)
    expected=json.loads((ROOT/'protocols'/'pcb_inputs.json').read_bytes())
    if len({x['file'] for x in expected}) != 8:
        raise ValueError('Incomplete PHME source manifest')
    with ThreadPoolExecutor(3) as pool:
        rows=list(pool.map(fetch,expected))
    out=ROOT/'field'
    out.mkdir(exist_ok=True)
    (out/'sources.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
