import time, numpy as np, pandas as pd, warnings, json
warnings.filterwarnings('ignore')
H=pd.read_pickle('_zb_horses.pkl')
RAW=[c for c in json.load(open('_raw_feature_list.json')) if c!='career_fs_mean']
cols=RAW+[c+'__z' for c in RAW if c+'__z' in H.columns]+[c+'__rp' for c in RAW if c+'__rp' in H.columns]
X=H[cols].astype(float).values; y=H.placed.astype(int).values
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
t=time.time(); HistGradientBoostingClassifier(max_iter=100,early_stopping=False).fit(X,y); print('hgb100',X.shape,time.time()-t, flush=True)
t=time.time(); RandomForestClassifier(n_estimators=200,max_depth=8,n_jobs=-1,random_state=0).fit(np.nan_to_num(X),y); print('rf',time.time()-t, flush=True)
