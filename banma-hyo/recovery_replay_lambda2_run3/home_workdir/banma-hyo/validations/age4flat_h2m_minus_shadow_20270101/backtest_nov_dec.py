# 影(a) の試し精算: 11月8日〜12月30日の≥4歳平場（ラムダ2の静的Hスコア 83R）に H2M＋減点のみを載せ、canonical の払戻で採点。
# あわせて H2M の式（shadow_lib.h2m_delta）を freeze と同じ経路の計算と突き合わせる。出力はこのフォルダに新規作成。
import sys, json, os, numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/ops/prod/age4flat_h2m_minus')
import shadow_lib as SL, feats_a4 as FA
V='/home/workdir/banma-hyo/validations'; E=V+'/h_pipeline_extend_20270101'; HERE=os.path.dirname(os.path.abspath(__file__))
OUT=HERE+'/backtest_nov_dec_races.csv'
if os.path.exists(OUT): raise SystemExit('exists '+OUT)
canon=json.load(open(E+'/canonical_races_ext.json')); cm={r['race_id']:r for r in canon}
tabs=[json.load(open(E+f'/official/obihiro_2026_{m}.json'))['tables'] for m in (11,12)]
rides=pd.read_csv(V+'/jockey_weekly_2023_2026/horse_rides_dataset.csv',encoding='utf-8-sig'); lay=rides.groupby('race_id').layer.first().to_dict()
H=FA.History(canon,tabs,lay)
A=pd.read_csv(E+'/age4flat_lambda2/age4flat_scores_20261108_20261230.csv',encoding='utf-8-sig')
rows=[]
for rid,g in A.groupby('レース'):
    r=cm.get(rid)
    if r is None: continue
    sc={int(u):float(s) for u,s in zip(g['馬'],g['スコア'])}
    ents=[dict(umaban=e['umaban'],name=e['name'],age=e['age'],sled_weight=e['sled_weight']) for e in r['entries']]
    o=SL.race_shadow(H,r['date'],r['name'],ents,sc,float(g['水分_前日帯yhat'].iloc[0]))
    pays={frozenset(p['combo']):p['yen'] for p in r['trifecta_payouts']}
    l2=sorted(int(x) for x in str(g['BOXの3頭'].iloc[0]).split('-'))
    rec=dict(rid=rid,date=r['date'],lambda2_box='-'.join(map(str,l2)),base_plbox_z='-'.join(map(str,o['base_box'])),box_exp='-'.join(map(str,o['box_exp'])),box_roll='-'.join(map(str,o['box_roll'])))
    for k,b in [('lambda2',l2),('base_z',o['base_box']),('exp',o['box_exp']),('roll',o['box_roll'])]:
        rec[f'pay_{k}']=pays.get(frozenset(b),0)
    rows.append(rec)
D=pd.DataFrame(rows); D.to_csv(OUT,index=False)
print('races',len(D),'lambda2_box==plbox(z)',(D.lambda2_box==D.base_plbox_z).mean().round(3),'exp変更',(D.box_exp!=D.base_plbox_z).sum(),'roll変更',(D.box_roll!=D.base_plbox_z).sum())
for k in ['lambda2','base_z','exp','roll']:
    print(k,'的中',int((D[f'pay_{k}']>0).sum()),'回収率',round(D[f'pay_{k}'].sum()/(600*len(D))*100,2))
