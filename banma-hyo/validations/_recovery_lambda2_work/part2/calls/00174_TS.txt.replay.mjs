"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations && grep -n "重賞\\|graded\\|pure_O\\|def box_idx\\|def load_races" -A3 feature29_importance_20261227/baseline_check.py | head -60; grep -n "重賞\\|graded" one_hit_vs_zero_hit_20261228/dump_baseline.py | head`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-5000));
})().catch(e => { console.error("CELLERR", e && e.message); });
