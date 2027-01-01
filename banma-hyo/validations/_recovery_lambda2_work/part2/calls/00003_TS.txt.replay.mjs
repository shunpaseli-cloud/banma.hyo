"use strict";
(async () => {
    const D = "/home/workdir/banma-hyo/validations/adjusted_time_salvage_20261228";
    const a = await read({ path: D + "/build_time_features.py" });
    const b = await read({ path: D + "/engine.py" });
    console.log(a.content.slice(1400));
    console.log("=====");
    console.log(b.content);
})().catch(e => { console.error("CELLERR", e && e.message); });
