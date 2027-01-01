#!/usr/bin/env python3
"""本番アプリ同条件バックテスト（1日分）。ops/prod/prod_predict.py を import して、次の3点だけ差し替える（本番コード・既存ファイルは変更しない）。
1) 作業コピーの置き場所: validations/prod_app_backtest_20270101/work/<variant>/<tag>
2) 気象: 水分ログに発走前の予報証拠がある日はそれ（prod_predict と同じ）。無い日は Open-Meteo historical-forecast API（発表済み予報の保存値）。
3) v2水分: 水分ログに 9:30 JST より前の保存があればそれ。無ければ本番 scripts/moisture_v2.py の stage1 式（同じ設定ファイル・前開催日最終Rの公式水分・上の気象）で再計算。前開催日の値が無ければ v1 式（stage1_v1_fallback）。
variant=asis: 本番コードそのまま（日付ゲートも本番どおり）。variant=forced: 日付ゲートの定数を 2026-11-08 以前に倒して現行方式を過去日に当てる（JSONのモデル・履歴ファイルは触らない）。
usage: bt_predict.py DATE VARIANT
"""
import sys, os, json, shutil, pathlib, re, importlib.util
from datetime import datetime, timedelta
V = pathlib.Path('/home/workdir/banma-hyo/validations/prod_app_backtest_20270101')
sys.path.insert(0, '/home/workdir/banma-hyo/ops/prod')
sys.dont_write_bytecode = True
import prod_predict as PP
spec = importlib.util.spec_from_file_location('mv2', str(PP.MAIN / 'frontend/scripts/moisture_v2.py'))
MV2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(MV2)
D, VAR = sys.argv[1], sys.argv[2]
HF = json.loads((V / 'cache/historical_forecast_2026.json').read_text())
WMETA = {}
FORCE = [  # (file, pattern, replacement)
  ('ySignalsGate.js', "if (date < (model.effective_from_race_date || Y_EFFECTIVE_FROM)) return false", "if (date < '2026-11-08') return false"),
  ('ySignalsScore.js', "d >= (P9.effective_from_race_date || '9999')", "d >= '2026-11-08'"),
  ('age3ClassUpHeavy.js', "effective_from_race_date: '2026-12-13'", "effective_from_race_date: '2026-11-08'"),
  ('age3TwoConditionGate.js', "effective_from_race_date: '2026-12-29'", "effective_from_race_date: '2026-11-08'"),
  ('jockeyPenaltyAge3.js', "effective_from_race_date: '2026-12-28'", "effective_from_race_date: '2026-11-08'"),
  ('prevBigLossBoostAge4.js', "effective_from_race_date: '2026-12-28'", "effective_from_race_date: '2026-11-08'"),
  ('age4ClassUpWet.js', "effective_from_race_date: '2026-12-14'", "effective_from_race_date: '2026-11-10'"),
  ('age4ClassUpWet.js', "effective_from_race_date: '2026-12-13'", "effective_from_race_date: '2026-11-09'"),
  ('age4ClassUpWet.js', "effective_from_race_date: '2026-12-07'", "effective_from_race_date: '2026-11-08'"),
]
def make_workcopy(tag):
    w = V / 'work' / VAR / tag / 'frontend'
    w.mkdir(parents=True, exist_ok=False)
    for name in ['src', 'index.html', 'package.json', 'vite.config.js']:
        s = PP.MAIN / 'frontend' / name
        (shutil.copytree if s.is_dir() else shutil.copy2)(s, w / name)
    os.symlink(PP.NODE_MODULES, w / 'node_modules')
    shutil.copy2(PP.OPS / 'prod/calc_rows.mjs', w / 'calc_rows.mjs')
    if VAR == 'forced':
        applied = []
        for f, a, b in FORCE:
            p = w / 'src' / f; t = p.read_text()
            if a not in t: raise SystemExit(f'force pattern not found: {f}: {a}')
            p.write_text(t.replace(a, b, 1)); applied.append([f, a, b])
        (w.parent / 'forced_patches.json').write_text(json.dumps(applied, ensure_ascii=False, indent=1))
    return w
def hf_raw(D):
    d = HF['daily']; lo = (datetime.fromisoformat(D) - timedelta(days=10)).date().isoformat(); hi = (datetime.fromisoformat(D) + timedelta(days=1)).date().isoformat()
    idx = [i for i, t in enumerate(d['time']) if lo <= t <= hi]
    out = {k: v for k, v in HF.items() if k not in ('daily',)}
    out['daily'] = {k: [d[k][i] for i in idx] for k in d}
    return out
orig_weather = PP.weather_for
def weather_for(D, mode, cutoff, L, archive=False):
    try:
        raw, meta = orig_weather(D, mode, cutoff, L, archive=False)
    except SystemExit:
        raw, meta = hf_raw(D), {'source': HF.get('_url'), 'retrieved_at': HF.get('_retrieved_at'), 'from': 'open-meteo historical-forecast API (archived issued forecasts; no pre-start evidence in moisture log)'}
    WMETA.update(meta); WMETA['raw'] = raw
    return raw, meta
orig_v2 = PP.v2_map
def v2_map(D, L, cutoff):
    out = orig_v2(D, L, cutoff)
    src = 'log'
    if not out:
        cfg = MV2.load_config(PP.MAIN / 'frontend/src/data/moisture_model_v2.json')
        hist, _ = MV2.training_table(PP.MAIN / 'frontend' / cfg['training']['races_csv'], PP.MAIN / 'frontend' / cfg['training']['weather_json'])
        prev = MV2.previous_meeting(D, L, hist)
        ev = {'response': WMETA['raw']}
        if ev['response'].get('utc_offset_seconds') is None: ev['response']['utc_offset_seconds'] = 32400
        wx_e = MV2.wx_from_evidence(ev); wx_h = MV2.wx_from_evidence({'response': HF})
        FILL = []
        def wx(day):
            v = wx_e(day)
            if v is None:
                v = wx_h(day)
                if v is not None: FILL.append(day)
            return v
        f = MV2.day_features(D, prev['date'], prev['actual'], wx) if prev else None
        races = CARD[0]['races'] if CARD else []
        for r in races:
            rid = r['race_id']
            if f is not None:
                raw = MV2.stage1_raw(cfg, f, r['race_no'], D)
                out[rid] = {'value': MV2.round01(raw), 'stage': 'stage1', 'saved_at': PP.iso(cutoff), 'model_version': cfg['version'], 'fallback': False}
            else:
                v = MV2.v1_formula(wx, D)
                if v is not None: out[rid] = {'value': v, 'stage': 'stage1_v1_fallback', 'saved_at': PP.iso(cutoff), 'model_version': cfg['version'], 'fallback': True}
        src = 'recomputed_stage1' if f is not None else 'recomputed_v1_fallback'
        (V / 'runs' / VAR / 'v2_source').mkdir(parents=True, exist_ok=True)
        (V / 'runs' / VAR / 'v2_source' / f'{D}.json').write_text(json.dumps({'date': D, 'source': src, 'prev_meeting': prev, 'features': f, 'n': len(out), 'weather_days_filled_from_historical_forecast': sorted(set(FILL))}, ensure_ascii=False, default=str))
    else:
        (V / 'runs' / VAR / 'v2_source').mkdir(parents=True, exist_ok=True)
        (V / 'runs' / VAR / 'v2_source' / f'{D}.json').write_text(json.dumps({'date': D, 'source': 'log', 'n': len(out)}, ensure_ascii=False))
    return out
CARD = []
_orig_rc = PP.PS.racecard
def racecard(*a, **k):
    r = _orig_rc(*a, **k)
    if r: CARD[:] = [r]
    return r
PP.PS.racecard = racecard
PP.make_workcopy = make_workcopy; PP.weather_for = weather_for; PP.v2_map = v2_map
sys.argv = ['prod_predict.py', '--date', D, '--mode', 'dryrun', '--out-root', str(V / 'runs' / VAR), '--no-shadows', '--label', 'bt']
sys.exit(PP.main())
