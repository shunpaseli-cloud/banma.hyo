"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const B = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const r = await shell({ command: `cd ${B}; sed -n 1,30p stageB_features_v3.py | cut -c1-300; grep -n "OUT\\|to_pickle\\|read_pickle\\|read_csv" stageB_features_v3.py stageB_patch_v4.py stageB_patch_v5.py stageC_scores_v5.py stageD_evaluate_v3.py | cut -c1-250` });
    console.log(r.stdout.slice(-9000));
})().catch(e => { console.error("CELLERR", e && e.message); });
