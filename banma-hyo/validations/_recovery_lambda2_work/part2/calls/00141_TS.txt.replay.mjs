"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const u = await checkSubscriptionUsage({});
    console.log(JSON.stringify(u).match(/\d+(\.\d+)?% used/)?.[0]);
    const r = await shell({ command: `mkdir -p ${O}/h2_lam1_shadow ${O}/v3 && cd /home/workdir/banma-hyo && find . -name learned_model.json -o -name learned_model_y_signals_p9.json -o -name learned_model_rain.json | sort | xargs sha256sum > ${O}/protected_before_2.sha256; wc -l < ${O}/protected_before_2.sha256; cut -c1-8 ${O}/protected_before_2.sha256|sort -u|tr '\\n' ' '; wc -l validations/h2_penalty_frozen_20270101_grokbot/shadow_rule.py; cat validations/h2_penalty_frozen_20270101_grokbot/shadow_rule.py` });
    console.log(r.stdout.slice(0, 30000));
})().catch(e => { console.error("CELLERR", e && e.message); });
