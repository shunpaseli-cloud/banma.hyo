"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const B = "/home/workdir/banma-hyo";
    const r = await shell({ command: `cd ${B}; grep -rln "_wf_models\\|baseline_race_outcomes.csv\\|_baseline_horse_scores" --include=*.py --include=*.md . 2>/dev/null | grep -v lambda2 | head -40; echo ---; ls validations | head -100; echo; ls -d */ | head -50` });
    console.log(r.stdout.slice(0, 8000));
})().catch(e => { console.error("CELLERR", e && e.message); });
