"use strict";
(async () => {
    const { writeFile, shell } = globalThis.__stub;
    await writeFile({ path: O + "/stageB_patch_v4.py", contents: patch });
    await writeFile({ path: O + "/v3_ablation_part2.py", contents: head + tail });
    const r = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 stageB_patch_v4.py 2>&1 | tail -5 && PYTHONDONTWRITEBYTECODE=1 python3 v3_ablation_part2.py > v3/ablation_part2.log 2>&1; tail -12 v3/ablation_part2.log`, block_until_ms: 800000 });
    console.log(r.stdout.slice(-4000), r.stderr.slice(-1000));
})().catch(e => { console.error("CELLERR", e && e.message); });
