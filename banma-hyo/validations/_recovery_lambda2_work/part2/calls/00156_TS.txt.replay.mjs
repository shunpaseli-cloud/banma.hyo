"use strict";
(async () => {
    const { grep, shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const g = await grep({ pattern: "_v[0-9]|pkl|npz|json|def |lag_moist|est_moist", path: O + "/stageC_scores_v4.py" });
    console.log(g.lines.map(l => l.line + ": " + l.text.slice(0, 200)).join("\n"));
    const r = await shell({ command: `wc -l ${O}/stageC_scores_v4.py ${O}/stageD_evaluate_v2.py; grep -n "_v[0-9]\\|pkl\\|csv\\|def " ${O}/stageD_evaluate_v2.py | head -40; tail -5 ${O}/stageC.log` });
    console.log(r.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
