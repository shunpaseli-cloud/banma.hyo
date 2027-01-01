#!/usr/bin/env python3
"""追加の影2種の夜の精算。実際の賭け金（見送り0円、3頭600円、4頭2,400円）で集計する。"""
import sys, os, json, csv, argparse, pathlib, subprocess, fcntl, traceback
from datetime import datetime
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from added_shadows_save import ROOT, OPS, JST, LAYERS, now, iso, rcsv, wjson, wcsv, box, bstr, sha, band

KINDS = {'graded_conf_filter':'shadow_graded_conf_filter','rain_slow_4box':'shadow_rain_slow_4box_hist'}
FETCH = os.environ.get('BANMA_FETCH_RESULTS','/workspace/banma_scripts/fetch_banei_results.py')
LEDGER = ['date','system','race_id','layer','box','stake_yen','hit','pay','zero','n_in_top3']

def official_map(res, DN):
    out = {}
    for r in res.get('races',[]):
        if not r: continue
        rid = f"{DN}-R{int(r['race_no']):02d}"
        if r.get('status') != '確定' or not r.get('三連単'): out[rid]=None; continue
        pays=[(frozenset(int(x) for x in p['組合せ'].split('-')),int(p['払戻円'])) for p in r['三連単']]
        top=frozenset(int(h['馬番']) for h in (r.get('top3') or []))
        out[rid]={'pays':pays,'top3':top | frozenset().union(*[c for c,_ in pays]),'deadheat':len(pays)>1}
    return out

def judge(o,b):
    hp=[y for c,y in o['pays'] if (c == b if len(b)==3 else c <= b)]
    hit=int(bool(hp)); k=len(b & o['top3'])
    return {'hit':hit,'pay':sum(hp),'zero':int(not hit and not o['deadheat'] and k==0),
            'zero_including_deadheat':int(k==0),'n_in_top3':k}

def agg(rs, prefix=''):
    n=len(rs)
    def get(r,k): return int(r[prefix+k])
    hits=sum(get(r,'hit') for r in rs)
    stake=sum(get(r,'stake_yen') for r in rs)
    pay=sum(get(r,'pay') for r in rs)
    bets=sum(get(r,'stake_yen')>0 for r in rs)
    top=sorted(rs,key=lambda r:get(r,'pay'),reverse=True)[3:]
    ts=sum(get(r,'stake_yen') for r in top); tp=sum(get(r,'pay') for r in top)
    return {'races':n,'bet_races':bets,'skipped_races':n-bets,'hits':hits,
            'hit_rate_pct':round(100*hits/bets,2) if bets else None,
            'hit_rate_all_races_pct':round(100*hits/n,2) if n else None,
            'stake_yen':stake,'return_yen':pay,'roi_pct':round(100*pay/stake,2) if stake else None,
            'zero':sum(get(r,'zero') for r in rs),
            'zero_including_deadheat':sum(get(r,'zero_including_deadheat') for r in rs),
            'roi_ex_top3_pct':round(100*tp/ts,2) if ts else None}

def summarize(rs):
    def group(x): return {'shadow':agg(x),'prod_same_races':agg(x,'prod_')}
    out={'layers':{'total':group(rs)}}
    for l in LAYERS: out['layers'][l]=group([r for r in rs if r['layer']==l])
    bands=[]
    for r in rs:
        if r['moisture_band'] not in bands: bands.append(r['moisture_band'])
    out['moisture_bands']={b:group([r for r in rs if r['moisture_band']==b]) for b in bands}
    out['changed_or_skipped']={}
    for action in ['見送り','4頭BOX']:
        x=[r for r in rs if r['decision']==action]
        if x: out['changed_or_skipped'][action]=group(x)
    return out

def settle_day(D, kind, races, official):
    rows=[]; pending=[]
    for r in races:
        rid=r['race_id']; o=official.get(rid)
        if o is None: pending.append(rid); continue
        b=box(r['box']); pb=box(r['prod_box']); st=int(r['stake_yen'])
        if len(pb)!=3: raise ValueError(f'{rid}: invalid production box')
        expected={0:0,3:600,4:2400}
        if len(b) not in expected or expected[len(b)]!=st: raise ValueError(f'{rid}: box/stake mismatch')
        p=judge(o,pb)
        j=judge(o,b) if st else {'hit':0,'pay':0,'zero':0,'zero_including_deadheat':0,'n_in_top3':0}
        row={'date':D,'system':KINDS[kind],'race_id':rid,'layer':r['layer'],'decision':r['decision'],
             'moisture_pre_start':r.get('moisture_pre_start',''),'moisture_band':r.get('moisture_band') or band(r.get('moisture_pre_start')),
             'box':bstr(b),'stake_yen':st,**j,'prod_box':bstr(pb),'prod_stake_yen':600,
             **{'prod_'+k:v for k,v in p.items()}}
        if kind=='graded_conf_filter':
            row.update(score_gap_raw=r['score_gap_raw'],score_gap_z=r['score_gap_z'])
        else:
            row.update(slow=r['slow'],add4=r['add4'],add_umaban=r['add_umaban'])
        rows.append(row)
    return rows,pending

def label(l): return '全体' if l=='total' else l
def val(x,suffix=''): return '—' if x is None else f'{x}{suffix}'
def jp(d): return f'{int(d[5:7])}月{int(d[8:10])}日'

def append_ledger(path, rows, cols):
    keys=set()
    if path.exists(): keys={(r['date'],r['system'],r['race_id']) for r in rcsv(path)}
    new=[r for r in rows if (str(r['date']),r['system'],r['race_id']) not in keys]
    if new:
        exists=path.exists() and path.stat().st_size>0
        path.parent.mkdir(parents=True,exist_ok=True)
        with open(path,'a',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore')
            if not exists: w.writeheader()
            w.writerows(new)
    return len(new)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--date',required=True)
    ap.add_argument('--root',default=str(ROOT/'shadow_records'))
    ap.add_argument('--results')
    ap.add_argument('--since',type=float,help='この時刻以降に既存精算が取得した公式結果だけを再利用')
    ap.add_argument('--wrapper',action='store_true',help=argparse.SUPPRESS)
    a=ap.parse_args()
    if a.wrapper:
        import shlex
        extra=argparse.ArgumentParser(add_help=False)
        extra.add_argument('--root'); extra.add_argument('--results'); extra.add_argument('--date')
        e,_=extra.parse_known_args(shlex.split(os.environ.get('BANMA_SETTLE_EXTRA','')))
        if e.root: a.root=e.root
        if e.results: a.results=e.results
        if e.date: a.date=e.date
    D=datetime.strptime(a.date,'%Y-%m-%d').strftime('%Y-%m-%d'); DN=D.replace('-','')
    root=pathlib.Path(a.root).resolve()
    present=[k for k in KINDS if (root/k/DN/'races.csv').exists()]
    if not present:
        print(json.dumps({'status':'no_added_shadows','date':D})); return 0
    ts=now(); stamp=ts.strftime('%H%M%S_%f')
    outdir=root/'settle'/DN/'added_shadows'
    # 保存済みの公式結果を使う。夜間の同じ実行で取得されたものを優先する。
    src=a.results
    if not src:
        fs=sorted((root/'settle'/DN).glob('official_results_*.json'),key=lambda p:p.stat().st_mtime)
        if a.since is not None: fs=[p for p in fs if p.stat().st_mtime>=a.since]
        if fs: src=str(fs[-1])
    if not src:
        outdir.mkdir(parents=True,exist_ok=True)
        p=outdir/f'official_results_{stamp}.json'
        q=subprocess.run([sys.executable,FETCH,D,str(p)],capture_output=True,text=True)
        if q.returncode or not p.exists():
            print(json.dumps({'status':'results_fetch_failed','date':D,'stderr':q.stderr[-500:]},ensure_ascii=False)); return 10
        src=str(p)
    official=official_map(json.loads(pathlib.Path(src).read_text(encoding='utf-8-sig')),DN)
    outdir.mkdir(parents=True,exist_ok=True)
    doc={'date':D,'settled_at':iso(ts),'results_source':str(src),'results_sha256':sha(src),'systems':{},
         'missing_shadows':[k for k in KINDS if k not in present]}
    md=[f'# 追加の影の答え合わせ {jp(D)}（{ts.strftime("%H:%M")} JST 集計）','',
        '三連単BOX。3頭は600円、4頭は2,400円、見送りは0円。回収率＝払戻合計÷実際の賭け金合計。的中率は購入レース数に対する値。未確定は集計外。','',
        '| 系列 | 層 | R | 購入R | 見送りR | 的中 | 的中率 | 賭け金 | 払戻 | 回収率 | 0頭絡み | 上位3R除外回収率 |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    def table(name,s):
        for l,g in s['layers'].items():
            for sysname,x in [(name,g['shadow']),('本番（同じレース）',g['prod_same_races'])]:
                md.append(f"| {sysname} | {label(l)} | {x['races']} | {x['bet_races']} | {x['skipped_races']} | {x['hits']} | {val(x['hit_rate_pct'],'%')} | {x['stake_yen']} | {x['return_yen']} | {val(x['roi_pct'],'%')} | {x['zero']} | {val(x['roi_ex_top3_pct'],'%')} |")
    rc=0
    (OPS/'locks').mkdir(exist_ok=True)
    with open(OPS/'locks/added_shadows_settle.lock','a') as lk:
        fcntl.flock(lk,fcntl.LOCK_EX)
        cumulative={}
        for k in present:
            try:
                rows,pending=settle_day(D,k,rcsv(root/k/DN/'races.csv'),official)
                detail=root/k/'settle_ledger.csv'
                cols=list(rows[0].keys()) if rows else []
                added=0
                if rows:
                    added=append_ledger(detail,rows,cols)
                    append_ledger(root/'settle'/'ledger.csv',rows,LEDGER)
                allrows=rcsv(detail) if detail.exists() else []
                allrows=[r for r in allrows if r['date']<=D]
                doc['systems'][k]={'summary':summarize(rows),'pending_races':pending,'ledger_appended':added,'races':rows}
                cumulative[k]=summarize(allrows)
                table(KINDS[k],doc['systems'][k]['summary'])
                if pending: md += ['',f'{KINDS[k]} 未確定: '+', '.join(pending),'']
            except Exception as e:
                traceback.print_exc(file=sys.stderr)
                doc['systems'][k]={'status':'failed','error':f'{type(e).__name__}: {e}'};rc=10
        doc['cumulative_through_date']=cumulative
        md += ['','## 水分帯別','', '| 系列 | 水分帯 | R | 購入R | 的中 | 的中率 | 賭け金 | 回収率 | 0頭絡み |','|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for k,v in doc['systems'].items():
            if 'summary' not in v: continue
            for b,g in v['summary']['moisture_bands'].items():
                x=g['shadow']
                md.append(f"| {KINDS[k]} | {b} | {x['races']} | {x['bet_races']} | {x['hits']} | {val(x['hit_rate_pct'],'%')} | {x['stake_yen']} | {val(x['roi_pct'],'%')} | {x['zero']} |")
        md += ['',f'## {jp(D)}までの累計','',
               '| 系列 | 層 | R | 購入R | 見送りR | 的中 | 的中率 | 賭け金 | 払戻 | 回収率 | 0頭絡み | 上位3R除外回収率 |',
               '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k,s in cumulative.items():table(KINDS[k],s)
        skipped=[r for v in doc['systems'].values() for r in v.get('races',[]) if r['decision']=='見送り']
        if skipped:
            md += ['','## 見送ったレース（賭け金0円）の参考','']
            for r in skipped:
                md.append(f"- {r['race_id']}：z差 {float(r['score_gap_z']):.4f}。本番BOXは的中{r['prod_hit']}・払戻{r['prod_pay']}円・0頭絡み{r['prod_zero']}。")
        md += ['','0頭絡みは既存の夜の精算と同じ定義。同着のレースを含めた件数はJSONの zero_including_deadheat に保存。見送ったレースは影の0頭絡みに数えない。','']
        wjson(outdir/f'settle_{stamp}.json',doc)
        with open(outdir/f'summary_{stamp}.md','x',encoding='utf-8') as f:f.write('\n'.join(md))
    print(json.dumps({'status':'settled' if rc==0 else 'failed','date':D,'dir':str(outdir),
                      'systems':{k:({'total':v['summary']['layers']['total']['shadow'],'pending':len(v['pending_races']),'ledger_appended':v['ledger_appended']} if 'summary' in v else v) for k,v in doc['systems'].items()}},ensure_ascii=False))
    return rc

if __name__=='__main__':sys.exit(main())
