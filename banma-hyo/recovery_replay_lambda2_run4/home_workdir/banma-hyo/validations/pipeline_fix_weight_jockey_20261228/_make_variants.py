#!/usr/bin/env python3
"""検証専用の条件別コピー（_variants/）を作る。repo/ と before_frontend/ は変更しない。"""
import pathlib
W = pathlib.Path(__file__).resolve().parent
V = W / '_variants'

AUDIT_BEFORE = """    const x = featureVec(ee, race.race_id, n, { jockeyCount: jockeyCount(e.jockey, race.race_id), jockey: e.jockey, hist, jockeyWins: jw, isGrade: g })
"""
AUDIT_BEFORE_NEW = AUDIT_BEFORE + """    if (globalThis.__FEATURE_AUDIT__) { const pv = prevFinish(e.name, race.race_id); globalThis.__FEATURE_AUDIT__.push({ race_id: race.race_id, horse_id: e.horse_id, umaban: e.umaban, name: e.name, jockey: e.jockey, card_bw: e.body_weight ?? null, used_bw: ee.body_weight ?? null, prev_bw: pv?.body_weight ?? null, prev_rid: pv?.rid ?? null, body_weight_source: (e.body_weight != null && e.body_weight !== '') ? 'card' : (ee.body_weight != null ? 'prev_fallback' : 'missing'), x: x.map(v => Number.isNaN(v) ? null : v), model: mm.model, y_signals: yOk }) }
"""
p = V / 'before_audit/src/learnScore.js'
s = p.read_text()
assert s.count(AUDIT_BEFORE) == 1
p.write_text(s.replace(AUDIT_BEFORE, AUDIT_BEFORE_NEW))

OLD_LINE = "    const x = featureVec(ee, race.race_id, n, { jockeyCount: finished.length, jockey: e.jockey, hist, sameJockeyHist: horseRidesBefore(e.name, date), jockeyWins: jw, isGrade: g })\n"
OLD_HIST = "    const hist = priorFinishes(e.name, race.race_id, 1e9).map(x => histEntry(finScore(x.finish, x.field), JK_HIST[`${x.rid}|${e.name}`], x.rid, x.sled_weight)).reverse()\n"
OLD_BW = "    const bw = dayBodyWeight(e)\n"

def patch(variant, jockey_mode, weight_mode):
    p = V / variant / 'src/learnScore.js'
    s = p.read_text()
    for o in (OLD_LINE, OLD_HIST, OLD_BW):
        assert s.count(o) == 1, (variant, o)
    if weight_mode == 'prev_fallback':
        s = s.replace("import { priorFinishes } from './prevFinish.js'", "import { prevFinish, priorFinishes } from './prevFinish.js'")
        s = s.replace(OLD_BW, "    // [検証用 jockey_only] 修正前と同じ前走馬体重フォールバック\n    const bw = (() => { const d = dayBodyWeight(e); if (d.body_weight != null) return { body_weight: d.body_weight, body_weight_source: 'card' }; const pv = prevFinish(e.name, race.race_id)?.body_weight; return pv != null && +pv > 0 ? { body_weight: +pv, body_weight_source: 'prev_fallback' } : { body_weight: null, body_weight_source: 'missing' } })()\n")
    if jockey_mode == 'before':
        s = s.replace(OLD_HIST, "    const hist = priorFinishes(e.name, race.race_id, 1e9).map(x => histEntry(finScore(x.finish, x.field), null, x.rid, x.sled_weight)).reverse()\n")
        s = s.replace(OLD_LINE, "    const x = featureVec(ee, race.race_id, n, { jockeyCount: 0, jockey: e.jockey, hist, jockeyWins: [], isGrade: g })\n")
    elif jockey_mode == 'y_only':
        s = s.replace(OLD_HIST, "    const hist = priorFinishes(e.name, race.race_id, 1e9).map(x => histEntry(finScore(x.finish, x.field), yOk ? JK_HIST[`${x.rid}|${e.name}`] : null, x.rid, x.sled_weight)).reverse()\n")
        s = s.replace(OLD_LINE, "    const x = yOk ? featureVec(ee, race.race_id, n, { jockeyCount: finished.length, jockey: e.jockey, hist, sameJockeyHist: horseRidesBefore(e.name, date), jockeyWins: jw, isGrade: g }) : featureVec(ee, race.race_id, n, { jockeyCount: 0, jockey: e.jockey, hist, jockeyWins: [], isGrade: g })\n")
    # audit: add y_signals flag and prev bw
    s = s.replace("model: mm.model })", "model: mm.model, y_signals: yOk })")
    p.write_text(s)

patch('weight_only', 'before', 'day')
patch('jockey_only', 'after', 'prev_fallback')
patch('after_y_only', 'y_only', 'day')
print('variants ready')
