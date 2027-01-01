"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227/repo/frontend/src/data && python3 -c "
import json;m=json.load(open('learned_model.json'));g=m['graded5_age4'];print(json.dumps(g,ensure_ascii=False)[:2500])
h=json.load(open('graded_form_history_age4_r20261116.json'));print(json.dumps(h['fields'],ensure_ascii=False)[:600]);k=list(h['horses'])[5];print(k,json.dumps(h['horses'][k],ensure_ascii=False)[:400])"`, block_until_ms: 60000 });
    console.log(r.stdout.slice(-5000), r.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
