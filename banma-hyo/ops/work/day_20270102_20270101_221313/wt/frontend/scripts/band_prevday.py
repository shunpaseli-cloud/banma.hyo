#!/usr/bin/env python3
"""前日帯（prevday band）— age4-classup-wet-v2-prevday 用の帯水分を発走前（カード作成時 04:1x JST）に確定・保存する。

  yhat = 0.777 + 0.485*L + 0.322*log1p(P0)        （係数は評価キット band_prev_model.json と同一、選定期間のみで当てはめ・固定）
    L  = 直前の開催日の最終Rの NAR 公式実測水分（moisture_v2.previous_meeting()、ログの公式値）
    P0 = レース当日の雨量予報（Open-Meteo previous-runs API の precipitation_previous_day1 = 前日発行の予報、帯広、Asia/Tokyo の 0〜23時 24本の合計 mm）
  P0 が取れないときは yhat = L（L のみフォールバック）。L が確定していない（直前の開催日の公式最終値がログに無い）ときは帯なし＝補正しない。
  yhat >= 1.8 で ≥4歳平場に class_up 補正（z_class_up、符号−、重み0.25）が掛かる（判定はフロント側 age4ClassUpWet.js）。

point-in-time: L は前開催日の終了後に確定した値、P0 は前日発行の予報。当日の公式実測・S2（当日1R補正）・発走後の情報は使わない。
保存先 src/data/band_prevday.json（と public/band_prevday.json の写し）。日付ごとに一度だけ保存し、上書きしない（--replace-reason を付けたときだけ
旧値を history に残して差し替える）。moisture_prediction_log.json は読むだけ（書かない）。

usage: python3 scripts/band_prevday.py --date 2026-12-13 [--log PATH] [--dry-run] [--p0-evidence FILE] [--replace-reason TEXT]
"""
import argparse, hashlib, json, math, os, sys, tempfile, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import moisture_v2 as MV2  # previous_meeting(), log_actuals()

JST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'src/data/band_prevday.json'
PUBLIC = ROOT / 'public/band_prevday.json'
RACES = ROOT / 'src/data/races_from_pdf.json'
MODEL = dict(version='band-prev-v2-20261206', coef=[0.7770628077596384, 0.48529863341640816, 0.3223385080660951],
             names=['const', 'L_prev_meeting_last', 'log1p_P0_prevday'], threshold_wet=1.8, threshold_heavy=3.0,
             source='/workspace/banma_band_winner_profiles/prevday_v2/kit/band_prev_model.json (OLS, selection 2024-01-20..2024-12-31 rows with point-in-time P0)')
LAT, LON = 42.917397, 143.1454
P0_URL = ('https://previous-runs-api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}'
          '&hourly=precipitation_previous_day1&timezone=Asia%2FTokyo&start_date={d}&end_date={d}')

def now_jst(): return datetime.now(JST)
def sha(b): return hashlib.sha256(b).hexdigest()
def band_of(y):
    if y is None: return None
    return 'normal' if y < MODEL['threshold_wet'] else ('rain' if y < MODEL['threshold_heavy'] else 'heavy')

def fetch_p0(day, evidence=None):
    url = P0_URL.format(lat=LAT, lon=LON, d=day)
    try:
        if evidence:
            raw = Path(evidence).read_bytes(); retrieved = datetime.fromtimestamp(Path(evidence).stat().st_mtime, JST).isoformat(); via = 'evidence_file:' + str(evidence)
        else:
            req = urllib.request.Request(url, headers={'User-Agent': 'banma-hyo-band-prevday'})
            with urllib.request.urlopen(req, timeout=30) as r: raw = r.read()
            retrieved = now_jst().isoformat(); via = 'live_fetch'
        j = json.loads(raw)
        if j.get('utc_offset_seconds') != 32400: raise ValueError('timezone must be Asia/Tokyo')
        h = j['hourly']; vals = [v for t, v in zip(h['time'], h['precipitation_previous_day1']) if t[:10] == day]
        if len(vals) != 24 or any(v is None for v in vals): raise ValueError(f'incomplete hourly previous_day1 for {day}: n={len(vals)} nulls={sum(v is None for v in vals)}')
        return dict(status='ok', P0_mm=round(sum(vals), 4), hourly=vals, source_url=url, retrieved_at=retrieved, via=via, response_sha256=sha(raw),
                    model='Open-Meteo previous-runs best_match, precipitation_previous_day1 (issued the day before)')
    except Exception as e:
        return dict(status='failed', P0_mm=None, error=f'{type(e).__name__}: {e}', source_url=url, retrieved_at=now_jst().isoformat())

def meeting_dates(log):
    ds = set(MV2.log_actuals(log).keys())
    try: ds |= {r['race_date'] for r in json.loads(RACES.read_text()) if r.get('race_date')}
    except FileNotFoundError: pass
    for r in log.get('races', {}).values():
        if r.get('date'): ds.add(r['date'])
    return ds

def compute(day, log, p0):
    pm = MV2.previous_meeting(day, log, {})
    prior = sorted(d for d in meeting_dates(log) if d < day)
    expected_prev = prior[-1] if prior else None
    L = pm['actual'] if pm else None
    status_L = 'ok'
    if pm is None: status_L = 'missing'
    elif expected_prev and pm['date'] != expected_prev:
        status_L = f'not_final: previous meeting {expected_prev} has no official last-race moisture yet (latest logged {pm["date"]})'; L = None
    c = MODEL['coef']
    if L is None: y, formula = None, 'unavailable (L missing) -> no band, overlay not applied'
    elif p0['status'] == 'ok': y, formula = c[0] + c[1] * L + c[2] * math.log1p(p0['P0_mm']), 'const + b*L + c*log1p(P0)'
    else: y, formula = float(L), 'L_only_fallback (P0 unavailable)'
    return dict(race_date=day, band_source='prevday', model_version=MODEL['version'],
                L=L, L_status=status_L, L_date=pm['date'] if pm else None, L_race_no=pm['race_no'] if pm else None, L_source_url=pm.get('source_url') if pm else None,
                expected_prev_meeting=expected_prev,
                P0_mm=p0.get('P0_mm'), P0_status=p0['status'], P0=p0,
                yhat=None if y is None else round(y, 6), yhat_round1=None if y is None else round(y, 1), formula=formula,
                band=band_of(y), wet=(y is not None and y >= MODEL['threshold_wet']), fallback=('L_only' if (L is not None and p0['status'] != 'ok') else None),
                computed_at=now_jst().isoformat())

def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + '.'); os.write(fd, data); os.close(fd); os.replace(tmp, path)

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--date', default=now_jst().date().isoformat()); a.add_argument('--log', type=Path, default=MV2.DEFAULT_LOG)
    a.add_argument('--p0-evidence'); a.add_argument('--dry-run', action='store_true'); a.add_argument('--replace-reason')
    o = a.parse_args()
    log = json.loads(o.log.read_text())
    ent = compute(o.date, log, fetch_p0(o.date, o.p0_evidence))
    ent['moisture_log_sha256'] = sha(o.log.read_bytes())
    try: store = json.loads(OUT.read_text())
    except FileNotFoundError: store = dict(schema='band_prevday/v1', model=MODEL, policy='日付ごとに発走前に一度保存。上書きしない（差し替えは理由付きで history に旧値を残す）。S2・当日公式実測・発走後情報は不使用。', days={})
    old = store['days'].get(o.date)
    if old and not o.replace_reason:
        print(json.dumps(dict(status='kept_existing', date=o.date, existing=old, would_be=ent), ensure_ascii=False, indent=1)); return
    if old: ent['history'] = (old.get('history') or []) + [dict({k: v for k, v in old.items() if k != 'history'}, replaced_at=now_jst().isoformat(), replace_reason=o.replace_reason)]
    print(json.dumps(ent, ensure_ascii=False, indent=1))
    if o.dry_run: return
    store['days'][o.date] = ent; store['days'] = dict(sorted(store['days'].items()))
    data = (json.dumps(store, ensure_ascii=False, indent=1) + '\n').encode()
    write_atomic(OUT, data); write_atomic(PUBLIC, data)

if __name__ == '__main__': main()
