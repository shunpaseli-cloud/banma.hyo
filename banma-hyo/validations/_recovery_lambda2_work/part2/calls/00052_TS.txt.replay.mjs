"use strict";
(async () => {
    const { read } = globalThis.__stub;
    let v = (await read({ path: O + "/verify_shadow.py" })).content;
    v = v.replace("card_dates=sorted(f[10:20] for f in os.listdir(CARDS))", "card_dates=sorted(f[9:19] for f in os.listdir(CARDS))  # v1 は切り出し位置の誤りで出走表の日が0件だった")
        .replace("verify_summary.csv", "verify_summary_v2.csv").replace('"""shadow_rule.py の照合。', '"""shadow_rule.py の照合（v2: 出走表日付の切り出し修正）。');
    await writeFile({ path: O + "/verify_shadow_v2.py", contents: v });
    const r12 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 verify_shadow_v2.py > verify/verify_v2.log 2>&1; python3 -c "
import pandas as pd; R=pd.read_csv('verify/verify_summary_v2.csv'); print(R[['ver','date','moisture','card','races','expected','got','match','missing','extra']].to_string()); print(R.match.value_counts())"`, block_until_ms: 780000 });
    console.log(r12.stdout, r12.stderr.slice(-300));
})().catch(e => { console.error("CELLERR", e && e.message); });
