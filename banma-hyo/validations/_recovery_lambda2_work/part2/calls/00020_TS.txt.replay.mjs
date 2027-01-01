"use strict";
(async () => {
    const r6 = await shell({ command: `sleep 5; ps aux|grep run_partial|grep -v grep|awk '{print $12,$13}'; tail -2 ${O}/run_partial_adoption.log; cat ${O}/run_partial_adoption_hist2019.log; grep -c 'race_level_{mode}{SFX}' ${O}/run_partial_adoption_hist2019.py` });
    console.log(r6.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
