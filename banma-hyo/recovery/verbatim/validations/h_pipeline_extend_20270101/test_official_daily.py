# 12月30日の競走成績ページ（精算が保存した /tmp/banma_raw_2026-12-30）から作った tables JSON を、公式月次ZIP由来の canonical と突き合わせる。
import json, sys, importlib.util, pathlib
sys.path.insert(0,'/home/workdir/banma-hyo/ops/h_daily')
spec=importlib.util.spec_from_file_location('rhd','/home/workdir/banma-hyo/ops/h_daily/run_h_daily.py'); R=importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
T=pathlib.Path('/home/workdir/banma-hyo/shadow_records/_dryrun/official_daily_test'); 
f=sorted(T.glob('obihiro_daily_20261230*.json'))[-1]
tab=json.load(open(f))['tables']
got={r['race_id']:r for r in R.races_from_tables([tab],'2026-12-30','2026-12-30')}
C={r['race_id']:r for r in json.load(open('/home/workdir/banma-hyo/validations/h_pipeline_extend_20270101/canonical_races_ext.json')) if r['date']=='2026-12-30'}
Z=json.load(open('/home/workdir/banma-hyo/validations/h_pipeline_extend_20270101/official/obihiro_2026_12.json'))['tables']['horselist']
zt={(e['競走年月日'],int(e['レース番号']),int(e['馬番'])):e['タイム'] for e in Z if e['競走年月日']=='20261230'}
bad=[]; n=0
for rid,c in C.items():
    g=got.get(rid)
    if g is None: bad.append((rid,'missing')); continue
    if g['name']!=c['name']: bad.append((rid,'name',g['name'],c['name']))
    if g['moisture']!=c['moisture']: bad.append((rid,'moist'))
    if sorted(map(lambda x:(tuple(x['combo']),x['yen']),g['trifecta_payouts']))!=sorted(map(lambda x:(tuple(x['combo']),x['yen']),c['trifecta_payouts'])): bad.append((rid,'pay'))
    ge={e['umaban']:e for e in g['entries']}
    for e in c['entries']:
        x=ge.get(e['umaban']); n+=1
        if x is None: bad.append((rid,e['umaban'],'no entry')); continue
        for k in ('name','birth_date','age','sex','sled_weight','body_weight','jockey','finish','status','gate'):
            if str(x[k])!=str(e[k]): bad.append((rid,e['umaban'],k,x[k],e[k]))
tabt={(h['競走年月日'],int(h['レース番号']),int(h['馬番'])):h['タイム'] for h in tab['horselist']}
tdiff=[(k,tabt.get(k),v) for k,v in zt.items() if tabt.get(k)!=v]
print('races',len(C),'got',len(got),'horses',n,'mismatch',len(bad),bad[:10],'time_mismatch',len(tdiff),tdiff[:5])
