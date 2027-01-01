import sys, os, csv, json, shutil, pathlib
sys.dont_write_bytecode = True
sys.path.insert(0, '/home/workdir/banma-hyo/ops/prod')
import consensus_rain_apply as A
P=pathlib.Path
T=P('/home/workdir/banma-hyo/shadow_records/_dryrun/three_way_20270101')
T.mkdir(exist_ok=False)
src=P('/home/workdir/banma-hyo/shadow_records/_dryrun')
root=T/'input'
rebuild=T/'rebuild_input'
def rcsv(p):
 with open(p,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def wcsv(p,rows):
 p.parent.mkdir(parents=True,exist_ok=True)
 with open(p,'x',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
preds=rcsv('/home/workdir/banma-v2-rebuild/experiments/outputs/forward_predictions_all.csv')
cfg=json.loads(A.CONFIG.read_text())
for dn in ['20261228','20261229','20261230']:
 D=f'{dn[:4]}-{dn[4:6]}-{dn[6:]}'
 pd=root/'prod'/dn;pd.mkdir(parents=True)
 for n in ['races.csv','horses.csv']:shutil.copy2(src/'prod'/dn/n,pd/n)
 sd=root/'settle'/dn;sd.mkdir(parents=True)
 for p in (src/'settle'/dn).glob('official_results_*.json'):shutil.copy2(p,sd/p.name)
 hs=[dict(x) for x in preds if x['rid'].startswith(dn)]
 sp=rebuild/f'daily_{dn}'/'horse_scores.csv';wcsv(sp,hs)
 boxes={}
 for h in hs:boxes.setdefault(h['rid'],{'rid':h['rid'],'layer':h['layer'],'box_P4_layer_rule':h['box']})
 wcsv(rebuild/f'daily_{dn}'/'box.csv',list(boxes.values()))
 rows,_=A.compute(D,pd,None,cfg,sp)
 wcsv(pd/'consensus_rain_boxes.csv',rows)
 wcsv(root/'shadow_current_prod'/dn/'races.csv',[{'date':D,'race_id':r['race_id'],'layer':r['layer'],'box':r['cur_box']} for r in rows])
(T/'README.md').write_text('3系統比較の試験用。12月28〜30日の保存済みデータから作成。合議BOXは既存consensus_rain_apply.computeを事後適用した試験用で、当時の実際の本番ではない。入力コピーはinput/とrebuild_input/。\n',encoding='utf-8')
print(T)
