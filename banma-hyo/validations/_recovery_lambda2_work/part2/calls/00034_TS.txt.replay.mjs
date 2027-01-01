"use strict";
(async () => {
    const r4 = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd
pd.set_option('display.width',260)
R=pd.read_csv('results_all_slices.csv')
F=R[R['mode']=='前向き']
# overall summary per action x part x ver x scheme: roi diff
p=F[F.kind=='通算'].pivot_table(index=['part','action'],columns=['ver','scheme'],values='d_roi').round(2)
print(p.to_string())
p=F[F.kind=='通算'].pivot_table(index=['part','action'],columns=['ver','scheme'],values='d_hits')
print(p.to_string())
cols=['slice','flagged','bought','hits','hit_rate','roi','roi_ex_top3','zero','base_hits','base_roi','base_roi_ex_top3']
for (pk,act,ver,sc) in [('slow(上位3頭の遅さ)','box4','hist','移動窓1年'),('slow(上位3頭の遅さ)','box4','hist','拡大型'),('gap(差)','skip','hist','拡大型'),('gap(差)','skip','hist','移動窓1年')]:
    y=F[(F.part==pk)&(F.action==act)&(F.ver==ver)&(F.scheme==sc)&(F.kind!='通算')]
    print('##',pk,act,ver,sc); print(y[['kind']+cols].to_string(index=False))
"; python3 -c "
import pandas as pd
L=pd.read_csv('${O}/forward_selection_log.csv')
print(L[(L.ver=='hist')&L.part.isin(['slow(上位3頭の遅さ)','gap(差)'])&L.action.isin(['box4','skip'])][['split','part','action','chosen','train_roi','train_flagged','test_flagged']].to_string(index=False))
"` });
    console.log(r4.stdout, r4.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
