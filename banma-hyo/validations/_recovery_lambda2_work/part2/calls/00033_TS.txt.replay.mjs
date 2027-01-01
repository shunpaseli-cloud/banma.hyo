"use strict";
(async () => {
    const r3 = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd
pd.set_option('display.width',260)
R=pd.read_csv('results_all_slices.csv')
x=R[(R.kind=='通算')][['mode','scheme','part','action','ver','flagged','flagged_zero_rate','base_zero_rate','flagged_base_hits','bought','hits','hit_rate','roi','roi_ex_top3','zero','d_hits','d_roi']]
print(x[x['mode']=='前向き'].sort_values('roi',ascending=False).to_string(index=False))
print(x[x['mode']=='事後選択'].sort_values('roi',ascending=False).head(16).to_string(index=False))
D=pd.read_csv('signal_deciles_2024_2026.csv')
print(D[(D.ver=='hist')&(D.feat=='z_time_w3')].pivot_table(index='decile',columns='part',values=['zero_rate','roi']).to_string())
"` });
    console.log(r3.stdout, r3.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
