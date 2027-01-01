"use strict";
(async () => {
    const mk = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import pandas as pd, numpy as np
O='/home/workdir/banma-hyo/validations/pedigree_20270101_lambda2'
R=pd.read_csv(f'{O}/results_all_slices.csv'); G=pd.read_csv(f'{O}/grid_posthoc_2024_2026.csv')
imp=R[(R.d_roi>0)&(R.candidate!='基準')].copy()
imp['区分']=np.where(imp.d_hits<0,'回収率改善のみ',np.where(imp.d_hits==0,'回収率改善（的中同数）','回収率・的中とも改善'))
imp.to_csv(f'{O}/roi_improvement_list.csv',index=False,encoding='utf-8-sig')
g=G[G.roi>96.59].copy(); g['区分']=np.where(g.hits<362,'回収率改善のみ',np.where(g.hits==362,'回収率改善（的中同数）','回収率・的中とも改善'))
g.to_csv(f'{O}/roi_improvement_grid_posthoc.csv',index=False,encoding='utf-8-sig')
out=[]
def t(df,title,cols):
    out.append(f'\\n**{title}**\\n\\n| '+' | '.join(cols)+' |\\n|'+'---|'*len(cols))
    for _,r in df.iterrows(): out.append('| '+' | '.join(str(r[c]) for c in cols)+' |')
C=['mode','scheme','candidate','hits','hit_rate','roi','roi_ex_top3','zero','d_hits','d_roi','d_zero']
t(R[R.kind=='通算'][C],'通算（2024年1月1日〜2026年12月21日、5,191R）',C)
for kind in ['年','層','水分帯_発走前','走歴0〜2走の馬を含むレース']:
    x=R[(R['mode']=='前向き')&(R.kind==kind)]
    out.append(f'\\n**前向き・{kind}**（的中 / 回収率% / 上位3R除く% / 0頭）\\n')
    sl=list(x.slice.unique()); out.append('| 方式 | 案 | '+' | '.join(sl)+' |'); out.append('|'+'---|'*(len(sl)+2))
    for (sc,cn),gg in x.groupby(['scheme','candidate'],sort=False):
        gg=gg.set_index('slice'); out.append(f'| {sc} | {cn} | '+' | '.join(f"{int(gg.loc[s].hits)} / {gg.loc[s].roi} / {gg.loc[s].roi_ex_top3} / {int(gg.loc[s].zero)}" for s in sl)+' |')
t(imp[imp['mode']=='前向き'][['scheme','candidate','kind','slice','races','hits','roi','roi_ex_top3','base_roi_ex_top3','d_hits','d_roi','区分']],'前向きで回収率が基準を上回った区分（roi_improvement_list.csv）',['scheme','candidate','kind','slice','races','hits','roi','roi_ex_top3','base_roi_ex_top3','d_hits','d_roi','区分'])
t(g.sort_values('roi',ascending=False)[['feature','part','scope','w','hits','hit_rate','roi','roi_ex_top3','zero','区分']],'事後（2024〜2026年の全グリッド）で回収率が基準を上回った設定（roi_improvement_grid_posthoc.csv）',['feature','part','scope','w','hits','hit_rate','roi','roi_ex_top3','zero','区分'])
P=pd.read_csv(f'{O}/predictive_power.csv')
t(P[P.period=='2024〜2026'][['group','segment','n','top3_rate','auc_z_sire_t3','auc_z_sire_win','auc_z_damsire_t3','auc_z_sib_t3','auc_z_sire_band','auc_z_combo','auc_z_time_w3']],'予測力（2024〜2026年、3着内に対するAUC。0.5=無関係。参考に補正持ち時計 z_time_w3）',['group','segment','n','top3_rate','auc_z_sire_t3','auc_z_sire_win','auc_z_damsire_t3','auc_z_sib_t3','auc_z_sire_band','auc_z_combo','auc_z_time_w3'])
t(P[(P.period=='2024〜2026')&(P.group=='モデル4〜7位')][['segment','z_sire_t3_t3_下','z_sire_t3_t3_中','z_sire_t3_t3_上','z_sib_t3_t3_下','z_sib_t3_t3_上','z_combo_t3_下','z_combo_t3_上']],'モデル4〜7位の馬の3着内率（特徴量の三分位別、2024〜2026年）',['segment','z_sire_t3_t3_下','z_sire_t3_t3_中','z_sire_t3_t3_上','z_sib_t3_t3_下','z_sib_t3_t3_上','z_combo_t3_下','z_combo_t3_上'])
open(f'{O}/report_tables.md','w').write('\\n'.join(out)+'\\n'); print('ok',len(imp),len(g))
`;
    await writeFile({ path: O + "/make_report_tables.py", contents: mk });
    const r9 = await shell({ command: `cd ${O} && python3 make_report_tables.py; cd /home/workdir/banma-hyo && find . \\( -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' \\) -not -path '*/node_modules/*' -print0 | xargs -0 sha256sum | sort -k2 > ${O}/protected_after.sha256; comm -23 ${O}/protected_before.sha256 ${O}/protected_after.sha256 | wc -l; wc -l < ${O}/protected_after.sha256; awk '{print $1}' ${O}/protected_after.sha256 | sort -u | wc -l; date '+%H:%M'; python3 -c "
import pandas as pd; g=pd.read_csv('${O}/roi_improvement_grid_posthoc.csv'); print(g[['feature','part','scope','w','hits','roi','roi_ex_top3','区分']].to_string(index=False))"` });
    const u2 = await checkSubscriptionUsage({});
    console.log(r9.stdout, r9.stderr.slice(-300), String(u2).split("\n")[1]);
})().catch(e => { console.error("CELLERR", e && e.message); });
