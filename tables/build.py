"""Extract the five manuscript tables from the distributed full-precision results."""
import argparse
import csv
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CROSS = 'revision_02/cross/'
OUT = ROOT / 'tables'


def read(name):
    with (ROOT / name).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def fields(rows, names):
    return [{k: row[k] for k in names.split()} for row in rows]


def tables():
    yield 'Table1.csv', read('revision_01/tables/Table1.csv')
    lookup = {r['before']: r for r in read(CROSS + 'cases.csv')
              if r['marker'] == 'order' and r['capacity'] == '300'}
    assert len(lookup) == 32
    chosen = ['-', '3', '5', '6', '25', '35', '235', '2345', '2356', '23456']
    subset = fields((lookup[k] for k in chosen), 'before k possible required width')
    for row in subset:
        key = row['before']
        row['before'] = 'none' if key == '-' else ' '.join('B0'+c for c in key)
    yield 'Table2.csv', subset
    # Expand the shared 60-second line to one row per marker and goal.
    timing = read(CROSS + 'time_summary.csv')
    assert len(timing) == 18
    for row in timing:
        assert sum(int(row['k'+str(k)]) for k in range(6)) == int(row['n'])
    yield 'Table3.csv', sorted(timing, key=lambda r: (int(r['seconds']), r['marker']=='arrival'))
    sizes = {50, 51, 54, 58, 70, 71, 79, 100, 300}
    capacity = [r for r in read(CROSS+'capacity_summary.csv') if int(r['capacity']) in sizes]
    assert len(capacity) == len(sizes)
    yield 'Table4.csv', fields(capacity, 'capacity possible required width P N Q')
    # The schedule comparison was Table 4 in the preceding analysis.
    yield 'Table5.csv', fields(read('revision_01/tables/Table4.csv'),
                              'k uniform even greedy DP gap median maximum wins ties')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check without rewriting the files')
    opts = parser.parse_args()
    for name, rows in tables():
        out = io.StringIO(newline='')
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        data = out.getvalue().encode('utf-8')
        if opts.check:
            if (OUT / name).read_bytes() != data:
                raise ValueError('Unexpected contents in '+name)
        else:
            (OUT / name).write_bytes(data)
        print(name, len(rows), 'rows')

