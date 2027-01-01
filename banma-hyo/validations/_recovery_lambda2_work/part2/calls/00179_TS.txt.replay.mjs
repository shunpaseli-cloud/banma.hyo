"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo && sha256sum -c ${O}/protected_before.sha256 2>&1 | grep -v ": OK" | head -5; echo "---"; sha256sum -c ${O}/protected_before.sha256 2>/dev/null | grep -c ": OK"; wc -l < ${O}/protected_before.sha256; awk '{print $2}' ${O}/protected_before.sha256 | xargs sha256sum > ${O}/protected_after_v3.sha256 2>/dev/null; diff <(sort ${O}/protected_before.sha256) <(sort ${O}/protected_after_v3.sha256) && echo IDENTICAL` });
    console.log(r.stdout.slice(-2000), r.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
