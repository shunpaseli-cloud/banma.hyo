#!/usr/bin/env python3
"""≥4歳平場で、朝の出走表のソリ重量の最大−最小が30kgを超えるレースを見送る影。"""
import sys, os, json, csv, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from added_shadows_save import ROOT, LAYERS, now, iso, rcsv, wcsv, wjson, box, bstr, sha, band, start, num, commit

KIND='age4_wtdiff30_skip'
THRESHOLD=30
SOURCE=ROOT/'validations/age4plus_flat_fix_20270101/report_filter.md'

def weight_rows(c):
    card_path=c.prod/'inputs/races.json'
    if not card_path.is_file():
        raise RuntimeError(f'朝の本番保存に出走表がない: {card_path}')
    card=json.loads(card_path.read_text(encoding='utf-8'))
    races=card['races'] if isinstance(card,dict) else card
    cm={}
    for r in races:
        if r['race_id'] in cm: raise RuntimeError(f"出走表のレースが重複: {r['race_id']}")
        cm[r['race_id']]=r
    rows=[]; weights=[]
    for r in c.races:
        rid=r['race_id']; layer=r['layer']
        if layer not in LAYERS: raise ValueError(f'{rid}: unknown layer {layer}')
        if rid not in cm: raise RuntimeError(f'{rid}: 朝の出走表にレースがない')
        cr=cm[rid]
        if cr.get('race_date') and cr['race_date']!=c.D:
            raise RuntimeError(f'{rid}: 出走表の日付が一致しない')
        entries=cr.get('entries') or []
        ids=[int(e['umaban']) for e in entries]
        if len(ids)!=len(set(ids)): raise RuntimeError(f'{rid}: 出走表の馬番が重複')
        saved={int(h['umaban']):h for h in c.horses.get(rid,[])}
        vals=[]; missing=[]
        for e in entries:
            u=int(e['umaban']); v=num(e.get('sled_weight'))
            if u in saved:
                sv=num(saved[u].get('sled_weight'))
                if sv!=v: raise RuntimeError(f'{rid}: 馬番{u}の斤量が出走表とhorses.csvで不一致')
            if v is None or v<=0: missing.append(u)
            else: vals.append(v)
            weights.append({'date':c.D,'race_id':rid,'layer':layer,'umaban':u,'name':e.get('name',''),
                            'sled_weight_kg':'' if v is None else v})
        target=layer=='≥4歳平場'
        if target:
            if not entries or missing:
                raise RuntimeError(f'{rid}: ≥4歳平場のソリ重量が欠損（馬番: {missing}）')
            if set(ids)!=set(saved):
                raise RuntimeError(f'{rid}: 朝の出走表とhorses.csvの出走馬が不一致')
        lo=min(vals) if vals and not missing else None
        hi=max(vals) if vals and not missing else None
        diff=hi-lo if lo is not None else None
        skip=bool(target and diff is not None and diff>THRESHOLD)
        pb=box(r['box'])
        if len(pb)!=3: raise RuntimeError(f'{rid}: 本番BOXが3頭ではない')
        if not target: reason='≥4歳平場以外：本番と同じ'
        elif skip: reason='≥4歳平場：ソリ重量差が30kgを超えるため見送り'
        else: reason='≥4歳平場：ソリ重量差が30kg以下のため本番と同じ'
        rows.append({'date':c.D,'race_id':rid,'race_no':r['race_no'],'post_time':r['post_time'],
                     'race_name':r['race_name'],'layer':layer,
                     'moisture_pre_start':r.get('moisture_model_pct',''),
                     'moisture_band':band(r.get('moisture_model_pct')),
                     'decision':'見送り' if skip else '本番3頭BOX','buy':int(not skip),'reason':reason,
                     'sled_min_kg':'' if lo is None else lo,'sled_max_kg':'' if hi is None else hi,
                     'sled_spread_kg':'' if diff is None else diff,'threshold_kg':THRESHOLD,
                     'entries':len(entries),'prod_box':r['box'],'box':'' if skip else r['box'],
                     'points':0 if skip else 6,'stake_yen':0 if skip else 600})
    return rows,weights

def save_weight(c):
    dest=c.out/KIND/c.DN
    if dest.exists(): return {'status':'already_saved','dir':str(dest)}
    t=now()
    import copy
    sub=copy.copy(c)
    sub.races=[r for r in c.races if c.mode!='live' or t<start(c.D,r)]
    if not sub.races: return {'status':'all_started_no_save','date':c.D}
    card=c.prod/'inputs/races.json'
    before=sha(card) if card.is_file() else None
    rows,weights=weight_rows(sub)
    if sha(card)!=before: raise RuntimeError('計算中に出走表が変化した')
    stamp=t.strftime('%Y%m%d_%H%M%S_%f')
    tmp=c.out/KIND/f'.{c.DN}.tmp_{stamp}'
    tmp.mkdir(parents=True,exist_ok=False)
    archive=c.out/'_added_shadow_runs'/f'{c.DN}_{stamp}'
    try:
        kept={r['race_id'] for r in rows if c.mode!='live' or now()<start(c.D,r)}
        wcsv(tmp/'sled_weights.csv',[w for w in weights if w['race_id'] in kept])
        meta={'rule':'保存済み本番記録の層が≥4歳平場で、その朝の出走表のソリ重量（sled_weight）の最大−最小が30kgを超える場合は見送り（賭け金0円）。30kgちょうどは買う。それ以外は本番と同じ。',
              'threshold_kg':THRESHOLD,'comparison':'>',
              'layer_source':str(c.prod/'races.csv')+' の layer',
              'weight_source':str(card)+' の entries[].sled_weight',
              'weight_source_sha256':before,
              'weight_note':'出馬表記載のソリ重量をそのまま使用。減量の再計算はしない。馬体重は使わない。',
              'source_report':str(SOURCE),'source_report_sha256':sha(SOURCE) if SOURCE.exists() else None,
              'script_sha256':sha(__file__),
              'skipped_by_rule':sum(1-r['buy'] for r in rows if r['race_id'] in kept)}
        res=commit(c,KIND,rows,tmp,meta)
        if res.get('status')=='saved': res['skipped_by_rule']=meta['skipped_by_rule']
    except Exception:
        if tmp.exists():
            archive.mkdir(parents=True,exist_ok=True)
            os.rename(tmp,archive/f'{KIND}_failed')
        raise
    if tmp.exists():
        archive.mkdir(parents=True,exist_ok=True)
        os.rename(tmp,archive/f'{KIND}_not_saved')
    return res

def append_layers(root,D,system,pending,agg):
    detail=root/KIND/'settle_ledger.csv'
    if not detail.exists(): return 0
    day=[r for r in rcsv(detail) if r['date']==D and r['system']==system]
    if not day: return 0
    path=root/'settle'/'age4_wtdiff30_skip_layer_ledger.csv'
    prev=[r for r in rcsv(path) if r['date']==D and r['system']==system] if path.exists() else []
    ids='|'.join(sorted(r['race_id'] for r in day)); pend='|'.join(sorted(pending))
    if prev and prev[-1]['settled_race_ids']==ids and prev[-1]['pending_race_ids']==pend: return 0
    revision=int(prev[-1]['revision'])+1 if prev else 1
    out=[]
    for layer in ['total']+LAYERS:
        x=day if layer=='total' else [r for r in day if r['layer']==layer]
        s=agg(x);p=agg(x,'prod_')
        row={'date':D,'system':system,'layer':'全体' if layer=='total' else layer,'revision':revision,'settled_at':iso()}
        for k in ['races','bet_races','skipped_races','hits','hit_rate_pct','stake_yen','return_yen','roi_pct','zero','zero_including_deadheat','roi_ex_top3_pct']:
            row[k]='' if s[k] is None else s[k]
        for k in ['hits','hit_rate_pct','stake_yen','return_yen','roi_pct','zero','zero_including_deadheat']:
            row['prod_'+k]='' if p[k] is None else p[k]
        row.update(settled_race_ids=ids,pending_race_ids=pend)
        out.append(row)
    exists=path.exists() and path.stat().st_size>0
    path.parent.mkdir(parents=True,exist_ok=True)
    with open(path,'a',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(out[0])); 
        if not exists:w.writeheader()
        w.writerows(out)
    return len(out)
