"use strict";
(async () => {
    const r7 = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd
G=pd.read_csv('eval_run_1/grid_posthoc_2024_2026.csv'); S=pd.read_csv('selection_grid_2023_le3.csv')
M=G.merge(S[['feature_set','w','composite_2023','roi_2023','hits_2023']],on=['feature_set','w'])
print((M.le3_roi>112.76).sum(),'of 70 beat 112.76 posthoc'); print((M.le3_hits>163).sum(),'beat hits')
print(M.sort_values('le3_roi',ascending=False).head(8)[['feature_set','w','le3_hits','le3_roi','le3_roi_ex_top3','le3_zero','roi_2023','composite_2023']].to_string(index=False))
print(M[M.feature_set.isin(['owner','dnf','breeder','jockey'])].sort_values(['feature_set','w'])[['feature_set','w','le3_hits','le3_roi','le3_roi_ex_top3','le3_zero','hits_2023','roi_2023']].to_string(index=False))
print('corr roi2023 vs posthoc',M.roi_2023.corr(M.le3_roi).round(3))
"; grep -n "113.20" -B2 -A2 /home/workdir/banma-hyo/validations/dug_data_effect_20270101/report.md | head -20`, block_until_ms: 60000 });
    console.log(r7.stdout, r7.stderr.slice(-500));
    const u = await (await import("bot/support")).checkSubscriptionUsage({});
    console.log(JSON.stringify(u).slice(0, 400));
    const s = await shell({ command: `cd /home/workdir/banma-hyo && find . -name learned_model.json -o -name learned_model_y_signals_p9.json -o -name learned_model_rain.json | sort | xargs sha256sum > ${O}/protected_after.sha256; wc -l < ${O}/protected_after.sha256; cut -c1-8 ${O}/protected_after.sha256|sort -u|tr '\\n' ' '; diff <(sort ${O}/protected_before.sha256) <(sort ${O}/protected_after.sha256) && echo SAME` });
    console.log(s.stdout, s.stderr);
})().catch(e => { console.error("CELLERR", e && e.message); });
