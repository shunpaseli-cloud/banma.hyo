"use strict";
(async () => {
    const { shell, read, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    let d = (await read({ path: O + "/stageD_evaluate.py", limit: 1000 })).content;
    d = d.replace('"""段階D:', '"""段階D v2（層ラベルを既存基準に合わせた版: 重賞=競走種類「重賞」なら年齢を問わず。≤3歳の重賞もスコアはY層モデル・上位3頭で、既存と同じ。v1出力は残す）:');
    d = d.replace("RR=pd.read_pickle(f'{OUT}/B_race_v3.pkl').set_index('rid')", "RR=pd.read_pickle(f'{OUT}/B_race_v3.pkl').set_index('rid')\nRR.loc[RR.kind=='重賞','layer']='重賞'\nS['layer']=S.rid.map(RR.layer)");
    for (const [a, b] of [["D_race_level.csv", "D2_race_level.csv"], ["horse_scores_2019_2026.csv", "horse_scores_2019_2026_v2.csv"], ["D_summary.csv", "D2_summary.csv"], ["D_agreement.csv", "D2_agreement.csv"], ["D_agreement_by_race.csv", "D2_agreement_by_race.csv"]])
        d = d.split(a).join(b);
    await writeFile({ path: O + "/stageD_evaluate_v2.py", contents: d });
    const r = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 stageD_evaluate_v2.py 2>&1 | grep -v "水分帯" | tail -60`, block_until_ms: 780000 });
    console.log(r.stdout.slice(-8000), r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
