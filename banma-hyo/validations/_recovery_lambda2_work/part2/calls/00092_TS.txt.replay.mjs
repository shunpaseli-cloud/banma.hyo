"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /workspace/banma_band_winner_profiles/prevday_v2/kit; ls -la; wc -l *.py *.md 2>/dev/null; sed -n 1,60p README* 2>/dev/null | head -80` });
    console.log(r.stdout.slice(0, 12000));
})().catch(e => { console.error("CELLERR", e && e.message); });
