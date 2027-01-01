"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /workspace; for d in banma_band_winner_profiles/shared banma_heavy_track/explore_loop_20261201/scripts banma_fieldlevel/scripts banma_card_horse_score_experiment; do ls $d/pipeline.py $d/o_engine.py 2>/dev/null; done; P=$(ls banma_band_winner_profiles/shared/pipeline.py banma_heavy_track/explore_loop_20261201/scripts/pipeline.py banma_card_horse_score_experiment/pipeline.py 2>/dev/null | head -1); echo P=$P; grep -n "F1\\|LAMBDA\\|^def \\|months" $P | head -40; sed -n 1,58p banma_fieldlevel/scripts/fl_features.py` });
    console.log(r.stdout.slice(0, 12000));
})().catch(e => { console.error("CELLERR", e && e.message); });
