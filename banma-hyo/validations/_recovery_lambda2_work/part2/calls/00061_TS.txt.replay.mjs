"use strict";
(async () => {
    await writeFile({ path: O + "/coverage_pedcsv.py", contents: cov.replace("str(T[~T.in_ped].last_run.median())", "str(T[~T.in_ped].drop_duplicates('horse').last_run.sort_values().iloc[len(T[~T.in_ped].drop_duplicates('horse'))//2])") });
    const r5 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 coverage_pedcsv.py 2>&1 | tail -50` });
    console.log(r5.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
