"use strict";
(async () => {
    const { read, writeFile, shell } = globalThis.__stub;
    const B = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const rd = async (p) => (await read({ path: B + "/" + p, limit: 5000 })).content;
    const [b3, p4, p5, c5, d3, ab3] = await Promise.all(["stageB_features_v3.py", "stageB_patch_v4.py", "stageB_patch_v5.py", "stageC_scores_v5.py", "stageD_evaluate_v3.py", "v3_ablation_part3.py"].map(rd));
    const common = (t) => {
        t = t.replace(/OUT=os\.path\.dirname\(os\.path\.abspath\(__file__\)\)/, m => m + "; SRC='" + B + "'");
        t = t.split("f'{OUT}/A_").join("f'{SRC}/A_");
        for (const [a, b] of [["B_feat_v3.pkl", "B_feat_v3mb.pkl"], ["B_race_v3.pkl", "B_race_v3mb.pkl"], ["B_feat_v4.pkl", "B_feat_v4mb.pkl"], ["B_feat_v5.pkl", "B_feat_v5mb.pkl"], ["C_y_raw_v5.npz", "C_y_raw_v5mb.npz"], ["C_o_score_v5.npz", "C_o_score_v5mb.npz"], ["C_o_info_v5.json", "C_o_info_v5mb.json"], ["C_horse_scores_v5.pkl", "C_horse_scores_v5mb.pkl"]])
            t = t.split(a).join(b);
        return t;
    };
    const hdr = (t, note) => t.replace('"""', '"""【水分差し替え版・' + note + '】baseline_backfill_2019_2022_lambda2 の同名スクリプトの写し。入力Aは元フォルダを読むだけ。\n');
    let nb3 = common(b3);
    const anchor = "R['lag_moist']=R.date.map(LAG)";
    if (!nb3.includes(anchor))
        throw new Error("anchor");
    nb3 = nb3.replace(anchor, anchor + "\n# 水分差し替え: 既存 ≤3歳の est_moist と同じ「直前レースの公式水分」（同じ日の前のレース。1Rは前の開催日の最終レース。発走前に公表済み）\nMM=pd.read_csv(f'{OUT}/s2_race_moisture.csv',encoding='utf-8-sig').set_index('rid')\nR['est_new']=R.index.map(MM.prev_race)");
    const mo = "mo=rc.lag_moist if np.isfinite(rc.lag_moist) else 1.6";
    if (!nb3.includes(mo))
        throw new Error("mo");
    nb3 = nb3.replace(mo, "mo=rc.est_new if np.isfinite(rc.est_new) else 1.6");
    nb3 = hdr(nb3, "est_moist を直前レースの公式水分に");
    const np4 = hdr(common(p4), "入力を B_feat_v3mb に"), np5 = hdr(common(p5), "入力を B_feat_v4mb に"), nc5 = hdr(common(c5), "入力を B_feat_v5mb に");
    let nd = common(d3).replace("W=f'{OUT}/v3'", "W=f'{OUT}/d4'; os.makedirs(W,exist_ok=True)").replace("horse_scores_2019_2026_v3.csv", "horse_scores_2019_2026_v4.csv").replace("horse_scores_2019_2026_v3.csv は既にある", "horse_scores_2019_2026_v4.csv は既にある");
    const pm0 = "RR['pre_moist']=[pre_moist(r) for r in RR.index]";
    if (!nd.includes(pm0))
        throw new Error("pm0");
    nd = nd.replace(pm0, "RR['pre_moist_v3']=[pre_moist(r) for r in RR.index]\n# 水分差し替え: ≥4歳の class_up 補正と水分帯は、気象庁の観測（前日まで）＋現行 v2 式の stage1（当日は降水0・前日の湿度/蒸発散、尺度換算なし）＝前日予測に相当\nMM=pd.read_csv(f'{OUT}/s2_race_moisture.csv',encoding='utf-8-sig').set_index('rid')\nRR['pre_moist']=RR.index.map(MM.s1_raw_dry).astype(float)\nRR.loc[RR.pre_moist.isna(),'pre_moist']=RR.pre_moist_v3");
    nd = nd.replace("m=RR.pre_moist[rid]; w=0.5", "m=(RR.pre_moist_v3[rid] if cfg.get('mv3') else RR.pre_moist[rid]); w=0.5");
    nd = nd.replace("CFG={'B 特徴修正のみ", "CFG={'C0 参考: class_up の水分は v3 のまま（2023年まで直前開催・2024年から既存の前日予測）':dict(classup=True,graded='wf',mv3=True),\n     'B 特徴修正のみ");
    nd = hdr(nd, "≤3歳の水分は B_feat_v5mb、≥4歳の補正水分は気象庁観測からの前日予測相当");
    let nab = common(ab3).replace("W=f'{OUT}/v3'", "W=f'{OUT}/d4'; os.makedirs(W,exist_ok=True)").replace("f'{OUT}/C_horse_scores_v4.pkl'", "f'{SRC}/C_horse_scores_v4.pkl'").split("ablation_part3").join("ablation_mb");
    nab = hdr(nab, "特徴を B_feat_v5mb に");
    const files = [["stageB_features_v3mb.py", nb3], ["stageB_patch_v4mb.py", np4], ["stageB_patch_v5mb.py", np5], ["stageC_scores_v5mb.py", nc5], ["stageD_evaluate_v4mb.py", nd], ["ablation_mb.py", nab]];
    for (const [n, c] of files)
        await writeFile({ path: O + "/" + n, contents: c });
    // sanity grep
    const r = await shell({ command: `cd ${O}; grep -n "OUT}/A_\\|_v3.pkl\\|_v5.pkl\\|C_horse_scores_v4\\|B_race_v3\\b" *.py | grep -v "^s2_\\|^_chk" | head; cat > run_s3.sh <<'EOF'
set -e
export PYTHONDONTWRITEBYTECODE=1
python3 stageB_features_v3mb.py > log_B.txt 2>&1
python3 stageB_patch_v4mb.py >> log_B.txt 2>&1
python3 stageB_patch_v5mb.py >> log_B.txt 2>&1
python3 stageC_scores_v5mb.py > log_C.txt 2>&1
python3 stageD_evaluate_v4mb.py > log_D.txt 2>&1
python3 ablation_mb.py > log_ablation.txt 2>&1
echo ALLDONE >> log_D.txt
EOF
nohup bash run_s3.sh > run_s3.out 2>&1 &
echo started` });
    console.log(r.stdout, r.stderr);
})().catch(e => { console.error("CELLERR", e && e.message); });
