"use strict";
(async () => {
    const { read } = globalThis.__stub;
    let src = (await read({ path: O + "/run_partial_adoption.py" })).content;
    src = src.replace("D=Data(); meta=D.meta.copy(); N=len(meta)", `D=Data(); meta=D.meta.copy(); N=len(meta)
# 2019〜2022年走歴で補った版の特徴量に差し替え（行順は同じ _baseline_horse_scores.csv 由来）
_T0=pd.read_pickle(f'{SRC}/_time_features.pkl'); _TH=pd.read_pickle(f'{OUT}/_time_features_hist2019.pkl')
assert (_T0.rid.values==_TH.rid.values).all() and (_T0.umaban.values==_TH.umaban.values).all()
D.Z={c:_TH[c].values.astype(float) for c in ['z_time_w3','z_time_best3','z_prev_margin']}
SFX='_hist2019'`).replace("補正持ち時計 部分採用試算（1月1日 ラムダ2）", "補正持ち時計 部分採用試算（1月1日 ラムダ2）【2019〜2022年走歴で補った版】");
    src = src.replace(/\{OUT\}\/([A-Za-z_]+)\.(csv|pkl|json)/g, (m, n, e) => `{OUT}/${n}{SFX}.${e}`);
    src = src.replace("_time_features_hist2019{SFX}.pkl", "_time_features_hist2019.pkl");
    const lines = src.split("\n").filter(l => l.includes("{OUT}"));
    console.log(lines.join("\n"));
    await writeFile({ path: O + "/run_partial_adoption_hist2019.py", contents: src });
    const r4 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 nohup python3 run_partial_adoption_hist2019.py > run_partial_adoption_hist2019.log 2>&1 & echo ok`, block_until_ms: 0 });
})().catch(e => { console.error("CELLERR", e && e.message); });
