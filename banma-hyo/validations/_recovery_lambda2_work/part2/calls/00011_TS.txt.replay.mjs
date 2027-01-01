"use strict";
(async () => {
    const { awaitShell } = globalThis.__stub;
    const w = await awaitShell({ shell_id: "861361", block_until_ms: 840000, pattern: "done|Error|Traceback" });
    console.log(w.slice(-3000));
})().catch(e => { console.error("CELLERR", e && e.message); });
