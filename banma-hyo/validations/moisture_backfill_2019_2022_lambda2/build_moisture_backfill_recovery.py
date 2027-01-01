#!/usr/bin/env python3
# 復旧: 発走前に分かる水分（直前レースの公式水分・前の開催日の最終レースの公式水分）を2019〜2026年で作り、公式水分との誤差を出す。
import pandas as pd, json, os, sys
MB='/workspace/banma-hyo/validations/moisture_backfill_2019_2022_lambda2'
rm=pd.read_csv('/workspace/banma-hyo/data_dig_lambda2/outputs/races_moisture_payout_2019_2026_recovery.csv')
out=rm[['rid','date','race_no','start' if 'start' in rm else '発走時刻','prev_race_moist','prev_meeting_date','prev_meeting_last_moist','moist']].rename(columns={'moist':'post_official_moisture','発走時刻':'start_time'})
def band(v): return None if pd.isna(v) else ('乾' if v<1.8 else ('雨' if v<3.0 else '重'))
p=MB+'/moisture_backfill_prerace_2019_2026_recovery.csv'
if os.path.exists(p): sys.exit('exists')
out.to_csv(p,index=False)
res={}
for lo,hi,lab in [('2019-01-01','2022-12-31','2019-2022'),('2023-01-02','2026-12-21','2023-2026')]:
    x=out[(out.date>=lo)&(out.date<=hi)]; res[lab]={}
    for c in ['prev_race_moist','prev_meeting_last_moist']:
        m=x[c].notna()&x.post_official_moisture.notna()
        e=(x[c]-x.post_official_moisture)[m].abs()
        bb=(x[c][m].map(band)==x.post_official_moisture[m].map(band)).mean()
        res[lab][c]=dict(n=int(m.sum()),mae=round(float(e.mean()),4),band_agree=round(float(bb),4))
res['record']={'2019-2022':{'prev_race_moist_mae':0.050,'prev_meeting_last_moist_mae':0.393,'v2_formula_prevday_mae':0.414,'v2_plus_1R_mae':0.110}}
json.dump(res,open(MB+'/moisture_accuracy_recovery.json','w'),ensure_ascii=False,indent=1); print(json.dumps(res,ensure_ascii=False))
