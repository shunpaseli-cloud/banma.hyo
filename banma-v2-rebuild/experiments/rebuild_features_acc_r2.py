#!/usr/bin/env python3
# 精度回復 r2 特徴量（r2 層定義を継承＋減量・調整タイム・賞金帯・前開催日水分・レース内 z/rp/dm/gap）（層=重賞ルール→出走馬の最小年齢≤3で≤3歳。重賞名から白菊賞・いちい賞・青雲賞・はまなす賞を除外）（発走前情報のみ）。元の rebuild_features_v2.py（211列）は消失したため、新規に作り直した版。
import re, unicodedata, sys, numpy as np, pandas as pd
BASE='/workspace/banma-v2-rebuild/data/base_runs_v2.pkl'
KIT='/workspace/banma-hyo/validations/h_pipeline_extend_20270101/racecard_grokbot/test_%s/entries_%s.csv'
OUT='/workspace/banma-v2-rebuild/data/features_acc_r2.pkl'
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
            sled=float(x.sled_weight),bw=np.nan,mark='',sex=N(x.sex),age=int(x.age),jockey=N(x.jockey),trainer='',time=np.nan))
    for rid,g in e.groupby('rid'):
        R=pd.concat([R,pd.DataFrame([dict(rid=rid,date=g.date.iloc[0],race_no=int(g.race_no.iloc[0]),race_name=N(g.race_name.iloc[0]),cond='',wcond='',moisture=np.nan,tri_combo='',tri_pay=np.nan,n_tri=0)])])
if ents: H=pd.concat([H,pd.DataFrame(ents)],ignore_index=True)
# trainer for entries: carry from horse's last run
R['graded']=R.race_name.map(is_graded)
minage=H.groupby('rid').age.min(); R['young']=(R.rid.map(minage)<=3).astype(int)
R['layer']=np.where(R.graded==1,'重賞',np.where(R.young==1,'≤3歳','≥4歳平場'))
cc=R.race_name.map(cls); R['cls']=[a for a,b in cc]; R['cls_sub']=[b for a,b in cc]
H=H.drop(columns=[c for c in ['race_no'] if c in H.columns]).merge(R[['rid','race_no','race_name','moisture','graded','young','layer','cls','cls_sub','tri_pay','tri_combo','prize1']],on='rid',how='left')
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

H=H.copy()
MK={'☆':10,'△':20,'▲':20,'★':10}
H['genkyo']=H.mark.fillna('').map(lambda m:MK.get(m,0)).astype(float)
# entries: jockey の直近の減量印（発走前の騎手区分）
last_mk=H[H.status!='entry'].groupby('jockey').genkyo.last()
e=H.status=='entry'; H.loc[e,'genkyo']=H.loc[e,'jockey'].map(last_mk).fillna(0)
H['sled_base']=H.sled+H.genkyo
# prize: entries は同じクラス表記の直近90日中央値
H['cls_tok']=H.race_name.map(lambda n: (re.search(r'([23]歳)?[A-DＡ-Ｄ][1-4]?-\d+', N(n).replace('－','-')) or [None])[0] if isinstance(n,str) else None)
hist=H[(H.status!='entry')&H.prize1.notna()]
recent=hist[hist.date>=hist.date.max()-pd.Timedelta(days=120)]
tokmed=recent.groupby('cls_tok').prize1.median(); clsmed=recent.groupby('cls').prize1.median()
H.loc[e,'prize1']=H.loc[e,'cls_tok'].map(tokmed)
H.loc[e&H.prize1.isna(),'prize1']=H.loc[e&H.prize1.isna(),'cls'].map(clsmed)
H.loc[e&H.graded.eq(1)&H.prize1.isna(),'prize1']=hist[hist.graded==1].prize1.median()
H['lprize']=np.log1p(H.prize1)
g=H.groupby('name',sort=False)
H['lprize_prev']=g.lprize.shift(1); H['lprize_diff']=H.lprize-H.lprize_prev
H['lprize_max5']=g.lprize.transform(lambda x:x.shift(1).rolling(5,min_periods=1).max())
# adjusted time: 同日・同クラスの完走タイム中央値との差
H['dcls']=H.date.astype(str)+'|'+H.cls.astype(str)
med=H[H.fin.notna()].groupby('dcls').time.median(); dmed=H[H.fin.notna()].groupby('date').time.median()
H['adj_time']=H.time-H.dcls.map(med)
H['day_time']=H.time-H.date.map(dmed)
g=H.groupby('name',sort=False)
H['prev_adj_time']=g.adj_time.shift(1); H['prev_day_time']=g.day_time.shift(1); H['prev_time']=g.time.shift(1)
H['best3_adj_time']=g.adj_time.transform(lambda x:x.shift(1).rolling(3,min_periods=1).min())
H['mean3_adj_time']=g.adj_time.transform(lambda x:x.shift(1).rolling(3,min_periods=1).mean())
H['best3_day_time']=g.day_time.transform(lambda x:x.shift(1).rolling(3,min_periods=1).min())
H['prev_start_moisture']=g.moisture.shift(1); H['prev_start_sled']=g.sled_base.shift(1)
H['sled_base_diff']=H.sled_base-H.prev_start_sled
H['win10']=g.win.transform(lambda x:x.shift(1).rolling(10,min_periods=1).mean())
H['top3_10']=g.top3.transform(lambda x:x.shift(1).rolling(10,min_periods=1).mean())
H['finscore']=(H.field-H.fin)/(H.field-1)
g=H.groupby('name',sort=False)
H['prev_finscore']=g.finscore.shift(1); H['finscore_mean3']=g.finscore.transform(lambda x:x.shift(1).rolling(3,min_periods=1).mean())
H['rest_days']=H.days_since; H['long_rest']=(H.days_since>=35).astype(float)
# 前開催日の平均水分（前日以前の最終開催日の全レース平均）
dm=H[H.status!='entry'].groupby('date').moisture.mean().sort_index()
dates=sorted(H.date.unique()); prev={}
for d in dates:
    p=dm[dm.index<d]; prev[d]=p.iloc[-1] if len(p) else np.nan
H['prevday_moist']=H.date.map(prev)
H['moist_gap_prevstart']=H.prev_start_moisture-H.prevday_moist
# 前走とのクラス・賞金変化（昇級/降級）
H['cls_up']=(H.cls_diff<0).astype(float); H['cls_down']=(H.cls_diff>0).astype(float)
# 騎手の直近90日複勝率
t=H[['jockey','date','top3']].copy(); t['n']=t.top3.notna().astype(float); t['top3']=t.top3.fillna(0)
a=t.groupby(['jockey','date'])[['top3','n']].sum().reset_index().sort_values('date')
out=[]
for jk,gg in a.groupby('jockey'):
    gg=gg.set_index('date'); r=gg[['top3','n']].rolling('90D').sum().shift(1) if False else gg[['top3','n']].rolling('90D',closed='left').sum()
    r['jockey']=jk; out.append(r.reset_index())
a=pd.concat(out); H=H.merge(a.rename(columns={'top3':'jk90_t','n':'jk90_n'}),on=['jockey','date'],how='left')
H['jk90_top3']=(H.jk90_t.fillna(0)+0.3*10)/(H.jk90_n.fillna(0)+10)
H=H.sort_values(['date','race_no','horse_no']).reset_index(drop=True)
KEY=['sled','sled_base','genkyo','top3_mean_all','top3_mean5','win10','top3_10','fin_n_mean5','tgap_mean3','tgap_l1','prev_adj_time','best3_adj_time','mean3_adj_time','best3_day_time','jk_top3','jk90_top3','tr_top3','finn_ewm','win_mean_all','bw_prev','cls_diff','sled_diff','sled_base_diff','lprize_diff','lprize_max5','prev_finscore','finscore_mean3','days_since','age','n_starts']
new={}
for c in KEY:
    gr=H.groupby('rid')[c]; mu=gr.transform('mean'); sd=gr.transform('std')
    new[c+'__rp']=gr.rank(pct=True); new[c+'__dm']=H[c]-mu; new[c+'__z']=(H[c]-mu)/sd.replace(0,np.nan)
    new[c+'__gap']=H[c]-gr.transform('min')
H=pd.concat([H,pd.DataFrame(new)],axis=1)
H['rel']=np.select([H.fin==1,H.fin==2,H.fin==3],[3,2,1],0)
pd.to_pickle(H,OUT)
BASEF=['age','sex_c','sled','sled_base','genkyo','gate','horse_no','field','young','graded','cls','cls_sub','month','bw_prev','bw_chg_prev','sled_prev','sled_diff','sled_base_diff','cls_prev','cls_diff','cls_up','cls_down','moist_prev','prev_start_moisture','prev_start_sled','prevday_moist','moist_gap_prevstart','field_prev','graded_prev','days_since','long_rest','n_starts',
 'fin_best5','tgap_best5','finn_ewm','n_same_cls','top3_same_cls','jk_n','jk_win','jk_top3','jk90_top3','tr_n','tr_win','tr_top3','age_sled','lprize','lprize_prev','lprize_diff','lprize_max5','prev_adj_time','prev_day_time','prev_time','best3_adj_time','mean3_adj_time','best3_day_time','win10','top3_10','prev_finscore','finscore_mean3']+[f'{a}_l{k}' for a in ['fin','finn','tgap'] for k in range(1,6)]+[f'{c}_{s}' for c in ['win','top3','fin_n','tgap'] for s in ['mean_all','mean5','mean3']]
RANKF=list(new.keys())
import json; json.dump({'base':BASEF,'rank':RANKF},open('/workspace/banma-v2-rebuild/data/feature_lists_acc_r2.json','w'),ensure_ascii=False)
print(H.shape,len(BASEF),len(RANKF),len(BASEF)+len(RANKF))
E=H[H.status=='entry']; print(E[['genkyo','prize1','prev_adj_time','prevday_moist','jk90_top3']].describe().round(2).to_string())
print(E.groupby('rid').prize1.first().to_dict())
