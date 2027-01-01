"use strict";
(async () => {
    console.log(a.content.slice(0, 1400));
    const c = await read({ path: D + "/run_salvage.py" });
    console.log("=====");
    console.log(c.content);
})().catch(e => { console.error("CELLERR", e && e.message); });
