"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations; wc -l jockey_penalty_prod_20261227/build_replay.py feature29_importance_20261227/capture_walkforward_models.py; sed -n 1,140p jockey_penalty_prod_20261227/build_replay.py; ls /workspace/banma_age_models/scripts` });
    console.log(r.stdout.slice(0, 16000));
})().catch(e => { console.error("CELLERR", e && e.message); });
