"use strict";
(async () => {
    const r6 = await shell({ command: `cd ${O} && grep saved_at frozen_rule.json && sha256sum frozen_rule.json > frozen_rule.sha256 && PYTHONDONTWRITEBYTECODE=1 python3 evaluate_once.py 2>&1 | tail -80`, block_until_ms: 600000 });
    console.log(r6.stdout.slice(-14000), r6.stderr.slice(-800));
})().catch(e => { console.error("CELLERR", e && e.message); });
