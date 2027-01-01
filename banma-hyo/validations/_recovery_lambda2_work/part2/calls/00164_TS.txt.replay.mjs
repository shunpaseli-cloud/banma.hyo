"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `sed -n 1,56p /workspace/banma_age_models/scripts/01_build_dataset.py | grep -n "import\\|load\\|open\\|races" | head; grep -rln "\\"ctype\\"\\|'ctype'" /workspace --include=*.py --include=*.js 2>/dev/null | grep -v node_modules | head -8`, block_until_ms: 120000 });
    console.log(r.stdout.slice(-4000));
})().catch(e => { console.error("CELLERR", e && e.message); });
