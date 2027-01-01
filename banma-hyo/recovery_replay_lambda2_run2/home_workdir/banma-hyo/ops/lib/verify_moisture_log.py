#!/usr/bin/env python3
"""水分ログの追記専用チェック（書き込みはしない）。
usage: verify_moisture_log.py BEFORE.json AFTER.json --date YYYY-MM-DD --phase morning|1r|night
- 既存レースの v1 予測欄・保存時刻・v2 stage1/stage2 が1文字でも変わっていたら NG
- actual は追記のみ（actual_history の既存分が保存されていること）
- 発走時刻以降に保存された予測（v1 / v2 stage1 / v2 stage2）が新しく増えていたら NG
- 予測値が実測で埋められていないこと（新規予測は必ず発走前保存）
"""
import json, sys
from datetime import datetime
B, A = (json.load(open(p)) for p in sys.argv[1:3])
D = sys.argv[sys.argv.index('--date') + 1]; PHASE = sys.argv[sys.argv.index('--phase') + 1]
P = lambda s: datetime.fromisoformat(s)
ng = []
V1 = ('predicted_moisture', 'prediction_saved_at', 'prediction_status', 'attempts', 'scheduled_start_at', 'formula_version', 'inputs', 'forecast_key')
for rid, r in B['races'].items():
    a = A['races'].get(rid)
    if a is None: ng.append(f'{rid} disappeared'); continue
    for k in V1:
        if k in r and r[k] != a.get(k):
            # missing -> saved / missed は morning 以外の既存行で起きてはいけない
            if not (k in ('prediction_status', 'attempts') and r.get('prediction_saved_at') is None):
                ng.append(f'{rid} v1 {k} changed')
    h0 = r.get('actual_history') or []; h1 = a.get('actual_history') or []
    if h1[:len(h0)] != h0: ng.append(f'{rid} actual_history rewritten')
    for st in ('stage1', 'stage2'):
        s0 = (r.get('v2') or {}).get(st)
        if s0 and (a.get('v2') or {}).get(st) != s0: ng.append(f'{rid} v2 {st} changed')
for k, v in B.get('forecasts', {}).items():
    if A.get('forecasts', {}).get(k) != v: ng.append(f'forecast {k[:8]} changed')
new_pred = new_v2s1 = new_v2s2 = 0
for rid, a in A['races'].items():
    r = B['races'].get(rid, {})
    st = P(a['scheduled_start_at'])
    if a.get('prediction_saved_at') and a.get('prediction_saved_at') != r.get('prediction_saved_at'):
        new_pred += 1
        if P(a['prediction_saved_at']) >= st: ng.append(f'{rid} v1 saved after start')
    for name in ('stage1', 'stage2'):
        s1 = (a.get('v2') or {}).get(name); s0 = (r.get('v2') or {}).get(name)
        if s1 and not s0 and s1.get('saved_at'):
            if name == 'stage1': new_v2s1 += 1
            else: new_v2s2 += 1
            lim = st
            if P(s1['saved_at']) >= lim: ng.append(f'{rid} v2 {name} saved after start')
day = {k: v for k, v in A['races'].items() if v.get('date') == D}
out = {'ok': not ng, 'ng': ng[:20], 'n_ng': len(ng), 'date': D, 'phase': PHASE, 'date_races': len(day),
       'new_v1_predictions': new_pred, 'new_v2_stage1': new_v2s1, 'new_v2_stage2': new_v2s2,
       'date_v1_saved': sum(1 for v in day.values() if v.get('prediction_status') == 'saved'),
       'date_v1_values': sorted({v.get('predicted_moisture') for v in day.values() if v.get('predicted_moisture') is not None}),
       'date_actual_filled': sum(1 for v in day.values() if v.get('actual_moisture') is not None),
       'date_v2_effective': sorted({json.dumps((v.get('v2') or {}).get('effective')) for v in day.values()})[:3]}
print(json.dumps(out, ensure_ascii=False)); sys.exit(0 if not ng else 1)
