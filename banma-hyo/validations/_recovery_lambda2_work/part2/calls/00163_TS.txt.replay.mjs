"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `grep -rn "ctype" /workspace/banma_age_models/scripts/*.py | head -8; f=$(grep -rln "def.*klass\\|ctype\\s*=" /workspace/banma_age_models/scripts /workspace/banma_age_models/*.py 2>/dev/null | head -3); echo $f; for x in $f; do grep -n "def .*class\\|def klass\\|re.search\\|ctype" -A6 $x | head -40; done` });
    console.log(r.stdout.slice(-6000));
})().catch(e => { console.error("CELLERR", e && e.message); });
