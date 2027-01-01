import sys,json,pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,'/home/workdir/banma-hyo/ops/prod')
import added_shadows_save as S
import added_shadows_settle as T
R=pathlib.Path('/home/workdir/banma-hyo/shadow_records/_dryrun/added_shadows_20270101')
out=[]
def fmt(x):
 return f"{x['races']}R（購入{x['bet_races']}） / {x['hits']}的中 / {T.val(x['hit_rate_pct'],'%')} / {x['stake_yen']}円 / {T.val(x['roi_pct'],'%')} / 0頭絡み{x['zero']}"
for k in T.KINDS:
 rows=S.rcsv(R/'backfill'/k/'settle_ledger.csv')
 s=T.summarize(rows)
 out += [f'### {k}','','| 区分 | 条件 | 系列 | R（購入R） / 的中 / 的中率 / 賭け金 / 回収率 / 0頭絡み |','|---|---|---|---|']
 for section,title in [('layers','層'),('moisture_bands','水分帯'),('changed_or_skipped','片側')]:
  for l,g in s[section].items():
   out.append(f"| {title} | {T.label(l)} | 影 | {fmt(g['shadow'])} |")
   out.append(f"| {title} | {T.label(l)} | 本番 | {fmt(g['prod_same_races'])} |")
 out.append('')
 for r in rows:
  if r['decision'] in ('見送り','4頭BOX'):
   print(k,r['race_id'],r['decision'],r['box'],r['stake_yen'],'hit',r['hit'],'pay',r['pay'],'zero',r['zero'],'prod',r['prod_hit'],r['prod_pay'],r['prod_zero'])
with open(R/'breakdown.md','x') as f:f.write(chr(10).join(out))
print(chr(10).join(x for x in out if x.startswith('###') or x.startswith('| 層')))
for p in R.glob('*/rain_slow_4box/[0-9]*/moisture.json'):
 j=json.load(open(p));e=j['entry'];print(p.parent.name,e['yhat'],e.get('L'),e.get('P0_mm'),e.get('fallback'))
