"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /workspace/banma_exp_age4_retrain/scripts; ls; wc -l common.py; sed -n 1,140p common.py; echo ====; ls /workspace/banma_seasonal_why_20261214/scripts; grep -n "class_up\\|delta\\|PROD" /workspace/banma_seasonal_why_20261214/scripts/*.py | head -30` });
    console.log(r.stdout.slice(0, 16000));
})().catch(e => { console.error("CELLERR", e && e.message); });
