"use strict";
(async () => {
    const r11 = await shell({ command: `cd /home/workdir/banma-hyo/validations && python3 -c "
import pandas as pd; RD=pd.read_csv('missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig')
x=RD[RD.date>='2026-11-01'].groupby('date')[['prerace_moist','pred_prevday_moisture','prev_meeting_last_moisture','prerace_src','band_prerace']].first(); print(x.to_string())
print(RD.prerace_moist.isna().sum())"` });
    console.log(r11.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
