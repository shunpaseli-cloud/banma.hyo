#!/usr/bin/env python3
"""12月28日〜30日 36R 答え合わせ。入力は読み取りのみ。出力はこのフォルダのみ（既存名は上書きしない）。"""
import os, json
import numpy as np, pandas as pd
OUT='/home/workdir/banma-hyo/validations/abc_set_check_and_36r_20270101'
SR='/home/workdir/banma-hyo/shadow_records'
BF=f'{SR}/prod_backfill_20261228_30'
def opath(n):
    p=os.path.join(OUT,n)
    if os.path.exists(p):
        i=2
        while os.path.exists(os.path.join(OUT,f'run{i}_{n}')): i+=1
        p=os.path.join(OUT,f'run{i}_{n}')
    return p
def nb(x):
    if x is None or (isinstance(x,float) and np.isnan(x)) or str(x).strip()=='': return None
    return tuple(sorted(int(t) for t in str(x).replace(',','-').split('-') if t.strip()!=''))
def fmt(b): return '' if b is None else '-'.join(map(str,b))

top=pd.read_csv(f'{BF}/race_top3.csv',encoding='utf-8-sig')
assert len(top)==36
b1=pd.concat([pd.read_csv(f'{BF}/days/{d}/b1/races.csv',encoding='utf-8-sig') for d in ['20261228','20261229','20261230']])
add4=pd.concat([pd.read_csv(f'{BF}/days/{d}/add4_heavy_graded/races.csv',encoding='utf-8-sig') for d in ['20261229','20261230']])
reb=pd.read_csv('/home/workdir/banma-v2-rebuild/experiments/outputs/forward_eval_races.csv',encoding='utf-8-sig')
res=pd.read_csv('/home/workdir/banma-v2-rebuild/data_ro/results_20261228_20261230.csv',encoding='utf-8-sig')
scr=pd.read_csv('/home/workdir/banma-v2-rebuild/data_scraped/results_races_20261228_20261230.csv',encoding='utf-8-sig').set_index('rid')
led=pd.read_csv(f'{SR}/_dryrun/settle/ledger.csv',encoding='utf-8-sig')

R=top[['race_id','date','layer','box','moisture_model_pct','v2_stage','b1_box','add4_box4']].rename(columns={'race_id':'rid','box':'prod_box'})
R=R.merge(b1[['race_id','b1_applied','b1_box']].rename(columns={'race_id':'rid','b1_box':'b1_box_file'}),on='rid')
assert (R.b1_box==R.b1_box_file).all()
R=R.merge(reb[['rid','box','layer']].rename(columns={'box':'reb_box','layer':'reb_layer'}),on='rid',how='left')
print('layer mismatch reb', int((R.layer!=R.reb_layer).sum()))
# results
g=res.groupby('rid').agg(combo=('trifecta_combo','first'),yen=('trifecta_yen_per_100','first')).reset_index()
g['ok_scraped']=[c==scr.loc[r,'trifecta_combos'] and y==scr.loc[r,'trifecta_yen_per_100'] for r,c,y in zip(g.rid,g.combo,g.yen)]
print('results agree with scraped', int(g.ok_scraped.sum()), len(g))
R=R.merge(g,on='rid')
fin=res[['rid','umaban','finish','status']]
fmap={(r,int(u)):(f,s) for r,u,f,s in zip(fin.rid,fin.umaban,fin.finish,fin.status)}

# published 12/28 snapshot check
snap=json.load(open('/tmp/t184_ghp/prediction-snapshot.json'))
pub={}
for x in snap['races']:
    if x['race_date']=='2026-12-28':
        pub[x['race_id']]=tuple(sorted(int(s.split('番')[0]) for s in x['selection_meta']['box_horses']))
R['published_1228']=R.rid.map(lambda r: fmt(pub.get(r)))
chk=[nb(b)==pub[r] for r,b in zip(R.rid,R.prod_box) if r in pub]
print('12/28 published match', sum(chk), len(chk), snap['meta'].get('version'))

def order_str(rid, box):
    out=[]
    for u in box:
        f,s=fmap.get((rid,u),(np.nan,''))
        out.append(str(int(f)) if pd.notna(f) else {'did_not_finish':'中止','disqualified':'失格','excluded':'除外'}.get(s,str(s)))
    return '-'.join(out)
def ev(rid, box, combo, yen):
    bs=set(box); top3=set(int(t) for t in combo.split('-'))
    hit=int(bs==top3) if len(bs)==3 else int(top3<=bs)
    pay=float(yen) if hit else 0.0
    k=len(bs&top3)
    zero=int(k==0)
    return hit,pay,zero,k

rows=[]
for _,r in R.iterrows():
    prod=nb(r.prod_box)
    A = nb(r.b1_box) if r.layer=='≤3歳' else prod   # B1は≤3歳のみ。保存b1_boxの他層はスコア上位3頭で本番BOX（PL）ではないため本番のまま
    m=float(r.moisture_model_pct)
    dry = m<1.8; rain = 1.8<=m<3.0
    B = prod  # 乾帯のみ対戦歴。36Rは全て雨帯
    AB = A    # Bが当たらないので A と同じ
    w = float(np.clip((m-1.8)/(2.2-1.8),0,1))
    C = prod  # 雨帯のみ案C ramp。m>=2.2 なら w_rain=1 で雨モデル＝本番
    ABC = AB if not rain else C
    a4 = nb(r.add4_box4) if isinstance(r.add4_box4,str) and r.add4_box4 else prod
    reb=nb(r.reb_box)
    d=dict(rid=r.rid,date=r.date,layer=r.layer,moisture_prestart=m,moisture_src=('12月29日朝の予報で代用（参考値）' if r.date=='2026-12-30' else r.v2_stage),
           result_trifecta=r.combo,payout_yen=int(r.yen),published_1228=r.published_1228,
           B_gate='乾でない→本番のまま' if not dry else '乾', C_gate=f'雨帯 w_rain={w:.1f}' if rain else '雨帯でない', b1_applied=bool(r.b1_applied))
    for nm,bx in [('本番',prod),('A',A),('A+B',AB),('A+B+C',ABC),('再建固定候補',reb)]:
        h,p,z,k=ev(r.rid,bx,r.combo,r.yen)
        d[f'BOX|{nm}']=fmt(bx); d[f'着順|{nm}']=order_str(r.rid,bx); d[f'的中|{nm}']=h; d[f'払戻|{nm}']=p; d[f'0頭絡み|{nm}']=z
    stake4=2400 if len(a4)==4 else 600
    h,p,z,k=ev(r.rid,a4,r.combo,r.yen)
    nm='4頭目影'
    d[f'BOX|{nm}']=fmt(a4); d[f'着順|{nm}']=order_str(r.rid,a4); d[f'的中|{nm}']=h; d[f'払戻|{nm}']=p; d[f'0頭絡み|{nm}']=z; d['投資|4頭目影']=stake4
    rows.append(d)
T=pd.DataFrame(rows)
# ledger comparison
lp=led[led.system=='prod_H_prev_all3'].set_index('race_id')
lb=led[led.system=='shadow_B1'].set_index('race_id')
T['dryrun_prod_box']=T.rid.map(lp.box); T['dryrun_prod_hit']=T.rid.map(lp.hit); T['dryrun_prod_pay']=T.rid.map(lp.pay)
T['dryrun_b1_box']=T.rid.map(lb.box)
print('ledger prod box match', int((T['dryrun_prod_box'].map(nb)==T['BOX|本番'].map(nb)).sum()), 'hit match', int((T.dryrun_prod_hit==T['的中|本番']).sum()), 'pay match', int((T.dryrun_prod_pay==T['払戻|本番']).sum()))
print('ledger B1 box == saved b1_box', int((T.dryrun_b1_box.map(nb)==R.b1_box.map(nb)).sum()))
la=led[led.system.str.contains('add4')]
print(la[['race_id','box','stake_yen','hit','pay']].to_string())
p=opath('part2_36r_race_table.csv'); T.to_csv(p,index=False,encoding='utf-8-sig'); print(p)

M=['本番','A','A+B','A+B+C','再建固定候補','4頭目影']
agg=[]
for scope,mask in [('36R全体',np.ones(len(T),bool)),('12月28日・29日のみ（12月30日を除く）',(T.date!='2026-12-30').values),('12月30日のみ（参考値）',(T.date=='2026-12-30').values)]:
    for L in ['全体','≤3歳','≥4歳平場','重賞']:
        mm=mask & ((T.layer==L).values if L!='全体' else True)
        df=T[mm]; n=len(df)
        if n==0: continue
        for nm in M:
            stake=df['投資|4頭目影'].sum() if nm=='4頭目影' else 600*n
            h=int(df[f'的中|{nm}'].sum()); pay=df[f'払戻|{nm}'].sum(); z=int(df[f'0頭絡み|{nm}'].sum())
            agg.append(dict(scope=scope,layer=L,method=nm,races=n,stake_yen=int(stake),hits=h,hit_rate=round(h/n*100,2),payout_yen=int(pay),roi=round(pay/stake*100,2),zero=z,
                            base_hits=int(df['的中|本番'].sum()),base_roi=round(df['払戻|本番'].sum()/(600*n)*100,2),base_zero=int(df['0頭絡み|本番'].sum())))
AG=pd.DataFrame(agg); p=opath('part2_36r_summary_by_method_layer.csv'); AG.to_csv(p,index=False,encoding='utf-8-sig'); print(p)
print(AG.to_string())
cols=['rid','layer','moisture_prestart','result_trifecta','payout_yen']+[f'{a}|{nm}' for nm in M for a in ['BOX','的中','払戻']]
print(T[cols].to_string())
