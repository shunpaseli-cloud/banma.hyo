// 本番アプリの特徴量を、指定した履歴データで計算して書き出す（リーク検査用）。
// 使い方: node dump_prod_features.mjs <dataDir> <cardsJson> <outJson> [weatherFile]


const [,, dataDir, cardsJson, outJson, weatherFile] = process.argv
const SRC = '/home/workdir/banma-hyo/validations/leak_check_20270101/prod_copy/src'
const files = ['results_from_pdf.json','body_weight_history_supplement.json','jockey_history.json','y_signals_history.json','card_history_age4.json','elo_age4.json','graded_form_history_age4.json','official_recent_form.json','verified_results.json']
for (const f of files) fs.copyFileSync(path.join(dataDir, f), path.join(SRC, 'data', f))
fs.copyFileSync(weatherFile || path.join(dataDir, 'weather_obihiro.json'), path.join(SRC, 'data', 'weather_obihiro.json'))
// elo / card の更新版ファイルも同じ内容にして、日付による切替で差が出ないようにする
for (const f of ['card_history_age4_elo.json','card_history_age4_elo_r20261219.json','card_history_age4_elo_r20261220.json','card_history_age4_graded_r20261116.json']) fs.copyFileSync(path.join(dataDir, 'card_history_age4.json'), path.join(SRC, 'data', f))
for (const f of ['elo_age4_r20261219.json','elo_age4_r20261220.json']) fs.copyFileSync(path.join(dataDir, 'elo_age4.json'), path.join(SRC, 'data', f))
fs.copyFileSync(path.join(dataDir, 'graded_form_history_age4.json'), path.join(SRC, 'data', 'graded_form_history_age4_r20261116.json'))

const memory = new Map()
globalThis.localStorage = { getItem: k => memory.get(k) ?? null, setItem: (k, v) => memory.set(k, String(v)), removeItem: k => memory.delete(k) }
const u = f => 'file://' + path.join(SRC, f)
const ls = await import(u('learnScore.js'))
const lc = await import(u('learnCore.js'))
const fb = await import(u('feedback.js'))
const ys = await import(u('ySignalsScore.js'))
const card = await import(u('cardScoreAge4.js'))
const elo = await import(u('age4Elo.js'))
const gr = await import(u('gradedScoreAge4.js'))
const pb = await import(u('prevBigLossBoostAge4.js'))
const mo = await import(u('moisture.js'))
const cards = JSON.parse(fs.readFileSync(cardsJson, 'utf8'))
const out = []
for (const race0 of cards) {
  const race = structuredClone(race0)
  const date = race.race_date
  globalThis.__FEATURE_AUDIT__ = []
  const L = ls.learnedPredict(race)
  const audit = globalThis.__FEATURE_AUDIT__
  const legacy = fb.extractFeatures(race)
  const rm = mo.resolveMoisture(race)
  let cardRows = null, gradedRows = null
  try { cardRows = card.cardFeatures(race, undefined, JSON.parse(fs.readFileSync(path.join(dataDir, 'card_history_age4.json'), 'utf8'))) } catch (e) { cardRows = { error: String(e) } }
  try { gradedRows = gr.gradedFeatures(race, JSON.parse(fs.readFileSync(path.join(dataDir, 'graded_form_history_age4.json'), 'utf8'))) } catch (e) { gradedRows = { error: String(e) } }
  const eloData = JSON.parse(fs.readFileSync(path.join(dataDir, 'elo_age4.json'), 'utf8'))
  const cls = card.parseClass(race.name)
  const cur = ys.classOfRace(race)
  const bm = ys.sledBandMeans(race)
  for (const e of race.entries) {
    const a = audit.find(x => x.horse_id === e.horse_id) || {}
    const lp = L?.byHorse?.[e.horse_id] || {}
    const ex = ys.yExtraVec(e, race, { date, moist: L?.moist, last5: a.x ? a.x[17] : null, curClass: cur, bandMeans: bm })
    const cr = Array.isArray(cardRows) ? cardRows.find(x => x.umaban === +e.umaban) : null
    const gg = Array.isArray(gradedRows) ? gradedRows.find(x => x.umaban === +e.umaban) : null
    const el = elo.eloOf(e.name, e.age, date, eloData)
    const prev = pb.previousStart(e.name, race.race_id)
    const feats = {}
    lc.FEATURE_NAMES.forEach((nm, i) => { feats['m29_' + nm] = a.x ? a.x[i] : null })
    for (const [k, v] of Object.entries(legacy[e.horse_id] || {})) feats['legacy_' + k] = v
    ys.Y_SIGNAL_EXTRAS?.forEach?.((nm, i) => { feats['y_' + nm] = Number.isNaN(ex[i]) ? null : ex[i] })
    if (!ys.Y_SIGNAL_EXTRAS?.forEach) ['form_last1','form_slope','top3_streak','class_up','class_down','wet_x','sled_rel'].forEach((nm, i) => { feats['y_' + nm] = Number.isNaN(ex[i]) ? null : ex[i] })
    if (cr) for (const [k, v] of Object.entries(cr.f)) feats['card_' + k] = v
    if (gg) for (const [k, v] of Object.entries(gg.f)) feats['graded_' + k] = v
    feats['elo_rating'] = el.r
    feats['prev_big_loss_prev_finish'] = prev ? prev.finish : null
    feats['prev_big_loss_flag'] = pb.isPrevBigLoss(e.name, race.race_id) ? 1 : 0
    out.push({ race_id: race.race_id, date, umaban: e.umaban, name: e.name, used_bw: a.used_bw ?? null, bw_source: a.body_weight_source ?? null, prev_bw_rid: a.prev_body_weight_race_id ?? null,
      model: L?.model ?? null, model_moist: L?.moist ?? null, resolved_moist: rm.pct ?? null, resolved_src: rm.source, finish_score: lp.finish_score ?? null, feats })
  }
}
fs.writeFileSync(outJson, JSON.stringify(out))
console.log('rows', out.length)
