import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',300)
R=pd.read_pickle("_races_enriched.pkl")
CATS=['0頭絡み','1頭絡み','2頭絡み','的中']
R['is0']=(R.cat=='0頭絡み').astype(int); R['is1']=(R.cat=='1頭絡み').astype(int); R['is2']=(R.cat=='2頭絡み').astype(int); R['is3']=(R.cat=='的中').astype(int)
R['gate3']=(R.top3_mass>0.6583)&(R.gap12_sd<1.0448)
# production recommendation from 12/29: <=3歳 -> gate3, others -> prod_reco (past_form gate)
R['reco_1229']=np.where(R.layer=='≤3歳', R.gate3, R.prod_reco.astype(bool))
def tab(df, col):
    g=df.groupby(col, observed=True)
    out=pd.DataFrame({'R数':g.size(),'0頭絡み':g.is0.sum(),'1頭絡み':g.is1.sum(),'2頭絡み':g.is2.sum(),'3頭的中':g.is3.sum(),'同着例外':g.size()-g.is0.sum()-g.is1.sum()-g.is2.sum()-g.is3.sum(),
                      '的中':g.hit.sum(),'払戻':g.pay.sum()})
    for c,n in [('0頭絡み','0頭率'),('1頭絡み','1頭率'),('2頭絡み','2頭率'),('3頭的中','3頭率')]:
        out[n]=(out[c]/out['R数']*100).round(2)
    out['的中率']=(out['的中']/out['R数']*100).round(2)
    out['回収率']=(out['払戻']/(600*out['R数'])*100).round(2)
    out['0頭構成比']=(out['0頭絡み']/df.is0.sum()*100).round(2)
    return out.drop(columns=['払戻'])
R['season']=R.month.map(lambda m: '冬(12-2月)' if m in (12,1,2) else '春(3-5月)' if m in (3,4,5) else '夏(6-8月)' if m in (6,7,8) else '秋(9-11月)')
R['rband']=pd.cut(R.race_no,[0,3,6,9,12],labels=['1-3R','4-6R','7-9R','10-12R'])
R['fband']=pd.cut(R.n_runners,[0,7,8,9,10,20],labels=['〜7頭','8頭','9頭','10頭','11頭〜'])
R['mband']=pd.cut(R.moisture,[-1,1.0,1.5,2.0,2.5,3.0,3.5,20],labels=['<1.0','1.0-1.4','1.5-1.9','2.0-2.4','2.5-2.9','3.0-3.4','>=3.5'])
R['tband']=pd.cut(R.temp_c,[-40,-10,-5,0,5,10,15,40],labels=['<-10','-10〜-5','-5〜0','0〜5','5〜10','10〜15','>=15'])
R['night_']=np.where(R.post_hour.isna(),'不明',np.where(R.post_hour>=17,'ナイター(17時以降)','昼間'))
R['pband']=pd.cut(R.precip_day,[-0.1,0,1,5,100],labels=['0mm','0-1mm','1-5mm','>5mm'])
outs={}
outs['layer']=tab(R,'layer'); outs['year']=tab(R,'year'); outs['year_layer']=tab(R,['year','layer'])
outs['season']=tab(R,'season'); outs['month']=tab(R,'month'); outs['rband']=tab(R,'rband'); outs['field']=tab(R,'fband')
outs['moisture']=tab(R,'mband'); outs['moisture_layer']=tab(R,['layer','mband'])
outs['temp']=tab(R,'tband'); outs['night']=tab(R,'night_'); outs['weather_txt']=tab(R,'weather_txt')
outs['precip']=tab(R[R.precip_day.notna()],'pband'); outs['scratch']=tab(R,'n_scratch_race')
for k,v in outs.items():
    print("=====",k); print(v.to_string()); v.to_csv(f"t1_{k}.csv")
# gate residual
print("===== gate residual")
rows=[]
for scope,df in [('全期間',R),('2025年選別',R[R.p_val2025]),('2026年テスト',R[R.p_test2026]),('確認期間',R[R.p_check]),('2023-24',R[R.p_learn2324])]:
    for lab,sub in [('≤3歳 全',df[df.layer=='≤3歳']),('≤3歳 ゲート通過',df[(df.layer=='≤3歳')&df.gate3]),('≤3歳 ゲート不通過',df[(df.layer=='≤3歳')&~df.gate3]),
                    ('≥4歳平場 全',df[df.layer=='≥4歳平場']),('≥4歳平場 推奨(prod_reco)',df[(df.layer=='≥4歳平場')&df.prod_reco.astype(bool)]),
                    ('重賞 全',df[df.layer=='重賞']),('12/29以降推奨ルール 通過 全層',df[df.reco_1229]), ('全層 全',df)]:
        rows.append(dict(期間=scope,区分=lab,R数=len(sub),的中=int(sub.hit.sum()),的中率=round(sub.hit.mean()*100,2) if len(sub) else np.nan,
            回収率=round(sub.pay.sum()/(600*len(sub))*100,2) if len(sub) else np.nan, **{c:int((sub.cat==c).sum()) for c in CATS},
            **{'0頭率':round((sub.cat=='0頭絡み').mean()*100,2) if len(sub) else np.nan}))
G=pd.DataFrame(rows); print(G.to_string()); G.to_csv("t1_gate_residual.csv",index=False)
R.to_pickle("_races_enriched.pkl")
