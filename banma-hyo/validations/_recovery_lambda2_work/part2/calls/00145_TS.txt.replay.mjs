"use strict";
(async () => {
    const { shell, read, writeFile } = globalThis.__stub;
    const S = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2/h2_lam1_shadow";
    let src = (await read({ path: S + "/shadow_rule.py", limit: 1000 })).content;
    const old = `    return ((s-mu)/sd).where(sd>1e-12,0.0).to_numpy(float)`;
    if (!src.includes(old))
        throw new Error("pattern");
    src = src.replace(old, `    # lam1版の修正（1月1日）: 学習・評価（common_ef.py）と同じく、レース内で値が1つ以下・全部同じときも欠損はNaNのまま残す（欠損フラグを保つ）。
    # Grok Bot 版はこの場合に欠損を0にしていた。
    return ((s-mu)/sd).where(sd>1e-12,pd.Series(np.where(s.isna(),np.nan,0.0),index=s.index)).to_numpy(float)`);
    await writeFile({ path: S + "/shadow_rule.py", contents: src });
    let c = (await read({ path: S + "/compare_and_selftest.py", limit: 1000 })).content;
    c = c.split("/shadow_out/{d}/s0.5/").join("/shadow_out_v2/{d}/s0.5/").split("selftest_lam1.json").join("selftest_lam1_v2.json").split("diff_vs_grokbot_races.csv").join("diff_vs_grokbot_races_v2.csv").split("diff_vs_grokbot_horses.csv").join("diff_vs_grokbot_horses_v2.csv");
    await writeFile({ path: S + "/compare_and_selftest_v2.py", contents: c });
    const r = await shell({ command: `cd ${S} && for d in 2026-12-28 2026-12-29 2026-12-30 2027-01-02; do for s in 0.5 0; do PYTHONDONTWRITEBYTECODE=1 python3 shadow_rule.py $d --strength $s --out ${S}/shadow_out_v2 | cut -c1-160; done; done; PYTHONDONTWRITEBYTECODE=1 python3 compare_and_selftest_v2.py 2>&1 | head -25`, block_until_ms: 600000 });
    console.log(r.stdout.slice(-6000), r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
