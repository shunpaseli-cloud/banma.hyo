"use strict";
(async () => {
    const { read } = globalThis.__stub;
    let b = (await read({ path: O + "/build_pedigree_features.py" })).content;
    b = b.replace("D.status.isin(['dnf','中止','DNF'])", "D.status.isin(['dnf','did_not_finish','disqualified','中止','DNF'])")
        .replace("E=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')[['rid','umaban','finish','age','layer']]", "E=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')[['rid','umaban','finish','age','layer']].rename(columns={'finish':'finish_e'})")
        .replace("pd.to_numeric(T2.finish,errors='coerce')<=3", "pd.to_numeric(T2.finish_e,errors='coerce')<=3")
        .replace("_pedigree_features.pkl", "_pedigree_features_v2.pkl").replace("pedigree_features.csv", "pedigree_features_v2.csv").replace("coverage_pedcsv.json", "coverage_pedcsv_v2.json")
        .replace('"""血統特徴量（point-in-time）', '"""【v2】v1 は中止・失格を出走に数えず、カバー率集計の列名誤りで途中停止（v1 の _pedigree_features.pkl は参考として残す）。\n血統特徴量（point-in-time）');
    await writeFile({ path: O + "/build_pedigree_features_v2.py", contents: b });
    const r3 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 build_pedigree_features_v2.py 2>&1 | tail -45`, block_until_ms: 600000 });
    console.log(r3.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
