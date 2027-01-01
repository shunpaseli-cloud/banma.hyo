
import json,csv,sys
WC='/home/workdir/banma-hyo/ops/work/prodrun/20270102_live_preview_185420/frontend/src/data'; P='/home/workdir/banma-hyo/shadow_records/prod_preview_20270102'
R=json.load(open(WC+'/results_from_pdf.json'))['races']
J=json.load(open(WC+'/jockey_history.json'))
H=J['horses']; JK=J['jockeys']
jk={}
for rid,(n,rows) in J['races'].items():
    for hi,ji,f in rows: jk[(rid,H[hi])]=JK[ji] if ji>=0 else ''
byh={}
for rid,rows in R.items():
    n=len(rows)
    for q in rows: byh.setdefault(q['name'],[]).append((rid,q,n))
rows=json.load(open(P+'/prod/20270102/rows.json'))['rows']
races=json.load(open(P+'/prod/20270102/inputs/races.json'))
card={r['race_id']:r for r in races}
out=[]
for row in rows:
    rid=row['race_id']; c=card[rid]; sm=row['selection_meta']
    box=[h['umaban'] for h in sm['top3']]
    if rid=='20270102-R08': box=[5,3,4]
    ents={e['horse_id']:e for e in c['entries']}
    print('=== ',rid,row['race_name'],'conf',row['confidence'],'rec',row['recommended'],'moist',row['moisture'].get('model_selection_pct'),'BOX',box)
    preds=sorted(row['predictions'],key=lambda p:p['pred_rank'])
    for p in preds:
        e=ents[p['horse_id']]
        hist=sorted(byh.get(e['name'],[]),key=lambda x:x[0])[-5:]
        hs=[]
        for hrid,q,n in reversed(hist):
            hs.append(f"{hrid[4:6]}/{hrid[6:8]}R{int(hrid[-2:])} {q['finish']}着/{n} {q.get('time')} 斤{q.get('sled_weight')} {jk.get((hrid,e['name']),'?')}")
        print(f" {'*' if e['umaban'] in box else ' '}{e['umaban']:>2} {e['name']} {e.get('sex')}{e.get('age')} 斤{e['sled_weight']} {e['jockey']}{e.get('weight_reduction') or ''} r{p['pred_rank']} s{p['score']:.3f} | "+' ; '.join(hs))
