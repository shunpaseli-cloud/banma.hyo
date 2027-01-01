"use strict";
(async () => {
    const { shell, read, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    let s = (await read({ path: O + "/stageB_features_v2.py", limit: 1000 })).content;
    s = s.replace('"""段階B:', '"""段階B v3（v1のそり重量の読み違い＝2023年以降で最大15%欠損を b の pre_sled_kg で補い、帯平均をNaN無視にした版。v1・v2出力は残す）:');
    s = s.replace("H=H.merge(ST,on=['rid','umaban'],how='left')", "H=H.merge(ST,on=['rid','umaban'],how='left')\nBS=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv',usecols=['rid','umaban','pre_sled_kg'])\nH=H.merge(BS,on=['rid','umaban'],how='left'); H['sled']=H.pre_sled_kg.fillna(H.sled)");
    s = s.split("B_feat_v2.pkl").join("B_feat_v3.pkl").split("B_race_v2.pkl").join("B_race_v3.pkl");
    await writeFile({ path: O + "/stageB_features_v3.py", contents: s });
    let c = (await read({ path: O + "/stageC_scores_v3.py", limit: 1000 })).content;
    c = c.split("B_feat_v2.pkl").join("B_feat_v3.pkl").split("B_race_v2.pkl").join("B_race_v3.pkl").split("C_y_raw_v3.npz").join("C_y_raw_v4.npz").split("C_o_score_v3.npz").join("C_o_score_v4.npz").split("C_o_info_v3.json").join("C_o_info_v4.json").split("C_horse_scores_v3.pkl").join("C_horse_scores_v4.pkl").replace(/# v3: .*/, "# v4: 特徴量を B v3（そり重量を b の pre_sled_kg で補った版）に替えた。これを本採用。");
    await writeFile({ path: O + "/stageC_scores_v4.py", contents: c });
    const r = await shell({ command: `cd ${O} && grep -c "pre_sled_kg" stageB_features_v3.py && PYTHONDONTWRITEBYTECODE=1 python3 stageB_features_v3.py 2>&1 | tail -2 && PYTHONDONTWRITEBYTECODE=1 python3 stageC_scores_v4.py 2>&1 | tail -3 && python3 -c "
import pandas as pd
F=pd.read_pickle('B_feat_v3.pkl'); print(F[['sled_weight','w_rel','body_weight']].isna().mean().round(4).to_dict())"`, block_until_ms: 780000 });
    console.log(r.stdout.slice(-2000), r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
