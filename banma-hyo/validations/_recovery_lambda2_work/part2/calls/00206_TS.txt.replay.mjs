"use strict";
(async () => {
    const { read } = globalThis.__stub;
    const B = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const [c, e, v] = await Promise.all([read({ path: B + "/common_ef.py", offset: 60 }), read({ path: B + "/E_select_freeze.py" }), read({ path: B + "/evaluate_once_ef.py" })]);
    console.log(c.content);
    console.log(e.content);
    console.log(v.content);
})().catch(e => { console.error("CELLERR", e && e.message); });
