"use strict";
(async () => {
    const { read, shell } = globalThis.__stub;
    const a = await read({ path: "/workspace/banma-moisture-v2-runtime/frontend/scripts/moisture_v2.py" });
    const t = a.content;
    const i = t.indexOf("gap_days=gap)");
    console.log(t.slice(i, i + 9000));
    const r = await shell({ command: `cat /workspace/banma-moisture-v2-runtime/frontend/src/data/moisture_model_v2.json | head -c 3000` });
    console.log(r.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
