"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `sed -n 1,24p /workspace/banma_card_horse_score_experiment/build_dataset.py; grep -n "def parse_class\\|def klass\\|def cls" -A30 /workspace/banma_card_horse_score_experiment/*.py | head -60`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-6000));
})().catch(e => { console.error("CELLERR", e && e.message); });
