"use strict";
(async () => {
    const r13 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 shadow_rule.py --date 2026-12-21 --scores verify/baseline_scores_as_horse_scores.csv --card /home/workdir/banma-hyo/results_20261228_21/repo/frontend/src/data/racecards/racecard_2026-12-21.json --version hist; python3 -c "
import pandas as pd
A=pd.read_csv('eval_run_1/added_races.csv')
for ver,g in A.groupby('ver'):
    g=g.assign(gain=g.box4_pay-g.base_pay)
    print(ver,'added',len(g),'box4 hits',int(g.box4_hit.sum()),'base hits',int(g.base_hit.sum()),'extra stake',len(g)*1800,'gain total',g.gain.sum())
    print(g.sort_values('gain',ascending=False)[['rid','layer','prerace_moist','add_umaban','base_pay','box4_pay','gain']].head(6).to_string(index=False))
    t=g.sort_values('gain',ascending=False)
    print('gain excl top1',t.gain.iloc[1:].sum(),'excl top3',t.gain.iloc[3:].sum())
"` });
    console.log(r13.stdout, r13.stderr.slice(-300));
})().catch(e => { console.error("CELLERR", e && e.message); });
