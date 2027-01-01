"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `grep -n "class_up\\|class_down\\|def klass\\|cval\\|class_last" -A3 /workspace/banma_age_models/scripts/01_build_dataset.py | head -80; grep -n "class_up\\|class_down\\|class_last" ${O}/stageB_features_v3.py | head` });
    console.log(r.stdout.slice(-7000));
})().catch(e => { console.error("CELLERR", e && e.message); });
