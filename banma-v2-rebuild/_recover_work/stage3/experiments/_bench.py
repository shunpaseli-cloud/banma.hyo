import time, features as F, lightgbm as lgb
t=time.time(); d=F.load_horse_table(); print('load',time.time()-t)
tr=d[d.year<=2024]
t=time.time(); fp=F.FoldPreprocessor().fit_transform_setup(tr); X=fp.transform(tr); print('prep',time.time()-t, X.shape)
for nj in [2,4]:
    t=time.time()
    m=lgb.LGBMClassifier(num_leaves=15, learning_rate=0.05, n_estimators=300, n_jobs=nj, verbose=-1)
    m.fit(X,tr.y_top3); print('lgb nj',nj,time.time()-t)
from catboost import CatBoostClassifier, CatBoostRanker
t=time.time(); m=CatBoostClassifier(depth=6,iterations=600,verbose=0,thread_count=4,allow_writing_files=False); m.fit(X.fillna(-999),tr.y_top3); print('cat',time.time()-t)
