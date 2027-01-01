"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227/repo/frontend/src 2>/dev/null && grep -rln "graded5\\|gradedLogit\\|graded_logit" . | head; grep -rn "graded5" . | head -5 | cut -c1-300`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-4000));
})().catch(e => { console.error("CELLERR", e && e.message); });
