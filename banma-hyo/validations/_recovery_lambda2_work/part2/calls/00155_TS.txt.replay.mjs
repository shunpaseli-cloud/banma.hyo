"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2; ls; ls v3; python3 -c "
import pandas as pd
for f in ['B_feat_v3.pkl','A_horses.pkl','A_races.pkl','B_race_v3.pkl','C_horse_scores_v4.pkl']:
  d=pd.read_pickle(f);print(f,d.shape,list(d.columns)[:60])"; sed -n 1,400p v3_ablation_part1_v2.py | head -c 9000` });
    console.log(r.stdout.slice(-14000), r.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
