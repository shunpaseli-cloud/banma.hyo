"""前向き評価 v1（水分すべて欠損）と v2（前走水分・前開催日平均にレース後公表値を使用）の比較"""
import pandas as pd, json
O='/home/workdir/banma-v2-rebuild/experiments/outputs/'
a=pd.read_csv(O+'forward_predictions_all_v1.csv'); b=pd.read_csv(O+'forward_predictions_all.csv')
ba=a.groupby('rid').agg(date=('date','first'),layer=('layer','first'),box_v1=('box','first'))
bb=b.groupby('rid').box.first().rename('box_v2')
m=ba.join(bb); m['changed']=m.box_v1!=m.box_v2
ea=pd.read_csv(O+'forward_eval_races_v1.csv').set_index('rid'); eb=pd.read_csv(O+'forward_eval_races.csv').set_index('rid')
for c in ['hit','pay','zero','k_placed']:
    m[c+'_v1']=ea[c]; m[c+'_v2']=eb[c]
m.reset_index().to_csv(O+'forward_v1_v2_box_diff.csv',index=False,encoding='utf-8-sig')
print(m[m.changed].to_string())
print('changed', int(m.changed.sum()), 'of', len(m), m.groupby('date').changed.sum().to_dict())
f1=pd.read_csv(O+'forward_features_v1.csv.gz'); f2=pd.read_csv(O+'forward_features.csv.gz')
for c in ['prev_moisture','moist_prev_race_same_day','moist_prevday_mean','prev_moist_vs_prevrace','prev_moist_vs_prevday','band_n_prev']:
    print(c, 'v1欠損', int(f1[c].isna().sum()), 'v2欠損', int(f2[c].isna().sum()), f2.groupby('date')[c].apply(lambda s:int(s.isna().sum())).to_dict())
print(open(O+'run_forward_eval.log').read()[:1500])
