"use strict";
(async () => {
    const { webFetch } = globalThis.__stub;
    const sleep = (ms) => new Promise(r => setTimeout(r, ms));
    const urls = ["https://www.data.jma.go.jp/fcd/yoho/kensho/yohohyoka_top.html", "https://www.data.jma.go.jp/fcd/yoho/hibiten/index.html", "https://www.data.jma.go.jp/fcd/yoho/kensho/explanation.html"];
    const out = {};
    for (const u of urls) {
        try {
            const r = await webFetch({ url: u });
            out[u] = r.markdown;
        }
        catch (e) {
            out[u] = "ERR " + e;
        }
        await sleep(3500);
    }
    for (const u of urls)
        console.log("## " + u + "\n" + String(out[u]).slice(0, 2500));
})().catch(e => { console.error("CELLERR", e && e.message); });
