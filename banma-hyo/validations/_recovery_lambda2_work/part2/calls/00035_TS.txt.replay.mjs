"use strict";
(async () => {
    const r5 = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd
pd.set_option('display.width',260)
R=pd.read_csv('results_all_slices.csv')
F=R[R['mode']=='前向き']
y=F[(F.part=='slow(上位3頭の遅さ)')&(F.action=='box4')&(F.ver=='orig')&(F.kind!='通算')]
print(y[['scheme','kind','slice','flagged','hits','roi','roi_ex_top3','zero','base_hits','base_roi']].to_string(index=False))
z=F[(F.kind=='水分帯_発走前')&(F.slice=='雨1.8-2.9')&(F.action=='box4')]
print(z[['scheme','part','ver','flagged','hits','roi','roi_ex_top3','base_hits','base_roi']].to_string(index=False))
"` });
    const u2 = await checkSubscriptionUsage({});
    console.log(r5.stdout, r5.stderr.slice(-300), String(u2).split("\n")[1]);
})().catch(e => { console.error("CELLERR", e && e.message); });
