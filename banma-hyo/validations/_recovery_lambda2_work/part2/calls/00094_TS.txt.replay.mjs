"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /workspace/banma_rain_review_20261206/scripts; ls; wc -l *.py; grep -n "WARM\\|def fit_ridge\\|def apply\\|is_y\\|row_layer\\|class Data\\|def feats\\|def ms\\|horse_arrays\\|import" engine_rr.py | head -60; cd /home/workdir/banma-hyo/data_dig_lambda2/outputs; ls -la | head -40; head -c 1500 a_history_2019_2022_v2.csv; echo; head -c 1500 b_runner_prerace_attrs_2019_2026_v2.csv` });
    console.log(r.stdout.slice(0, 14000));
})().catch(e => { console.error("CELLERR", e && e.message); });
