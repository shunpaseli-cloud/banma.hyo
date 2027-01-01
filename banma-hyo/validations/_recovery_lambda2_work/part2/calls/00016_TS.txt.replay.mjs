"use strict";
(async () => {
    const { checkSubscriptionUsage } = globalThis.__stub;
    const [u, r2] = await Promise.all([checkSubscriptionUsage({}), shell({ command: `cd /home/workdir/banma-hyo && python3 -c "
import pandas as pd
H=pd.read_pickle('validations/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl');print(H[['horse','horse_key','hkey','hkey2','race_name','race_cond']].head(3).to_string())
print(H.groupby('layer').race_cond.agg(lambda s:s.value_counts().head(4).to_dict()))
print(H[H.layer=='重賞'].race_name.drop_duplicates().head(8).tolist())
A=pd.read_csv('data_dig_lambda2/outputs/a_history_2019_2022_v2.csv')
print(A.pre_race_cond.value_counts().head(12).to_dict())
print(A[A.pre_race_name.str.contains('ＢＧ|重賞|記念',na=False)].pre_race_name.drop_duplicates().head(10).tolist())
print(A.post_time_sec.notna().mean(), A.post_moisture_pct.notna().mean(), A.pre_sled_kg.notna().mean(), A.horse_key.nunique())
print('overlap names', len(set(A.horse)&set(H.horse)), H.horse.nunique())
"` })]);
    console.log(JSON.stringify(u).slice(0, 800));
    console.log(r2.stdout, r2.stderr.slice(-800));
})().catch(e => { console.error("CELLERR", e && e.message); });
