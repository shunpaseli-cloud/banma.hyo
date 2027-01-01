"use strict";
(async () => {
    const fin = await shell({ command: `cd ${O} && python3 -c "
import pandas as pd; c=pd.read_csv('eval_run_1/conflicts.csv'); print(c.groupby('ver').size().to_dict())
A=pd.read_csv('eval_run_1/added_races.csv'); print('added',len(A),'box4 hits',A.box4_hit.sum(),'base hits',A.base_hit.sum(),'median box4 pay of new hits', A[(A.box4_hit==1)&(A.base_hit==0)].box4_pay.median(), 'n new', ((A.box4_hit==1)&(A.base_hit==0)).sum())
"; cd /home/workdir/banma-hyo && find . \\( -name 'learned_model.json' -o -name 'learned_model_y_signals_p9.json' -o -name 'learned_model_rain.json' \\) -not -path '*/node_modules/*' -print0 | xargs -0 sha256sum | sort -k2 > ${O}/protected_after.sha256; comm -23 ${O}/protected_before.sha256 ${O}/protected_after.sha256 | wc -l; wc -l < ${O}/protected_after.sha256; awk '{print $1}' ${O}/protected_after.sha256 | sort -u | wc -l; sha256sum -c ${O}/frozen_rule.sha256` });
    const u2 = await checkSubscriptionUsage({});
    console.log(fin.stdout, String(u2).split("\n")[1]);
})().catch(e => { console.error("CELLERR", e && e.message); });
