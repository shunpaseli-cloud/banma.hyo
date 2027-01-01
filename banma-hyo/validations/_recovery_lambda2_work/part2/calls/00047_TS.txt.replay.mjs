"use strict";
(async () => {
    const r7 = await shell({ command: `cd /home/workdir/banma-hyo && python3 -c "
import json,pandas as pd
b=json.load(open('results_20261228_21/repo/frontend/src/data/band_prevday.json'));d=b['days']['2026-12-21'];print({k:(v if not isinstance(v,(dict,list)) else '...') for k,v in d.items()})
RD=pd.read_csv('validations/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig')
print('dates with >1 prerace value', (RD.groupby('date').prerace_moist.nunique()>1).sum())
A=pd.read_csv('validations/rain_slow_4box_fixed_20270101_lambda2/eval_run_1/added_races.csv')
print(A.groupby('ver').date.apply(lambda s: sorted(s[s>='2026-11-01'].unique())).to_dict())
print(A.groupby(['ver']).date.agg(['min','max','nunique']))
"; ls results_20261228_21/repo/frontend/src/data/racecards/; ls /home/workdir/banma-hyo/shadow_records/prod_backfill_20261228_30/` });
    console.log(r7.stdout, r7.stderr.slice(-400));
})().catch(e => { console.error("CELLERR", e && e.message); });
