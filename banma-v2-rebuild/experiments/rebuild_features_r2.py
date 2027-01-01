#!/usr/bin/env python3
# 復旧版 特徴量 r2（層=重賞ルール→出走馬の最小年齢≤3で≤3歳。重賞名から白菊賞・いちい賞・青雲賞・はまなす賞を除外）（発走前情報のみ）。元の rebuild_features_v2.py（211列）は消失したため、新規に作り直した版。
import re, unicodedata, sys, numpy as np, pandas as pd
BASE='/workspace/banma-v2-rebuild/data/base_runs_v1.pkl'
KIT='/workspace/banma-hyo/validations/h_pipeline_extend_20270101/racecard_grokbot/test_%s/entries_%s.csv'
OUT='/workspace/banma-v2-rebuild/data/features_r2.pkl'
N=lambda s: unicodedata.normalize('NFKC', str(s or '')).replace('\u3000',' ').strip()
GR=['ばんえい記念','帯広記念','岩見沢記念','北見記念','旭川記念','十勝オッズパーク杯','ばんえい大賞典','ばんえいダービー','ばんえいオークス','イレネー記念','黒ユリ賞','天馬賞','銀河賞','ばんえいグランプリ','柏林賞','北斗賞','ドリームエイジカップ','クインカップ','ポプラ賞','ヤングチャンピオン','ナナカマド賞','翔雲賞','ばんえい菊花賞','ばんえいプリンセス賞','チャンピオンカップ','ヒロインズカップ','カーネーションカップ',]
def is_graded(name):
    n=N(name)
    return int(('まであと' not in n) and bool(re.search(r'第\s*\d+\s*回',n)) and any(g in n for g in GR))
CLS={'A1':1,'A2':2,'B1':3,'B2':4,'B3':5,'B4':6,'C1':7,'C2':8}
def cls(name):
    n=N(name).replace('－','-')
    m=re.search(r'([ABCD])(\d?)-(\d+)',n)
    if m:
        k=m[1]+m[2]; code=CLS.get(k, {'A':1.5,'B':4.5,'C':7.5,'D':9}.get(m[1],np.nan)); return code, int(m[3])
    if 'オープン' in n or 'OP' in n: return 0, 0
    return np.nan, np.nan
def young(name, cond):
    c=N(cond); n=N(name)
    if c: return int(bool(re.search(r'[23]歳(?!以上)',c)))
    return int(bool(re.search(r'[23]歳(?!以上)',n)))
D=pd.read_pickle(BASE); R=D['races'].copy(); H=D['horses'].copy()
H=H[H.starter].copy()
ents=[]
for ds in sys.argv[1:]:
    e=pd.read_csv(KIT%(ds,ds))
    for _,x in e.iterrows():
        ents.append(dict(rid=x.rid,date=x.date,horse_no=int(x.umaban),gate=int(x.gate),name=N(x['name']),birth='',finish=np.nan,status='entry',starter=True,
            sled=float(x.sled_weight),bw=np.nan,sex=N(x.sex),age=int(x.age),jockey=N(x.jockey),trainer='',time=np.nan))
    for rid,g in e.groupby('rid'):
        R=pd.concat([R,pd.DataFrame([dict(rid=rid,date=g.date.iloc[0],race_no=int(g.race_no.iloc[0]),race_name=N(g.race_name.iloc[0]),cond='',wcond='',moisture=np.nan,tri_combo='',tri_pay=np.nan,n_tri=0)])])
if ents: H=pd.concat([H,pd.DataFrame(ents)],ignore_index=True)
# trainer for entries: carry from horse's last run
R['graded']=R.race_name.map(is_graded)
minage=H.groupby('rid').age.min(); R['young']=(R.rid.map(minage)<=3).astype(int)
R['layer']=np.where(R.graded==1,'重賞',np.where(R.young==1,'≤3歳','≥4歳平場'))
cc=R.race_name.map(cls); R['cls']=[a for a,b in cc]; R['cls_sub']=[b for a,b in cc]
H=H.drop(columns=[c for c in ['race_no'] if c in H.columns]).merge(R[['rid','race_no','race_name','moisture','graded','young','layer','cls','cls_sub','tri_pay','tri_combo']],on='rid',how='left')
H['date']=pd.to_datetime(H.date); H=H.sort_values(['date','race_no','horse_no']).reset_index(drop=True)
H['field']=H.groupby('rid').horse_no.transform('size')
H['fin']=H.finish.astype(float); H['fin_n']=H.fin/H.field
H['win']=(H.fin==1).astype(float); H['top3']=(H.fin<=3).astype(float)
H.loc[H.status=='entry',['win','top3']]=np.nan
wt=H.groupby('rid').time.transform('min'); H['tgap']=H.time-wt
H['sex_c']=H.sex.map({'牡':0,'牝':1,'セ':2,'セン':2}).fillna(0)
g=H.groupby('name',sort=False)
H['trainer']=H.trainer.replace('',np.nan); H['trainer']=g.trainer.transform(lambda s:s.ffill())
def lag(col,k): return g[col].shift(k)
for k in range(1,6):
    H[f'fin_l{k}']=lag('fin',k); H[f'finn_l{k}']=lag('fin_n',k); H[f'tgap_l{k}']=lag('tgap',k)
H['bw_prev']=lag('bw',1); H['bw_prev2']=lag('bw',2); H['bw_chg_prev']=H.bw_prev-H.bw_prev2
H['sled_prev']=lag('sled',1); H['sled_diff']=H.sled-H.sled_prev
H['cls_prev']=lag('cls',1); H['cls_diff']=H.cls-H.cls_prev
H['moist_prev']=lag('moisture',1); H['field_prev']=lag('field',1); H['graded_prev']=lag('graded',1)
H['days_since']=(H.date-g.date.shift(1)).dt.days
H['n_starts']=g.cumcount()
for c in ['win','top3','fin_n','tgap']:
    s=g[c].transform(lambda x:x.shift(1).expanding().mean()); H[f'{c}_mean_all']=s
    H[f'{c}_mean5']=g[c].transform(lambda x:x.shift(1).rolling(5,min_periods=1).mean())
    H[f'{c}_mean3']=g[c].transform(lambda x:x.shift(1).rolling(3,min_periods=1).mean())
H['fin_best5']=g['fin'].transform(lambda x:x.shift(1).rolling(5,min_periods=1).min())
H['tgap_best5']=g['tgap'].transform(lambda x:x.shift(1).rolling(5,min_periods=1).min())
H['finn_ewm']=g['fin_n'].transform(lambda x:x.shift(1).ewm(halflife=3).mean())
# same class history
H['cls_key']=H.name+'|'+H.cls.astype(str)
gc=H.groupby('cls_key',sort=False)
H['n_same_cls']=gc.cumcount(); H['top3_same_cls']=gc['top3'].transform(lambda x:x.shift(1).expanding().mean())
# moisture-wet history (prev runs moisture>=3)
H['wet']=(H.moisture>=3).astype(float)
# jockey / trainer stats through previous day
def person(col,pref):
    t=H[[col,'date','win','top3']].copy(); t['n']=t.top3.notna().astype(float)
    a=t.groupby([col,'date'])[['win','top3','n']].sum().groupby(level=0).cumsum()
    a=a.groupby(level=0).shift(1).fillna(0).reset_index()
    X=H[[col,'date']].merge(a,on=[col,'date'],how='left')
    n=X.n.values; H[pref+'_n']=n; H[pref+'_win']=(X.win+0.08*20)/(n+20); H[pref+'_top3']=(X.top3+0.3*20)/(n+20)
person('jockey','jk'); person('trainer','tr')
# jockey recent 60 days
H['age_sled']=H.sled/H.age.clip(2,12)
H['month']=H.date.dt.month
# within-race relative
for c in ['sled','top3_mean5','fin_n_mean5','tgap_mean3','jk_top3','tr_top3','finn_ewm','win_mean_all','bw_prev','cls_diff','sled_diff','tgap_l1','finn_l1']:
    gr=H.groupby('rid')[c]
    H[f'rk_{c}']=gr.rank(pct=True); H[f'dm_{c}']=H[c]-gr.transform('mean')
H['rel']=np.select([H.fin==1,H.fin==2,H.fin==3],[3,2,1],0)
pd.to_pickle(H,OUT)
BASEF=['age','sex_c','sled','gate','horse_no','field','young','graded','cls','cls_sub','month','bw_prev','bw_chg_prev','sled_prev','sled_diff','cls_prev','cls_diff','moist_prev','field_prev','graded_prev','days_since','n_starts',
 'fin_best5','tgap_best5','finn_ewm','n_same_cls','top3_same_cls','jk_n','jk_win','jk_top3','tr_n','tr_win','tr_top3','age_sled']+[f'{a}_l{k}' for a in ['fin','finn','tgap'] for k in range(1,6)]+[f'{c}_{s}' for c in ['win','top3','fin_n','tgap'] for s in ['mean_all','mean5','mean3']]
RANKF=[c for c in H.columns if c.startswith('rk_') or c.startswith('dm_')]
import json; json.dump({'base':BASEF,'rank':RANKF},open('/workspace/banma-v2-rebuild/data/feature_lists_r2.json','w'),ensure_ascii=False)
print(H.shape, len(BASEF), len(RANKF)); print(H[H.status=='entry'].groupby('rid').size().to_dict())
print(H[H.status=='entry'][['rid','name','n_starts','fin_l1','jk_n','trainer']].isna().mean().to_dict())
r26=R[(R.date>='2026-01-01')&(R.date<='2026-12-21')]; print('2026 races to 12-21',len(r26),'with tri',(r26.n_tri>0).sum(), r26.layer.value_counts().to_dict())
