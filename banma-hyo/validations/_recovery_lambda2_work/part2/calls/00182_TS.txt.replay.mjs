"use strict";
(async () => {
    const { read, shell } = globalThis.__stub;
    const [a] = await Promise.all([read({ path: "/workspace/banma-moisture-v2-runtime/frontend/scripts/moisture_v2.py" })]);
    console.log(a.content.slice(0, 22000));
})().catch(e => { console.error("CELLERR", e && e.message); });
