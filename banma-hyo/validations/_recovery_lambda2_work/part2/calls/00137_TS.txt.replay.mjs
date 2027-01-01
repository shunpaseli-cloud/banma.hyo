"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations; python3 -c "
import pandas as pd
w=pd.read_csv('feature29_importance_20261227/_wf_rows.csv'); w['y']=w.date.astype(str).str[:4]
print(w.groupby('y').raw.apply(lambda v: v.notna().sum()).to_dict())
"; cd ${O}; python3 -c "
import pandas as pd
A=pd.read_csv('D2_agreement.csv'); print(A[A.year=='全期間'].to_string(index=False))
S=pd.read_csv('D2_summary.csv'); print(S[S.period.isin(['2020','2021','2022','2020-2022'])&S.slice.str.startswith('水分')].to_string(index=False))
"; cd /home/workdir/banma-hyo && find . -name learned_model.json -o -name learned_model_y_signals_p9.json -o -name learned_model_rain.json | sort | xargs sha256sum > ${O}/protected_after.sha256; wc -l < ${O}/protected_after.sha256; cut -c1-8 ${O}/protected_after.sha256|sort -u|tr '\\n' ' '; diff <(sort ${O}/protected_before.sha256) <(sort ${O}/protected_after.sha256) && echo SAME; ls ${O}` });
    console.log(r.stdout.slice(-6000), r.stderr.slice(-600));
    const u = await checkSubscriptionUsage({});
    console.log(JSON.stringify(u).match(/\d+(\.\d+)?% used/)?.[0]);
})().catch(e => { console.error("CELLERR", e && e.message); });
