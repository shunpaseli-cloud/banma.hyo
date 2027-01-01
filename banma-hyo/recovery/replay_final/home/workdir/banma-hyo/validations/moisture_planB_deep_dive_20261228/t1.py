import sys, time; sys.path.insert(0,'.')
import lib, numpy as np
from lib import *
t=time.time()
for lam in [1,3,10,30,100]:
    m=fit_mult(races_in('inner_train_2023_2024'),'base',0.0,lam)
    Ev=evaluate(lambda x: ('base',0.0,m))
    a=summ(Ev,'inner_val_2025'); tr=summ(Ev,'inner_train_2023_2024')
    print(lam, round(time.time()-t,1), 'val',a,'train',tr, 'bw',round(m[2],3), dict(zip([EN.FEATS29[j] for j in FREE], np.round(m[FREE],3))))
