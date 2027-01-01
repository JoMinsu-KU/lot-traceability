"""Build one offline stator evidence viewer from the R2 CSV files, with no network access.
python build_demo.py             # Python 3.10+, standard library only
python build_demo.py --test      # additionally exercise all JS cases with Node 18+
"""
import base64, csv, json, hashlib, shutil, subprocess, sys
from pathlib import Path
from collections import defaultdict

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent/'cross'
OUT=HERE/'stator.html'
def data(name):
    with (ROOT/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)

def address(row):
    time=row['marker']!='order'
    return (row['marker']+':'+(row['seconds'] if time else row['capacity']), int(row['phase']) if time else 0)

def before(m):
    return ''.join(str(k+2) for k in range(5) if m>>k&1) or '-'

def minima(ms):
    k=min(x.bit_count() for x in ms)
    return str(k),'|'.join(sorted(before(x) for x in ms if x.bit_count()==k))

def pack():
    ledger=list(data('ledger'))
    assert [int(row['cup']) for row in ledger]==list(range(1,7))
    truth=[int(row['truth'+str(j)]) for row in ledger for j in range(1,5)]
    assert sum(truth)==284 and sum(t>0 for t in truth)==9
    assert all(int(row['size'])==50 for row in ledger)
    assert all(sum(truth[i::4])==71 for i in range(4))
    ranks=[list(map(int,list(row.values())[1:])) for row in data('ranks')]
    cells=[bytearray(48) for _ in ranks]
    seen=set()
    for row in data('bounds'):
        h=int(row['rank_id']); i=int(row['cup']); j=int(row['output'])
        assert (h,i,j) not in seen
        seen.add((h,i,j))
        l,u=int(row['L']),int(row['U'])
        assert l<=int(row['actual'])<=u and int(row['actual'])==int(ledger[i-1]['truth'+str(j)])
        if j==5:continue
        n=8*(i-1)+2*(j-1)
        cells[h][n:n+2]=bytes([l,u])
    assert len(seen)==30*len(ranks)
    stats=[]
    for values in cells:
        lo=values[::2];hi=values[1::2]
        p=sum(x>0 for x in hi)
        n=sum(x>0 for x in lo)
        w=sum(hi)-sum(lo)
        stats.append((p,n,w,int(p==9),int(n==9),int(w==0)))
    groups={}
    prior={}
    for row in data('inputs'):
        g,f=address(row)
        prior[g,f]=[int(row['prior'+str(j)]) for j in range(1,7)]
        groups.setdefault(g,[])
        assert f==len(groups[g])
        groups[g].append([-1]*32)
    for row in data('cases'):
        g,f=address(row)
        m=int(row['mask']); h=int(row['rank_id'])
        assert row['before']==before(m) and groups[g][f][m]==-1
        assert stats[h]==tuple(int(row[k]) for k in ('possible','required','width','P','N','Q'))
        rank=[]
        for i,x in enumerate(prior[g,f]):
            rank.append(max(x,50*(i+1)-int(row['capacity']),50*i if i and (m>>(i-1))&1 else 0, rank[-1] if i else 0))
        assert rank==ranks[h]
        groups[g][f][m]=h
    assert all(min(ids)>=0 for cases in groups.values() for ids in cases)
    assert sum(len(v)*32 for v in groups.values())==32384
    win={}
    for g,cases in groups.items():
        for j,goal in enumerate('PNQ'):
            win[g,goal]=[sum(stats[ids[m]][3+j] for ids in cases) for m in range(32)]
    check=0
    for row in data('minima'):
        g,f=address(row);j='PNQ'.index(row['goal'])
        ms=[m for m,h in enumerate(groups[g][f]) if stats[h][3+j]]
        assert minima(ms)==(row['k'],row['sets'])
        check+=1
    assert check==3036
    for row in data('fixed'):
        g,_=address(row | {'phase':'0'})
        assert win[g,row['goal']][int(row['mask'])]==int(row['success'])
    for row in data('time_summary'):
        g,_=address(row | {'phase':'0'})
        ms=[m for m,v in enumerate(win[g,row['goal']]) if v==len(groups[g])]
        assert minima(ms)==(row['fixed_k'],row['fixed_sets'])
    def b64(payload):
        return base64.b64encode(payload).decode('ascii')
    index={g:b64(b''.join(h.to_bytes(2,'little') for ids in cases for h in ids)) for g,cases in groups.items()}
    bounds=b64(b''.join(cells))
    return dict(groups=index,bounds=bounds,truth=truth),groups,stats,win

PAGE=r'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Stator · Lot traceability</title>
<style>
*{box-sizing:border-box}body{--ink:#143448;--sub:#506977;--rule:#d6e1e6;--main:#086962;--mint:#dbf1e9;--gold:#fff0cf;--bg:#f2f6f8;margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,-apple-system,"Segoe UI","Malgun Gothic",sans-serif;font-variant-numeric:tabular-nums;word-break:keep-all;overflow-wrap:break-word}
h1,h2,h3,p{margin:0}h1{font-size:clamp(23px,2.6vw,31px);line-height:1.25;letter-spacing:-.045em}h2{font-size:17px;letter-spacing:-.03em}strong{font-weight:700}button,select,input{font:inherit;color:inherit;accent-color:var(--main)}button,select,input[type=number]{background:#fff;border:1px solid #b9cbd4;border-radius:7px;padding:7px 10px;min-height:35px}button,select,label,input[type=range]{cursor:pointer}button{font-size:13px;font-weight:650;transition:background .12s}button:hover{background:#edf7f6;border-color:#158878}button:focus-visible,select:focus-visible,input:focus-visible{outline:3px solid #3479b7;outline-offset:3px}button[aria-pressed=true]{background:var(--ink);border-color:var(--ink);color:white}
[hidden]{display:none!important}.wrap{max-width:1200px;padding:0 24px;margin:auto}.row{display:flex;align-items:center;justify-content:space-between;gap:10px}.line{display:flex;gap:6px;align-items:center;flex-wrap:wrap}.top{background:#102e40;color:white}.brand{display:flex;gap:12px;align-items:center;font-size:12px;letter-spacing:1.4px;font-weight:750}.top>.wrap{height:52px}.mark{display:grid;grid-template-columns:repeat(3,5px);gap:3px;transform:skew(-13deg)}.mark i{height:20px;background:#5cd4bb;border-radius:1px}.mark i:nth-child(2){opacity:.65}.mark i:nth-child(3){opacity:.4}.top button{color:white;min-height:29px;padding:3px 10px;border-color:#527181;background:none}.top button:hover{background:#34576c}.hero{padding:20px 0 16px}.sub{color:var(--sub);font-size:13px}.hero p{margin-top:5px}.hero .line{justify-content:flex-end}.small{font-size:12px}
.layout{display:grid;grid-template-columns:305px minmax(0,1fr);gap:16px}.card{background:white;border:1px solid var(--rule);border-radius:14px;padding:18px;box-shadow:0 2px 4px #062d4204}.step{font-size:11px;font-weight:800;color:var(--main);letter-spacing:1.2px;margin-right:8px}.seg{display:flex;gap:4px;padding:4px;background:#eaf1f5;border-radius:9px;margin:13px 0}.seg button{flex:1;border-color:transparent;background:transparent;min-height:31px;padding:4px 6px}.seg button[aria-pressed=true]{background:white;color:var(--main);border-color:#cedfe2;box-shadow:0 1px 2px #1634430a}
.field{display:block;font-weight:650;font-size:12px;margin:10px 0 4px}select{width:100%}input[type=range]{width:100%;min-width:0;flex:1}input[type=number]{max-width:78px}hr{height:1px;border:0;background:var(--rule);margin:15px 0}.cups{display:grid;grid-template-columns:repeat(5,1fr);gap:5px;margin:10px 0}.cup{border-radius:8px;padding:7px 1px;display:flex;flex-direction:column;gap:4px;align-items:center;border:1px solid var(--rule);font-size:13px;font-weight:700}.cup:has(:checked){background:var(--mint);color:#064f49;border-color:#3b9a8a}.cup input{margin:0;width:16px;height:16px}.link{min-height:27px;padding:2px 8px;font-size:12px}.controls .sub{font-size:12px}.scope{background:#ecf4f6;border-radius:7px;padding:10px;margin-top:12px}.metrics{display:grid;grid-template-columns:repeat(3,1fr);margin:12px 0 13px;padding:11px 0;background:#f6f9fb;border-radius:9px}.metrics div{padding:0 14px}.metrics div+div{border-left:1px solid var(--rule)}.metrics b{font-size:25px;line-height:1.32}.metrics span{display:block;font-size:12px;color:var(--sub);font-weight:650}.metrics em{font-size:12px;font-style:normal;color:var(--sub);margin-left:6px}.matrix{display:grid;grid-template-columns:66px repeat(4,1fr);gap:5px;text-align:center;align-items:stretch}.cell,.heading{display:flex;align-items:center;justify-content:center;position:relative}.heading{font-size:13px;font-weight:650;color:var(--sub)}.heading.selected{border-left:4px solid var(--main);background:#f1f9f5;border-radius:4px;color:var(--main)}.cell{font-weight:680;font-size:16px;border-radius:6px;min-height:39px;line-height:1.15;padding:4px 2px;flex-direction:column}.cell small{font-size:10px;font-weight:500;margin-top:2px}.must{background:var(--mint);color:#00554a}.may{background:var(--gold);color:#774700}.out{background:#f1f4f6;color:#73828e}.dot{width:6px;height:6px;border-radius:50%;background:#194660;display:inline-block}.cell .dot{position:absolute;top:5px;right:6px}.legend{font-size:12px;display:flex;gap:7px 14px;flex-wrap:wrap;margin:12px 0 8px;align-items:center;color:var(--sub)}.legend i:not(.dot){width:13px;height:13px;display:inline-block;border:1px solid #14344820;vertical-align:-2px;border-radius:3px}.legend i{margin-right:5px}.legend span{white-space:nowrap}.status{background:#edf3f7;color:#355764;display:inline-block;font-size:12px;padding:3px 8px;border-radius:5px;font-weight:700}.status.pass{background:var(--mint);color:#075c4c}
.goals{margin-top:16px}.goals header{align-items:baseline}.goals p{margin-top:4px}.grid{display:grid;grid-template-columns:minmax(170px,1.2fr) minmax(170px,.92fr) minmax(185px,1.02fr) minmax(130px,.8fr);gap:10px;align-items:center;padding:10px 0;border-top:1px solid var(--rule)}.grid.only{grid-template-columns:1fr 1fr}.grid.head{border:none;margin-top:4px;color:var(--sub);font-size:12px;font-weight:660}.grid>div{min-width:0}.target{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.tag{display:inline-block;font-weight:800;font-size:12px;line-height:24px;text-align:center;width:24px;color:var(--main);background:#e9f6f3;border-radius:5px}.goalnote{font-size:12px;color:var(--sub);margin-top:3px}.mset{display:flex;flex-wrap:wrap;gap:4px;align-items:center}.mset b{font-size:13px;min-width:33px}.mset button{min-height:31px;font-size:12px;padding:5px 8px}.mset button[aria-pressed=true]{background:var(--main);color:white}.meter{height:6px;border-radius:4px;background:#e8eef1;overflow:hidden;margin-top:4px}.meter i{background:#139280;display:block;height:100%}.hint{display:none}.detail{color:var(--sub);font-size:12px;border-top:1px solid var(--rule);padding-top:10px}footer{padding:15px 0 26px;color:var(--sub);font-size:12px}details{line-height:1.6}summary{font-weight:650;cursor:pointer;color:var(--ink)}details p{margin-top:8px}
@media(max-width:950px){.wrap{padding:0 14px}.layout{grid-template-columns:265px minmax(0,1fr);gap:11px}.card{padding:14px}.hero{align-items:start;flex-direction:column}.hero .line{justify-content:flex-start}.grid{grid-template-columns:1.1fr .95fr 1fr .8fr}.matrix{grid-template-columns:48px repeat(4,1fr)}.metrics div{padding:0 9px}.metrics b{font-size:22px}.cell{font-size:14px}.cell .dot{right:3px;top:3px;width:4px;height:4px}}
@media(max-width:765px){.layout{display:flex;flex-direction:column}.controls .inputs{display:grid;grid-template-columns:1fr 1fr;gap:0 12px}.wide{grid-column:1/-1}.seg{margin-bottom:0}.card{border-radius:11px}.grid,.grid.only{grid-template-columns:1fr 1fr;gap:9px}.grid.head{display:none}.goals header{margin-bottom:9px;display:block}.target-cell,.rate{grid-column:1/-1}.hint{display:block;font-size:11px;color:var(--sub);margin-bottom:4px}.goals .grid{padding:13px 0}.metrics em{display:block;margin:0}.row.matrix-title{flex-wrap:wrap}.heading{font-size:12px}.matrix{gap:3px;grid-template-columns:42px repeat(4,1fr)}.cell{font-size:13px}.legend{gap:6px 10px}.card{padding:13px}.wrap{padding:0 10px}.brand{font-size:11px}.hero{padding:15px 0}.top>.wrap{height:46px}.metrics span{font-size:11px}.metrics div{padding:0 6px}}
@media print{.top,.hero button,footer{display:none}.layout{grid-template-columns:250px 1fr}.card{break-inside:avoid}body{background:white;print-color-adjust:exact}.cell{min-height:33px}.wrap{padding:0}}
</style>
</head>
<body>
<div class="top"><div class="wrap row"><div class="brand"><span class="mark" aria-hidden="true"><i></i><i></i><i></i></span> STATOR &nbsp; / &nbsp; TRACEABILITY</div><button id="lang">English</button></div></div>
<main class="wrap">
<div class="hero row">
<div><h1 id="title"></h1><p class="sub" id="context"></p></div>
<div class="line"><button id="original"></button><button id="only51"></button><button id="only300"></button></div>
</div>
<div class="layout">
<section class="card controls">
<h2><span class="step">01</span><span id="evidence"></span></h2>
<div class="seg"><button id="time"></button><button id="cap"></button></div>
<div class="inputs" id="clock">
<div><label class="field" for="marker" id="markerTxt"></label><select id="marker"></select></div>
<div><label class="field" for="width" id="widthTxt"></label><select id="width"></select></div>
<div class="wide"><label class="field" for="phase" id="phaseTxt"></label>
<div class="row"><input type="range" id="phase" min="0" max="119" value="19" step="1">
<input type="number" min="0" max="119" value="19" id="num" step="1" aria-labelledby="phaseTxt"></div></div>
</div>
<div id="tray" hidden><label class="field" for="limit" id="limitTxt"></label><select id="limit"></select></div>
<div class="sub scope" id="scope"></div>
<hr>
<div class="row"><strong id="obs"></strong><div class="line"><button id="none" class="link"></button><button id="all" class="link"></button></div></div>
<div id="cups" class="cups"></div><p class="sub" id="how"></p>
</section>
<section class="card results">
<div class="row matrix-title">
<h2><span class="step">02</span><span id="matrixTitle"></span></h2>
<label class="line sub small"><input type="checkbox" id="show"><span id="showTxt"></span></label></div>
<div id="metrics" class="metrics" aria-live="polite"></div>
<div class="matrix" id="matrix" role="table" aria-labelledby="matrixTitle"></div>
<div id="legend" class="legend"></div><p class="sub small" id="warning"></p>
</section></div>
<section class="card goals">
<header class="row"><h2><span class="step">03</span><span id="goalTitle"></span></h2><p class="sub" id="apply"></p></header>
<div id="goals"></div><div class="detail" id="explain"></div>
</section>
<footer><details><summary id="fine"></summary><p id="terms"></p></details></footer>
</main>
<script>
"use strict";
const payload=__PACKED_DATA__;
const decode=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
const limits=decode(payload.bounds);
const reference=payload.truth;
const groups={};
const bits=m=>m.toString(2).split('1').length-1;
const names=m=>[2,3,4,5,6].filter(n=>m&(1<<(n-2))).map(n=>"B0"+n);
const entries=Array.from({length:limits.length/48},(_,id)=>{
 const cell=limits.subarray(id*48,id*48+48);
 let possible=0,required=0,width=0;
 for(let i=0;i<24;i++){possible+=Number(cell[2*i+1]>0);required+=Number(cell[2*i]>0);width+=cell[2*i+1]-cell[2*i]}
 return {cell,possible,required,width,ok:[possible===9,required===9,width===0]}
});
const masks=Array.from({length:32},(_,i)=>i);
const smallest=ms=>{
 const n=Math.min(...ms.map(bits));
 return ms.filter(m=>bits(m)===n).sort((a,b)=>names(a).join().localeCompare(names(b).join()));
};
for(const [key,value] of Object.entries(payload.groups)){
 const v=decode(value);
 const offsets=Array.from({length:v.length/64},(_,i)=>{
   const sets=masks.map(m=>{let p=64*i+2*m;return entries[v[p]+256*v[p+1]]});
   return {sets,min:[0,1,2].map(j=>smallest(masks.filter(m=>sets[m].ok[j])))};
 });
 const score=[0,1,2].map(j=>masks.map(m=>offsets.reduce((s,o)=>s+Number(o.sets[m].ok[j]),0)));
 const fixed=score.map(row=>smallest(masks.filter(m=>row[m]===offsets.length)));
 groups[key]={offsets,score,fixed};
}
// UI
const $=id=>document.getElementById(id);
const defaults=()=>({lang:'ko',mode:'time',marker:'arrival',width:120,phase:19,cap:51,mask:0,show:false});
let st=defaults();
const t=(ko,en)=>st.lang==='ko'?ko:en;
const set=(id,ko,en)=>$(id).textContent=t(ko,en);
const option=(v,s)=>'<option value="'+v+'">'+s+'</option>';
const mark=(id,status)=>$(id).setAttribute('aria-pressed',status?'true':'false');
function labels(){
 document.documentElement.lang=st.lang;
 set('lang','English','한국어');
 set('title','어떤 비움 기록이 필요한가?','Which empty-tray records are needed?');
 set('context','고정자 조립 시뮬레이션  ·  컵 6개 × 50장  /  코어 4개 × 71장  /  잔량 16장','Stator simulation  ·  6 cups × 50 sheets  /  4 cores × 71 sheets  /  16 left on the tray');
 set('original','기본 조건','Reset example');set('only51','용량 51장 사례','51-sheet example');set('only300','주문 정보만','Order bins only');
 set('evidence','조사에 사용할 기록','Available evidence');
 set('time','시각 기록','Timing');set('cap','용량 가정','Capacity');
 set('markerTxt','컵 투입 시각 기준','Admission marker');set('widthTxt','시간 해상도','Time bin');
 $('marker').innerHTML=option('on_bed',t('트레이에 놓임','Deposition'))+option('arrival',t('소비 지점 도착','Arrival'));
 $('width').innerHTML=[60,120,300].map(n=>option(n,n+t('초',' s'))).join('');
 set('limitTxt','가정한 트레이 용량','Assumed tray capacity');
 $('limit').innerHTML=Object.keys(groups).filter(k=>k.startsWith('order:')).map(k=>+k.split(':')[1]).sort((a,b)=>a-b).map(n=>option(n,n===300?t('300장 · 제한 없음','300 sheets · nonbinding'):n+t('장',' sheets'))).join('');
 set('none','해제','None');set('all','전체','All');
 $('cups').innerHTML=[2,3,4,5,6].map(n=>'<label class="cup"><input id="c'+n+'" type="checkbox" aria-label="'+t('개봉 직전 비움 확인 ','Empty before ')+'B0'+n+'">B0'+n+'</label>').join('');
 for(let n=2;n<=6;n++)$('c'+n).onchange=()=>{st.mask^=1<<(n-2);draw()};
 set('how','체크한 컵을 열기 직전에 트레이가 비었다고 확인합니다. 체크하지 않은 경계는 상태를 모릅니다.','A check certifies zero stock just before that cup opens. Unchecked boundaries are unknown.');
 set('matrixTitle','컵에서 코어로 들어간 장수','Sheets from each cup to each core');
 set('showTxt','기준 장수 표시','Reference counts');
 $('legend').innerHTML=[['must','필수','Required'],['may','가능하지만 미확정','Possible, optional'],['out','배제','Excluded'],['dot','기준 연결','Reference link']].map(a=>'<span><i class="'+a[0]+'"></i>'+t(a[1],a[2])+'</span>').join('');
 set('warning','범위는 하한–상한입니다. 각 셀의 극값은 서로 다른 이력에서 성립할 수 있습니다. 폭 합계는 출하 24셀만 집계합니다.','Each range gives a cell minimum and maximum, possibly from different histories. Width sums cover the 24 shipped cells only.');
 set('goalTitle','목표별 최소 비움 관측','Minimum records by objective');
 set('apply','조합을 누르면 현재 선택을 교체합니다.','Select any combination to replace the current checks.');
 set('fine','자료와 계산 조건  ·  R2','Data and assumptions  ·  R2');
 set('terms','동일한 모의 운전 1건을 재분석했습니다. 손실과 재작업이 없고, 컵을 통째로 순서대로 열며, 연속 개봉과 임의 인출이 가능합니다. 기준 이력은 연결 9개의 참값을 제공합니다. 관측 조합 32개와 시각 960조건, 별도 용량 52조건을 짝지은 32,384건의 셀 범위를 조회합니다. 시간 위상은 공통 시계에 더한 정수 초 단위 오프셋이며 빈도는 현장 확률이 아닙니다. 용량은 실측값이 아닙니다. 자료는 cross 폴더의 원장, 개봉 순위, 수량 범위와 조합 결과입니다.','One simulated run. Whole cups are admitted in order, with consecutive admissions, arbitrary withdrawals and no loss or rework. The reference run supplies nine positive links. Each of 32 observation subsets was evaluated at 960 timing settings and 52 separate hypothetical capacities, yielding 32,384 cases. Phase is the offset in integer seconds added to both clocks. Offset frequencies are not field probabilities. Results are embedded from the ledger, opening ranks, bounds and subsets in the cross directory.');
}
function choices(ms){
 const k=bits(ms[0]);
 return '<div class="mset"><b>'+k+t('건','')+'</b>'+ms.map(m=>'<button data-mask="'+m+'" aria-pressed="'+(st.mask===m)+'">'+(names(m).join(' + ')||t('관측 없음','None'))+'</button>').join('')+'</div>'
}
function draw(){
 const time=st.mode==='time',id=time?st.marker+':'+st.width:'order:'+st.cap;
 const group=groups[id],offset=group.offsets[time?st.phase:0],row=offset.sets[st.mask],base=offset.sets[0];
 mark('time',time);mark('cap',!time);$('clock').hidden=!time;$('tray').hidden=time;
 $('marker').value=st.marker;$('width').value=st.width;$('limit').value=st.cap;
 for(const name of ['phase','num']){$(name).max=st.width-1;$(name).value=st.phase}
 set('phaseTxt','시간 위상  ·  0–'+(st.width-1)+'초','Clock phase  ·  0–'+(st.width-1)+' s');
 if(time)set('scope','투입과 인출을 같은 시간 단위로 묶습니다. 같은 구간 안의 순서는 가리고 용량은 제한하지 않습니다.','Admissions and picks share one clock. Within-bin order is hidden. Capacity does not bind.');
 else set('scope','개봉한 주문과 순서만 남깁니다. 상세 시각은 쓰지 않으며 300장은 총 공급량과 같습니다.','Only opening order and order bins remain. Fine timing is hidden. Total supply is 300 sheets.');
 set('obs','비움 관측 '+bits(st.mask)+' / 5','Checks '+bits(st.mask)+' / 5');
 for(let n=2;n<=6;n++)$('c'+n).checked=!!(st.mask&(1<<(n-2)));
 $('show').checked=st.show;
 const metric=(label,k)=>'<div><span>'+label+'</span><b>'+row[k]+'</b><em>'+t('미관측 ','None ')+base[k]+'</em></div>';
 $('metrics').innerHTML=metric(t('가능 연결','Possible links'),'possible')+metric(t('필수 연결','Required links'),'required')+metric(t('폭 합계 (장)','Width (sheets)'),'width');
 let html='<div></div>'+[1,2,3,4].map(n=>'<div role="columnheader" class="heading">C'+n+'</div>').join('');
 for(let i=0;i<6;i++){
    html+='<div role="rowheader" class="heading '+(i&&(st.mask&(1<<(i-1)))?'selected':'')+'">B0'+(i+1)+'</div>';
    for(let j=0;j<4;j++){
      const p=4*i+j,l=row.cell[2*p],u=row.cell[2*p+1],r=reference[p];
      const msg='B0'+(i+1)+' → C'+(j+1)+'   '+l+'–'+u+'  ·  '+t('기준 ','Ref ')+r;
      html+='<div role="cell" class="cell '+(l?'must':u?'may':'out')+'" aria-label="'+msg+'" title="'+msg+'">'+(r?'<i class="dot"></i>':'')+(l===u?l:l+'–'+u)+(st.show?'<small>'+t('기준 ','Ref ')+r+'</small>':'')+'</div>';
    }
 }
 $('matrix').innerHTML=html;
 const labelA=time?t('현재 위상에서 최소','This phase'):t('이 용량에서 최소','At this capacity');
 const labelB=t('모든 위상에 공통인 최소','One set for every phase');
 const labelC=t('현재 선택으로 충족한 위상','Phases passing with selection');
 const style='grid'+(time?'':' only');
 let result='<div class="'+style+' head"><div>'+t('목표와 현재 상태','Objective and status')+'</div><div>'+labelA+'</div>'+(time?'<div>'+labelB+'</div><div>'+labelC+'</div>':'')+'</div>';
 const items=[
 [t('추가 후보 배제','Exclude extras'),t('가능한 연결이 기준 9개뿐','Only the nine reference links are possible')],
 [t('기준 연결 입증','Prove presence'),t('기준 연결 9개가 모두 필수','All nine reference links are required')],
 [t('출하 수량 확정','Fix quantities'),t('모든 셀의 하한과 상한이 같음','All 24 shipped counts are fixed')]
 ];
 items.forEach(([title,desc],j)=>{
   const score=group.score[j][st.mask];
   result+='<div class="'+style+'"><div class="target-cell"><div class="target"><span class="tag">'+'PNQ'[j]+'</span><strong>'+title+'</strong><span class="status '+(row.ok[j]?'pass':'')+'">'+(row.ok[j]?t('충족','Met'):t('미충족','Open'))+'</span></div><p class="goalnote">'+desc+'</p></div><div><span class="hint">'+labelA+'</span>'+choices(offset.min[j])+'</div>';
   if(time)result+='<div><span class="hint">'+labelB+'</span>'+choices(group.fixed[j])+'</div><div class="rate"><span class="hint">'+labelC+'</span><b>'+score+' / '+st.width+'</b><div class="meter"><i style="width:'+score*100/st.width+'%"></i></div></div>';
   result+='</div>';
 });
 $('goals').innerHTML=result;
 if(time)set('explain','현재 위상의 최소 조합은 위상을 확인한 뒤 고릅니다. 공통 조합은 같은 시각 기준과 해상도의 모든 위상에서 목표를 충족합니다. 각 버튼은 별도의 최소 조합이며 건수는 전체 선택 수입니다.','The first minimum can be chosen after observing the phase. A fixed choice covers every phase at the selected marker and bin size. Each button is one complete alternative. Counts are total observations.');
 else set('explain','세 목표를 따로 최소화합니다. 필수 연결이 9개여도 다른 후보가 남을 수 있습니다. 같은 목표의 여러 버튼은 서로 다른 최소 조합입니다.','Each objective is minimized separately. Nine required links can coexist with extra candidates. Multiple buttons show alternative minimum sets.');
}
function reset(mode,cap){
 st={...defaults(),lang:st.lang,mode,cap};draw();
}
$('original').onclick=()=>reset('time',51);$('only51').onclick=()=>reset('cap',51);$('only300').onclick=()=>reset('cap',300);
$('cap').onclick=()=>{st.mode='cap';draw()};$('time').onclick=()=>{st.mode='time';draw()};
$('marker').onchange=e=>{st.marker=e.target.value;draw()};
$('width').onchange=e=>{st.width=+e.target.value;st.phase=Math.min(st.phase,st.width-1);draw()};
$('phase').oninput=e=>{st.phase=+e.target.value;draw()};
$('num').onchange=e=>{st.phase=Math.min(st.width-1,Math.max(0,Math.round(Number(e.target.value)||0)));draw()};
$('num').onkeydown=e=>{if(e.key==='Enter')e.target.blur()};
$('limit').onchange=e=>{st.cap=+e.target.value;draw()};
$('show').onchange=e=>{st.show=e.target.checked;draw()};
$('none').onclick=()=>{st.mask=0;draw()};$('all').onclick=()=>{st.mask=31;draw()};
$('goals').onclick=e=>{if(e.target.dataset.mask!==undefined){st.mask=+e.target.dataset.mask;draw()}};
$('lang').onclick=()=>{st.lang=t('en','ko');labels();draw()};
labels();draw();
</script>
</body>
</html>
'''

def test(html,groups,stats,win):
    from html.parser import HTMLParser
    class Page(HTMLParser):
        ids=[]
        def handle_starttag(self,t,attrs):
            assert not any(k in ('src','href','action') for k,v in attrs)
            for k,v in attrs:
                if k=='id':
                    assert v not in self.ids
                    self.ids.append(v)
    doc=Page()
    doc.feed(html)
    checker=hashlib.sha256()
    for g,cases in groups.items():
        for ids in cases:
            for i in ids:
                checker.update(bytes(str(list(stats[i])).replace(' ',''),'ascii'))
        for goal in 'PNQ':checker.update(bytes(str(win[g,goal]).replace(' ',''),'ascii'))
    init="""const assert=require('node:assert/strict'),crypto=require('node:crypto');
const nodes={};for(const id of IDS.concat(['c2','c3','c4','c5','c6']))nodes[id]={setAttribute(k,v){this[k]=v}};
const document={getElementById(id){assert(id in nodes,id);return nodes[id]},documentElement:{}};
""".replace('IDS',json.dumps(doc.ids))
    assertions=r"""
const hh=crypto.createHash("sha256");
for(const [key,group] of Object.entries(groups)){
 for(const offset of group.offsets){
  for(const row of offset.sets)hh.update(JSON.stringify([row.possible,row.required,row.width,...row.ok.map(Number)]));
  for(let j=0;j<3;j++)assert(offset.min[j].every(m=>offset.sets[m].ok[j]));
 }
 for(const arr of group.score)hh.update(JSON.stringify(arr));
 for(let j=0;j<3;j++)assert(group.fixed[j].every(m=>group.score[j][m]===group.offsets.length));
}
assert.equal(hh.digest("hex"),'DIGEST');
assert.equal(st.phase,19);assert.equal(st.marker,'arrival');
assert.deepEqual(groups['arrival:120'].offsets[19].min,[[10],[0],[10]]);
assert.deepEqual(groups['arrival:120'].fixed,[[11],[0],[27]]);
assert.equal(($('matrix').innerHTML.match(/role="cell"/g)||[]).length,24);
$('only51').onclick();
assert.deepEqual(groups['order:51'].offsets[0].min,[[11],[0],[27]]);
assert.equal(st.mode,'cap');
$('goals').onclick({target:{dataset:{mask:"27"}}});assert.equal(st.mask,27);
$('all').onclick();assert.equal(st.mask,31);$('none').onclick();assert.equal(st.mask,0);
$('c2').onchange();assert.equal(st.mask,1);
$('lang').onclick();assert.equal(st.lang,'en');
$('time').onclick();$('width').onchange({target:{value:"300"}});
$('marker').onchange({target:{value:"on_bed"}});
$('phase').oninput({target:{value:"192"}});
assert.deepEqual(groups['on_bed:300'].offsets[192].min[1],[2,4,8]);
$('num').onchange({target:{value:"400"}});assert.equal(st.phase,299);
$('width').onchange({target:{value:"60"}});assert.equal(st.phase,59);
$('only300').onclick();assert.equal(st.cap,300);$('original').onclick();assert.equal(st.phase,19);
console.log('PASS: 32,384 results, 58 groups, minima, coverage and UI smoke checks.');
""".replace('DIGEST',checker.hexdigest())
    js=html.split('<script>')[1].split('</script>')[0]
    if not shutil.which('node'):raise SystemExit('Optional JS tests require Node.js 18+')
    res=subprocess.run(['node','-'],input=(init+js+assertions).encode(),capture_output=True)
    if res.returncode:raise RuntimeError(res.stderr.decode(errors='replace')[-1500:])
    print(res.stdout.decode().strip())

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable Python assertions')
    values,groups,stats,win=pack()
    html=PAGE.replace('__PACKED_DATA__',json.dumps(values,separators=(',',':')))
    if '--test' in sys.argv:test(html,groups,stats,win)
    OUT.write_bytes(html.encode('utf8'))
    print(OUT.name,OUT.stat().st_size,hashlib.sha256(OUT.read_bytes()).hexdigest())

