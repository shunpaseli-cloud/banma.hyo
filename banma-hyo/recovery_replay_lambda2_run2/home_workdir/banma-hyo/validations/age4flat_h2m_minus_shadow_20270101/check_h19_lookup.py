# h19（2019〜2021年の走歴）の馬名引きが、検証の features_history_ability.pkl の行の値と一致するか（2026年の≥4歳平場）。
import sys, numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/ops/prod/age4flat_h2m_minus')
import shadow_lib as SL
F=pd.read_pickle('/home/workdir/banma-hyo/validations/history2019_ability_test_20270101/features_history_ability.pkl')
F=F[(F.date>='2026-01-01')&(F.layer=='≥4歳平場')]
v=np.array([SL.H19.get(SL.N(h),(0.0,np.nan,np.nan)) for h in F.horse],float)
ref=F[['h19_starts','h19_top3_rate','h19_best_time']].to_numpy(float)
ok=[(np.isclose(v[:,j],ref[:,j])|(np.isnan(v[:,j])&np.isnan(ref[:,j]))).mean() for j in range(3)]
print('rows',len(F),'一致率',np.round(ok,4),'starts=0 の行',(ref[:,0]==0).mean().round(3))
