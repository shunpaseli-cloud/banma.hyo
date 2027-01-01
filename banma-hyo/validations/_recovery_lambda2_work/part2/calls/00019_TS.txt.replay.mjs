"use strict";
(async () => {
    const src2 = src.replace("race_level_{mode}.csv", "race_level_{mode}{SFX}.csv");
    const k = await shell({ command: `pkill -f run_partial_adoption_hist2019.py; sleep 1; ps aux|grep hist2019|grep -v grep|wc -l` });
    await writeFile({ path: O + "/run_partial_adoption_hist2019.py", contents: src2 });
    const r5 = await shell({ command: `cd ${O} && grep -c 'race_level_{mode}{SFX}' run_partial_adoption_hist2019.py && PYTHONDONTWRITEBYTECODE=1 nohup python3 run_partial_adoption_hist2019.py > run_partial_adoption_hist2019.log 2>&1 & sleep 2; echo ok; tail -2 ${O}/run_partial_adoption.log`, block_until_ms: 0 });
    console.log(k.stdout, r5.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
