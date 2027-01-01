"use strict";
(async () => {
    const r8 = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd
pd.set_option('display.width',250)
R=pd.read_csv('results_all_slices.csv'); F=R[R['mode']=='前向き']
print(F[(F.kind!='通算')&(F.candidate.isin(['基準','z_sire_t3','z_sire_win','z_combo','z_damsire_t3']))].pivot_table(index=['kind','slice'],columns=['scheme','candidate'],values='roi').round(1).to_string())
print(F[(F.kind!='通算')&(F.candidate.isin(['基準','z_sire_t3','z_sire_win','z_combo','z_damsire_t3']))].pivot_table(index=['kind','slice'],columns=['scheme','candidate'],values='hits').to_string())
print(F[(F.d_roi>0)&(F.candidate!='基準')][['scheme','candidate','kind','slice','races','hits','roi','roi_ex_top3','base_roi_ex_top3','d_hits','d_roi']].to_string(index=False))
L=pd.read_csv('forward_selection_log.csv'); print(L[L.candidate.isin(['全特徴量から選択','z_sire_t3','z_sire_win'])].to_string(index=False))
G=pd.read_csv('grid_posthoc_2024_2026.csv'); print(G.sort_values('roi',ascending=False).head(8).to_string(index=False))
"` });
    console.log(r8.stdout, r8.stderr.slice(-300));
})().catch(e => { console.error("CELLERR", e && e.message); });
