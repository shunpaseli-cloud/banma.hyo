"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /workspace/banma_card_horse_score_experiment; sed -n 1,130p pipeline.py; echo ====; grep -n "def pack_w\\|def pl_negll_w\\|def load" -A12 /workspace/banma_heavy_track/explore_loop_20261201/scripts/o_engine.py | head -70` });
    console.log(r.stdout.slice(0, 16000));
})().catch(e => { console.error("CELLERR", e && e.message); });
