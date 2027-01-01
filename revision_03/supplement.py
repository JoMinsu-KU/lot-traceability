"""Calculate the nine supplementary tables from an analysis tree.

Called by revision_03/reproduce.py after regenerating the local PCB data.
Only column headings and comparison values are read from the Markdown guide.
"""
from pathlib import Path
import csv
import itertools as it
import hashlib
import statistics as st
from bisect import bisect_left, bisect_right
from functools import cache
import sys
import json
import re
import numpy as np

if not __debug__:
    raise SystemExit("Do not use -O")

root=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
audit={'sha256_inputs':{}}
diag={}
def path(name):
    p=root/name
    if name not in audit['sha256_inputs']:
        audit['sha256_inputs'][name]=hashlib.sha256(p.read_bytes()).hexdigest()
    return p

def rows(name):
    with path(name).open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)

def data(name):
    return json.loads(path(name).read_text(encoding='utf-8-sig'))

def cross(name):
    return rows('revision_02/cross/'+name+'.csv')

def mask_set(s):
    return ''.join(str(i+2) for i in range(5) if s&(1<<i)) or '-'

def minima(masks):
    k=min(m.bit_count() for m in masks)
    return [mask_set(m) for m in sorted(masks) if m.bit_count()==k]

def s1():
    masks={int(r['rank_id']):int(r['mask']) for r in cross('cases') if r['marker']=='order' and int(r['capacity'])==300}
    assert set(masks.values())==set(range(32))
    matrix={m:[] for m in masks.values()}
    for r in cross('bounds'):
        rid=int(r['rank_id'])
        if rid in masks and int(r['output'])<=4:
            t,lo,hi=(int(r[z]) for z in ['actual','L','U'])
            assert lo<=t<=hi
            matrix[masks[rid]].append((int(r['cup']),t,lo,hi))
    assert all(len(cells)==24 for cells in matrix.values())
    out=[]
    for cup,name in [(1,'B01'),(2,'B02'),(None,'All cups')]:
        group=[set(),set(),set()]
        for m,cells in matrix.items():
            selected=[x[1:] for x in cells if cup is None or x[0]==cup]
            if all(t or not hi for t,lo,hi in selected):group[0].add(m)
            if all(not t or lo for t,lo,hi in selected):group[1].add(m)
            if all(lo==hi for t,lo,hi in selected):group[2].add(m)
        out.append([name,*['|'.join(minima(g)) for g in group]])
    diag['S1_bound_cells']=sum(map(len,matrix.values()))
    return out

def s2():
    hit={m:set() for m in range(32)}
    seen=set()
    for r in cross('cases'):
        if (r['marker'],r['seconds'],r['capacity'])!=('arrival','120','300'):continue
        m,i=int(r['mask']),int(r['phase'])
        assert (m,i) not in seen and 0<=i<120
        seen.add((m,i))
        assert (int(r['width'])==0)==bool(int(r['Q']))
        if int(r['Q']):hit[m].add(i)
    assert len(seen)==32*120
    a=['Offsets covered when the alignment is known at selection']
    b=['Offsets covered by the best fixed set']
    for k in range(5):
        chosen=[s for m,s in hit.items() if m.bit_count()<=k]
        a.append(len(set.union(*chosen)));b.append(max(map(len,chosen)))
    diag['S2_offsets_times_subsets']=len(seen)
    return [a,b]

@cache
def schedules():
    cases=data('revision_01/validation/schedules.json')
    keyed={int(s['seed']):s for s in cases}
    assert len(cases)==len(keyed)==480
    return keyed

def s3():
    cases=schedules()
    result=[]
    for i,reg in enumerate(['baseline','similar','large','small']):
        sample=[s for s in cases.values() if s['regime']==reg]
        s=[q for e in sample for q in e['s']]
        d=[q for e in sample for q in e['d'][:-1]]
        a,b,c,e=min(s),max(s),min(d),max(d)
        for n,rep in it.product([12,30,60],range(40)):
            seed=1700000+100000*i+100*n+rep
            actual=cases[seed]
            rng=np.random.default_rng(seed)
            supply=rng.integers(a,b+1,n).tolist()
            remaining=sum(supply)
            demand=[]
            while remaining:
                demand.append(min(remaining,int(rng.integers(c,e+1))))
                remaining-=demand[-1]
            assert (actual['regime'],actual['s'],actual['d'])==(reg,supply,demand)
        result.append([i,reg.title()+(' cups' if i>=2 else ''),f'{a}-{b}',f'{c}-{e}'])
    diag['S3_seeded_schedules']=len(cases)
    return result

def links(s,d,cuts):
    # A lot reaches orders starting from its first and ending with the next
    # verified depletion or an earlier joint order/supply boundary.
    supplies=[0,*it.accumulate(s)]
    orders=list(it.accumulate(d))
    ends=sorted({supplies[k] for k in cuts}|(set(supplies)&set(orders)))
    return sum(1+bisect_left(orders,ends[bisect_right(ends,v)])-bisect_right(orders,v)
               for v in supplies[:-1])

def s4():
    cases=schedules()
    gap={(pct,c):[] for pct in [10,25] for c in ['Greedy','Rank','Volume']}
    proof={(int(x['case']),int(x['k'])):int(x['integer'])
           for x in rows('revision_03/evidence/policy_certificates.csv') if x['series']=='stress'}
    assert len(proof)==960
    for r in rows('revision_01/validation/stress.csv'):
        seed,pct,k=int(r['seed']),int(r['pct']),int(r['k'])
        c=cases[seed]
        scores={}
        assert k==max(2,round((len(c['s'])-1)*pct/100))
        for lab,key,col in [('DP','optimal','best'),('Greedy','greedy','greedy'),('Rank','rank','even'),('Volume','volume','volume')]:
            cuts=list(map(int,r[key+'_cuts'].split()))
            assert len(set(cuts))==k and all(0<t<len(c['s']) for t in cuts)
            scores[lab]=links(c['s'],c['d'],cuts)
            assert scores[lab]==int(r[col]), (lab,seed,pct,scores[lab],r[col])
        assert scores['DP']==proof.pop((seed,k))
        for lab in ['Greedy','Rank','Volume']:
            gap[pct,lab].append(scores[lab]-scores['DP'])
    assert not proof
    assert all(len(g)==480 and min(g)>=0 for g in gap.values())
    diag['S4_policy_evaluations']=960*4
    return [[f'{p}%',lab,len(g)-g.count(0),g.count(0),f'{st.median(g):g}',max(g)] for (p,lab),g in gap.items()]

def s5():
    counts={(side,w):[0,0,0] for side in ('male','female') for w in (1,5,10)}
    n=0
    for r in rows('runs/hinge_cells.csv'):
        a=counts[r['side'],int(r['width'])]
        v,h,l=[int(r[k]) for k in ('truth','hi','lo')]
        assert l<=v<=h
        for j,t in enumerate([v,h,l]):a[j]+=int(t>0)
        n+=1
    diag['S5_hinge_cells']=n
    return [[s.title(),w,*g] for (s,w),g in counts.items()]

def s6():
    projection=list(rows('revision_01/field/projection.csv'))
    hist=list(rows('revision_02/fields/aoi_board_histograms.csv'))
    aoi=list(rows('revision_02/fields/aoi_bounds.csv'))
    out=[]
    for key,lab in [('PFC','Panel, board, position'),('PF','Panel, board'),('PC','Panel, position'),('P','Panel')]:
        spi=hi=lo=0
        for split in ['training','testing']:
            p,=[r for r in projection if r['part']==split and r['query']=='Bad' and r['panel']=='1'
                and r['group']==('1' if 'F' in key else '8') and int(r['component'])==int('C' in key)]
            a,=[r for r in aoi if r['key']==key and r['split']==split]
            h=[r for r in hist if r['key']==key and r['split']==split]
            assert sum(int(x['boards']) for x in h if int(x['hi'])>0)==int(a['possible'])
            assert sum(int(x['boards']) for x in h if int(x['lo'])>0)==int(a['required'])
            assert int(a['reference'])==int(p['truth_boards'])
            spi+=int(p['possible_boards']);hi+=int(a['possible']);lo+=int(a['required'])
        out.append([lab,*[f'{x:,}' for x in [spi,hi,lo]]])
    diag['S6_splits_times_keys']=8
    return out

def s7():
    mask=list(rows('revision_03/evidence/mask_histograms.csv'))
    out=[]
    for key in ['1234','1346','2346']:
        h=[(int(r['size']),int(r['tagged']),int(r['groups'])) for r in mask if r['digits']==key]
        n=sum(s*f for s,t,f in h)
        tagged=sum(t*f for s,t,f in h)
        assert n==802 and tagged==132
        u=sum(s*s*f for s,t,f in h)/n
        v=sum(s*t*f for s,t,f in h)/tagged
        hi=sum(s*f for s,t,f in h if t)
        lo=sum(s*f for s,t,f in h if t==s)
        out.append([key,f'{u:.2f}',f'{v:.2f}',hi,lo])
    diag['S7_groupings']=len(out)
    return out

def s8():
    obs=list(rows('revision_01/ocel/change_results.csv'))
    n=data('revision_01/ocel/change_audit.json')['dated_n']
    result=[]
    t=[]
    for key,lab in [('both','Both changes'),('first_only','First only'),('second_only','Second only'),
                    ('neither','Neither'),('scan_day','Scan day only')]:
        r=sorted([row for row in obs if row['retained']==key],key=lambda x:int(x['window']))
        assert [int(x['window']) for x in r]==[0,1,2]
        assert all(int(x['known'])==n and int(x['possible'])+1==int(x['upper_with_undated']) for x in r)
        k=[int(x['possible']) for x in r]
        if key=='both':
            t=[int(x['true']) for x in r]
            assert t==k and sum(t)==n
        if key=='first_only':assert k==[t[0],n-t[0],n-t[0]]
        if key=='second_only':assert k==[n-t[2],n-t[2],t[2]]
        if key=='neither':assert k==[n]*3
        result.append([lab,*k])
    diag['S8_dated_scans']=n
    diag['S8_note']='Scan-day row checked against regenerated cohort counts. Other rows recomputed from the three window sizes.'
    return result


def s9():
    # An independent prefix test. To avoid cup i in order j, maximize its use
    # before j, then check the remaining stock of every other cup at each
    # prefix of j. The tightest prefix can only end at a receipt or order end.
    refs={(int(row['reference_cup'])-1,int(row['order'])-1) for row in rows('revision_02/method/picks.csv')}
    assert len(refs)==9
    @cache
    def must_use_all(rank):
        for i,j in refs:
            a=71*j
            b=a+71
            before=max(0,min(50,a-rank[i]))
            if all(50*bisect_left(rank,z)-50+before>=z
                   for z in (*rank,b) if max(rank[i],a)<z<=b):
                return False
        return True
    @cache
    def good(earliest):
        return frozenset(m for m in range(32)
                         if must_use_all(tuple(it.accumulate(
                         (50*i if i and (m>>(i-1))&1 else v for i,v in enumerate(earliest)),max))))
    clock={(x['marker'],int(x['phase'])):tuple(int(x['prior'+str(i)]) for i in range(1,7))
           for x in cross('inputs') if x['seconds']=='300' and x['marker']!='order'}
    assert len(clock)==600
    observed={(r['marker'],int(r['capacity'])):r for r in rows('revision_03/joint/joint_summary.csv')
              if r['seconds']=='300' and r['goal']=='N'}
    assert len(observed)==104
    result=[]
    for name,caps in [('50-53',range(50,54)),('54',[54]),('55-57',range(55,58)),
                      ('58-100 and 300',[*range(58,101),300])]:
        strata=set()
        for cap in caps:
            cells=[]
            fixed=None
            for marker in ['on_bed','arrival']:
                G=[good(tuple(max(r,50*(i+1)-cap) for i,r in enumerate(clock[marker,phase])))
                   for phase in range(300)]
                n=sum(0 in g for g in G)
                best=minima(frozenset.intersection(*G))
                x=observed.pop((marker,cap))
                assert n==int(x['k0']) and best==x['fixed_sets'].split('|')
                if fixed is not None:assert best==fixed
                fixed=best
                cells.append(n)
            strata.add((*cells,', '.join(fixed[:-1])+' or '+fixed[-1] if len(fixed)>1 else fixed[0]))
        assert len(strata)==1
        result.append([name,*strata.pop()])
    assert not observed
    diag['S9_marker_capacity_pairs']=104
    diag['S9_offset_subset_N_decisions']=104*300*32
    return result


def norm(value):
    return re.sub(r'\s+',' ',str(value)).strip().replace('–','-').replace('−','-')


def cells(line):
    return [norm(t) for t in line.strip('|').split('|')]


guide = (root/'revision_03/guide/Online_Resource_1.md').read_text(encoding='utf8')
reference = [b.splitlines() for b in guide.split('\n\n') if b.startswith('|')]
assert len(reference) == 9
for k, fn in enumerate((s1,s2,s3,s4,s5,s6,s7,s8,s9),1):
    body = [[norm(x) for x in r] for r in fn()]
    table = reference[k-1]
    if body != [cells(t) for t in table[2:]]:
        raise ValueError(f'Failed comparison with the supplement, Table S{k}')
    with (out/f'TableS{k}.csv').open('w',encoding='utf8',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(cells(table[0]))
        w.writerows(body)
    print(f'Table S{k}: {len(body)} rows checked')
