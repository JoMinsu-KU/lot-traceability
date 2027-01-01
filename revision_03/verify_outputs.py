"""Verify article files in an external output folder. Standard library only."""
from pathlib import Path
import argparse
import hashlib
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory',type=Path)
output = parser.parse_args().directory
manifest = Path(__file__).with_name('article.sha256')
expected = {line.split()[1]:line.split()[0] for line in manifest.read_text().splitlines()}
names = ({f'Table{i}.csv' for i in range(1,6)} |
         {f'TableS{i}.csv' for i in range(1,10)} |
         {f'Fig{i}.pdf' for i in range(1,6)})
if set(expected) != names:
    raise SystemExit('Invalid output manifest')
failed=[]
for name, digest in expected.items():
    f=output/name
    if not f.is_file():
        failed.append(name)
        print('MISSING',name)
        continue
    b=f.read_text('utf-8-sig').encode('utf-8') if f.suffix=='.csv' else f.read_bytes()
    if hashlib.sha256(b).hexdigest()!=digest:
        failed.append(name)
        print('MISMATCH',name)
    else:
        print('PASS',name)
if failed:
    if any(n.endswith('.pdf') for n in failed):
        print('For exact PDF comparison use the documented pip environment and FreeType build.')
    sys.exit(1)
print('PASS. All 14 numerical tables and five figure PDFs match.')
