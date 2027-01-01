"use strict";
(async () => {
    const { read } = globalThis.__stub;
    const c = await read({ path: "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2/stageC_scores_v5.py", offset: 36, limit: 32 });
    console.log(c.content);
})().catch(e => { console.error("CELLERR", e && e.message); });
