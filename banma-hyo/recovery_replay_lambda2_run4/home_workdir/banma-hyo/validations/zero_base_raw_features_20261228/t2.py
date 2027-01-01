import time, numpy as np, pandas as pd, warnings
warnings.filterwarnings('ignore')
t=time.time()
H=pd.read_pickle('_zb_horses.pkl')
print('load',time.time()-t, H.shape, flush=True)
from sklearn.ensemble import HistGradientBoostingClassifier
cols=['prev_fs','last5_fs_mean','past_form','sled','age']
X=H[cols].astype(float).values
y=H.placed.astype(int).values
t=time.time()
m=HistGradientBoostingClassifier(max_iter=50,early_stopping=False).fit(X,y)
print('hgb',time.time()-t, flush=True)
