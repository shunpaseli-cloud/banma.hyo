"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `f=/workspace/banma_age_models/scripts/01_build_dataset.py; sed -n 1,56p $f | grep -n "LAM\\|= *Path\\|moist\\|\\[\\"m\\"\\]\\|'m'" ; grep -n '"m"\\|est_moist\\|moist' $f | head -20`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-4000));
})().catch(e => { console.error("CELLERR", e && e.message); });
