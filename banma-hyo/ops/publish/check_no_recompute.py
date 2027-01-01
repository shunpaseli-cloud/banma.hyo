#!/usr/bin/env python3
"""公開前チェック: ブラウザは同梱の出走表（src/data/races_from_pdf.json）がある日の予想をその場で再計算するため、
発走前保存の行（合議・重賞差し替え・固定を含む）がある日付が races_from_pdf.json に入っていたら中止する。
あわせて public と src/data の予想JSONが同一であることを確かめる。 使い方: check_no_recompute.py <frontend dir>"""
import json, sys, pathlib, hashlib
fe = pathlib.Path(sys.argv[1])
snap = json.loads((fe / 'src/data/prediction_snapshot.json').read_text())
pre = sorted({r['race_date'] for r in snap['races'] if r.get('snapshot_timing') == 'prestart'})
rp = json.loads((fe / 'src/data/races_from_pdf.json').read_text())
bundled = sorted({r['race_date'] for r in rp})
latest = pre[-1] if pre else None
bad = [d for d in bundled if latest and d >= latest]
# 最新の保存日（公開対象）の出走表が同梱されていたら NG
print(json.dumps({'latest_saved_date': latest, 'bundled_racecard_dates_tail': bundled[-3:], 'conflict': bad}, ensure_ascii=False))
ok = not bad
for a, b in [('public/prediction-snapshot.json', 'src/data/prediction_snapshot.json'), ('public/recommendations.json', 'src/data/recommendations.json'),
             ('public/confidence-results.json', 'src/data/confidence-results.json'), ('public/prediction-version.json', 'src/data/prediction_version.json')]:
    if hashlib.sha256((fe / a).read_bytes()).digest() != hashlib.sha256((fe / b).read_bytes()).digest():
        print('public と src/data が不一致:', a); ok = False
sys.exit(0 if ok else 1)
