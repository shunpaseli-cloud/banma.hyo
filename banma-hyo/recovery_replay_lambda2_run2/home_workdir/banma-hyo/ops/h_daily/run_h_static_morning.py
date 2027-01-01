#!/usr/bin/env python3
"""毎朝の静的H一式（本番の run_prod_prediction_save.sh から呼ぶ。h_static_apply.py の前）。
1) 前日までの開催日で、結果の日次JSON（ops/h_daily/official_daily/）が無い日は、競走成績ページから作る（build_official_daily.py --fetch）。
   1月分の公式月次ZIPが出るまでの代わり。夜の精算（run_shadow_settle.sh）でも同じJSONを作っている。
2) ≤3歳: run_h_daily.py（11月7日凍結の静的H）
3) ≥4歳平場: ラムダ2の age4flat_daily.py（O_H50＋class_up、11月凍結）を --official-json 付きで実行 → ops/h_daily/out/<日付>/age4flat_scores.csv
   （--fetch-official は使わない: 1月分の月次ZIPが無いので必ず失敗するため）
4) 影(a): ops/prod/age4flat_h2m_minus_shadow.py（記録だけ）
どれかが失敗しても次へ進み、結果を1行JSONで返す（終了コードは 2) が失敗したときだけ非0）。
usage: run_h_static_morning.py --date YYYY-MM-DD [--prod-dir DIR] [--out-root DIR] [--shadow-root DIR] [--official-dir DIR] [--no-fetch]
"""
import argparse, json, subprocess, sys, pathlib, datetime
ROOT = pathlib.Path('/home/workdir/banma-hyo'); HD = ROOT / 'ops/h_daily'; EXT = ROOT / 'validations/h_pipeline_extend_20270101'
L2 = EXT / 'age4flat_lambda2/age4flat_daily.py'
def run(cmd, timeout=1500):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env={'PYTHONDONTWRITEBYTECODE': '1', 'PATH': '/usr/local/bin:/usr/bin:/bin', 'TZ': 'Asia/Tokyo', 'HOME': '/home/box'})
    sys.stderr.write(r.stderr[-4000:]); last = (r.stdout.strip().splitlines() or [''])[-1]
    return r.returncode, last[:600]
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--date', required=True); ap.add_argument('--prod-dir'); ap.add_argument('--out-root', default=str(HD / 'out'))
    ap.add_argument('--shadow-root', default=str(ROOT / 'shadow_records')); ap.add_argument('--official-dir', default=str(HD / 'official_daily')); ap.add_argument('--no-fetch', action='store_true')
    ap.add_argument('--card'); ap.add_argument('--no-zip', action='store_true')
    a = ap.parse_args(); D = a.date; DN = D.replace('-', ''); res = dict(date=D)
    canon_last = '2026-12-30'; prevday = (datetime.date.fromisoformat(D) - datetime.timedelta(days=1)).isoformat()
    # 1) 前日までの開催日（出走表がある日）の結果JSON
    days = set()
    for cdir in [EXT / 'racecard_grokbot', HD / 'cards']:
        for f in cdir.glob('*/entries_*.csv'):
            dd = f.stem.split('_')[-1]; dd = f'{dd[:4]}-{dd[4:6]}-{dd[6:8]}'
            if canon_last < dd <= prevday: days.add(dd)
    od = pathlib.Path(a.official_dir); built = {}
    for dd in sorted(days):
        if list(od.glob(f"obihiro_daily_{dd.replace('-', '')}*.json")): built[dd] = 'exists'; continue
        if a.no_fetch: built[dd] = 'missing(no-fetch)'; continue
        rc, last = run([sys.executable, str(HD / 'build_official_daily.py'), '--date', dd, '--fetch', '--out-dir', str(od)], 900); built[dd] = f'rc={rc} {last[:200]}'
    res['official_daily'] = built
    offs = []
    for dd in sorted(days):
        ps = sorted(od.glob(f"obihiro_daily_{dd.replace('-', '')}*.json"))
        if ps: offs.append(str(max(ps, key=lambda p: json.load(open(p))['meta']['races'])))
    # 2) ≤3歳 静的H
    cmd = [sys.executable, str(HD / 'run_h_daily.py'), '--date', D, '--out-root', a.out_root, '--official-dir', str(od)]
    if a.prod_dir: cmd += ['--prod-dir', a.prod_dir]
    if a.card: cmd += ['--card', a.card]
    if a.no_zip: cmd += ['--no-zip']
    rc_h, last = run(cmd); res['run_h_daily'] = dict(rc=rc_h, out=last)
    hdir = pathlib.Path(a.out_root) / DN; man = json.load(open(hdir / 'manifest.json')) if (hdir / 'manifest.json').is_file() else {}
    res['provisional'] = man.get('provisional'); res['missing_result_days'] = man.get('missing_result_days')
    # 3) ≥4歳平場（ラムダ2）
    card = pathlib.Path(man.get('card_source', '')) if man.get('card_source') else None
    if card and card.name.startswith('entries_'):
        cmd = [sys.executable, str(L2), '--date', D, '--card-dir', str(card.parent), '--out', str(hdir / 'age4flat_scores.csv')]
        if offs: cmd += ['--official-json'] + offs
        rc4, last = run(cmd); res['age4flat_daily'] = dict(rc=rc4, out=last)
    else: res['age4flat_daily'] = dict(rc=None, out=f'出走表が entries 形式でないため未実行（{card}）。h_static_apply は本番コード代替になる')
    # 4) 影(a)
    if (hdir / 'age4flat_scores.csv').is_file():
        rc5, last = run([sys.executable, str(ROOT / 'ops/prod/age4flat_h2m_minus_shadow.py'), '--date', D, '--h-dir', str(hdir), '--out-root', a.shadow_root])
        res['shadow_age4flat_h2m_minus'] = dict(rc=rc5, out=last)
    else: res['shadow_age4flat_h2m_minus'] = dict(rc=None, out='age4flat_scores.csv が無いので未実行')
    print(json.dumps(res, ensure_ascii=False)); return 0 if rc_h == 0 else rc_h
if __name__ == '__main__': sys.exit(main())
