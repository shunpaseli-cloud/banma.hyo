"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `grep -rn "cval" /workspace/banma_card_horse_score_experiment --include=*.py | grep -v "r\\['cval'\\]\\|last\\['cval'\\]" | head -10`, block_until_ms: 120000 });
    console.log(r.stdout.slice(-3000));
})().catch(e => { console.error("CELLERR", e && e.message); });
