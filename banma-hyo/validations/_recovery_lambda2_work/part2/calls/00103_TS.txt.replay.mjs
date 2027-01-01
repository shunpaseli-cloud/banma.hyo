"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /workspace; grep -n "class_up\\|class_down\\|form_slope\\|form_last1\\|top3_streak\\|sled_rel_band\\|wet_x\\|def class" banma_age_models/scripts/01_build_dataset.py anauma/chaos_lambda/*.py anauma/chaos_lambda/*.mjs 2>/dev/null | head -30; echo ===; grep -n "^F1\\|F1 *=\\|LAMBDA\\|def fit\\b\\|def fit(" banma_band_winner_profiles/shared/pipeline.py | head; echo ===; grep -n "R5_elo\\|def colnames\\|CANDS" banma_fieldlevel/scripts/fl_features.py | head -20; grep -rn "graded5" --include=*.py /workspace | head -5` });
    console.log(r.stdout.slice(0, 8000));
})().catch(e => { console.error("CELLERR", e && e.message); });
