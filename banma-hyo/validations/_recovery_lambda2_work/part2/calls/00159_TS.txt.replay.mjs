"use strict";
(async () => {
    const { writeFile, shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const p1 = (await (await import("bot/box")).read({ path: O + "/v3_ablation_part1_v2.py", limit: 2000 })).content;
    const cut = p1.indexOf("yrun('既存の係数×既存の特徴（再現の確認）',None)");
    let head = p1.slice(0, cut).replace("B_feat_v3.pkl", "B_feat_v4.pkl").replace("ablation_part1_progress.csv", "ablation_part2_progress.csv")
        .replace('"""作業2-1（v2: ≤3歳の計算をベクトル化。v1は遅くて途中で止めた）:', '"""作業2-4（part1_v2 の写し、特徴を B_feat_v4 に替えて定義差3点の効き目を測る）:');
    const tail = `
MO=GROUPS['水分(est_moist・水分×体重/そり・同水分帯成績)']+['wet_x_class_up']
yrun('既存の係数×既存の特徴（再現の確認）',None)
yrun('既存の係数×既存の特徴、ただし jockey_count だけ v4',['jockey_count'])
yrun('既存の係数×既存の特徴、ただし is_grade だけ v4',['is_grade'])
yrun('既存の係数×既存の特徴、ただし sex_gelding だけ v4',['sex_gelding'])
yrun('既存の係数×v4の特徴（全部）','all')
yrun('既存の係数×v4の特徴、ただし水分由来6列は既存',[c for c in C36 if c not in MO])
yrun('既存の係数×v4の特徴、ただし水分由来6列と class_up/class_down は既存',[c for c in C36 if c not in MO+['class_up','class_down']])
pd.DataFrame(rows).to_csv(f'{W}/ablation_part2.csv',index=False,encoding='utf-8-sig')
`;
    await writeFile({ path: O + "/stageB_patch_v4.py", contents: cells[5] ? "" : "" }).catch(() => { });
})().catch(e => { console.error("CELLERR", e && e.message); });
