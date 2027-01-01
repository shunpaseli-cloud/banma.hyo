import pandas as pd
O='/home/workdir/banma-v2-rebuild/experiments/outputs/'
a=pd.read_csv(O+'forward_predictions_all_v1.csv'); b=pd.read_csv(O+'forward_predictions_all.csv')
m=a.merge(b,on=['rid','umaban'],suffixes=('1','2'))
print(len(m),'順位が変わった馬',int((m.rank1!=m.rank2).sum()),'レース',m[m.rank1!=m.rank2].rid.nunique(),'スコア最大差',round(float((m.score1-m.score2).abs().max()),4))
x=m[(m.rank1!=m.rank2)&((m.rank1<=4)|(m.rank2<=4))]
print(x.groupby('rid').apply(lambda g: list(zip(g.umaban,g.rank1,g.rank2))).to_string())
a=pd.read_csv(O+'forward_pred_20270102_v1.csv'); b=pd.read_csv(O+'forward_pred_20270102.csv'); print('1月2日ファイル同一(rid,rank,umaban)', a[['rid','rank','umaban']].equals(b[['rid','rank','umaban']]))
