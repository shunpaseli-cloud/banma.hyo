"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd,numpy as np
F=pd.read_pickle('B_feat.pkl')
FO=['w_rel','w_delta_prev','w_minus_best_top3','best_top3_missing','female','age_months','c_form_last1','form_avg3','win_rate5','top3_rate5','log_starts','log_days_since','no_history','last_dnf','class_change','class_unknown_or_switch','scratch_hist','elo_0','elo_1']
print(F[FO].isna().sum()[lambda s:s>0])
" ; sed -e "s/C_o_score.npz/C_o_score_v2.npz/g; s/C_o_info.json/C_o_info_v2.json/g; s/C_horse_scores.pkl/C_horse_scores_v2.pkl/g; s/Xf=g\\[FO\\].values.astype(float)/Xf=np.nan_to_num(g[FO].values.astype(float))/" stageC_scores.py > stageC_scores_v2.py && sed -i '2a # v2: O層の特徴に欠損(NaN)があり PL が全て NaN になった v1 の不具合を直した版（欠損は0）。v1の出力は残してある。' stageC_scores_v2.py && grep -n "nan_to_num(g\\|_v2" stageC_scores_v2.py | head && PYTHONDONTWRITEBYTECODE=1 python3 stageC_scores_v2.py 2>&1 | tail -5 && python3 -c "
import pandas as pd,numpy as np
S=pd.read_pickle('C_horse_scores_v2.pkl'); print(S.groupby([S.date.str[:4],'layer']).score.apply(lambda v: round(np.isfinite(v).mean(),3)).unstack())"`, block_until_ms: 600000 });
    console.log(r.stdout.slice(-3000), r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
