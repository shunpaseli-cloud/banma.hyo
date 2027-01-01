"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/risk_flag_0hit_20270101_lambda2";
    const [u, r] = await Promise.all([checkSubscriptionUsage({}), shell({ command: `cd /home/workdir/banma-hyo && mkdir -p ${O} && find . \\( -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' \\) -not -path '*/node_modules/*' -print0 | xargs -0 sha256sum | sort -k2 > ${O}/protected_before.sha256; wc -l < ${O}/protected_before.sha256; awk '{print $1}' ${O}/protected_before.sha256 | sort | uniq -c; cat /home/workdir/banma-v2-rebuild/share_for_lambda/ability_test/README* 2>/dev/null | head -40; ls /home/workdir/banma-v2-rebuild/share_for_lambda/ability_test/; python3 -c "
import pandas as pd
B=pd.read_csv('validations/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
def s(m):
    x=B[m];return len(x),x.hit.sum(),round(x.pay.sum()/(600*len(x))*100,2),x.zero.sum()
for a in ['2023-01-01','2023-07-01','2024-01-01','2024-07-01','2025-01-01','2025-07-01','2026-01-01']:
    for b in ['2026-12-31','2025-12-31','2026-06-30']:
        r=s((B.date>=a)&(B.date<=b))
        if abs(r[1]-362)<=3 or abs(r[3]-532)<=3: print(a,b,r)
"` })]);
    console.log(String(u).split("\n")[1]);
    console.log(r.stdout, r.stderr.slice(-400));
})().catch(e => { console.error("CELLERR", e && e.message); });
