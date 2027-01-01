"use strict";
(async () => {
    const { shell, read } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo && cat behavior_norms.md | head -60; echo ----; ls -la validations/adjusted_time_salvage_20261228/; echo ----; find /home/workdir/banma-hyo -maxdepth 3 -name 'learned_model*.json' | xargs sha256sum; ls validations/adjusted_time_salvage_20270101_lambda2 2>&1; echo; wc -l validations/adjusted_time_salvage_20261228/run_salvage.py; cat validations/adjusted_time_salvage_20261228/*.md 2>/dev/null | head -80` });
    console.log(r.stdout, r.stderr);
})().catch(e => { console.error("CELLERR", e && e.message); });
