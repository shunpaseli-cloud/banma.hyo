"use strict";
(async () => {
    const { read } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const [a, b] = await Promise.all([read({ path: O + "/stageC_scores_v4.py", offset: 100 }), read({ path: O + "/stageD_evaluate_v2.py" })]);
    console.log(a.content);
    console.log(b.content);
})().catch(e => { console.error("CELLERR", e && e.message); });
