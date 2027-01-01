#!/usr/bin/env python3
"""構成A（実際の本番コード）を2026年の過去日に再現する。
本番アプリ出力: validations/prod_app_backtest_20270101/runs/asis/prod/<日付>/（読むだけ。races.csv・horses.csv を work/prod_dirs にコピー）
再建入力: phase4_scores.csv.gz の Split3_Fold2026（2025年までで学習、2026年はテスト）から
  share_for_lambda 形式の daily_<日付>/horse_scores.csv（NP_blend）と box_p4_graded.csv（P4_basebag+P3rank）を work/share_hist に作る。
その上で本番の ops/prod/graded_p4_apply.py → ops/prod/consensus_rain_apply.py をそのまま（dryrun）呼ぶ。本番コードは変更しない。
"""
import os, sys, json, shutil, subprocess, pathlib
import pandas as pd
W = pathlib.Path('/home/workdir/banma-hyo/validations/prod_full_config_2026_20270101')
ROOT = pathlib.Path('/home/workdir/banma-hyo')
RUNS = ROOT / 'validations/prod_app_backtest_20270101/runs/asis/prod'
SH = W / 'work/share_hist'; PD = W / 'work/prod_dirs'
OUTROOT = ROOT / 'shadow_records/_dryrun/prod_full_config_2026_20270101'
RD = pd.read_csv(ROOT / 'validations/missed_horse_profile_20270101/race_dataset.csv').set_index('rid')
P = pd.read_csv('/home/workdir/banma-v2-rebuild/experiments/outputs/phase4_scores.csv.gz')
P = P[(P.split == 'Split3_Fold2026') & P.model.isin(['NP_blend', 'P4_basebag+P3rank'])].copy()
P['DN'] = P.rid.str[:8]
log = open(W / 'work/build_A.log', 'a')
dates = sorted(d.name for d in RUNS.iterdir() if d.is_dir() and d.name <= '20261221')
for DN in dates:
    D = f'{DN[:4]}-{DN[4:6]}-{DN[6:]}'
    pdir = PD / DN
    if not pdir.exists():
        pdir.mkdir(parents=True)
        for f in ['races.csv', 'horses.csv', 'manifest.json']:
            shutil.copy2(RUNS / DN / f, pdir / f)
    sd = SH / f'daily_{DN}'
    if not sd.exists():
        sd.mkdir(parents=True)
        q = P[(P.DN == DN) & (P.model == 'NP_blend')].copy()
        q['date'] = D; q['layer'] = q.rid.map(RD.layer)
        q = q.sort_values(['rid', 'score', 'umaban'], ascending=[True, False, True])
        q['rank'] = q.groupby('rid').cumcount() + 1
        q[['rid', 'date', 'layer', 'umaban', 'score', 'rank']].to_csv(sd / 'horse_scores.csv', index=False)
        g = P[(P.DN == DN) & (P.model == 'P4_basebag+P3rank')].sort_values(['rid', 'score', 'umaban'], ascending=[True, False, True])
        rows = []
        for rid, x in g.groupby('rid'):
            u = list(x.umaban.astype(int))[:3]
            rows.append(dict(rid=rid, race_no=int(rid[-2:]), umaban1=u[0], umaban2=u[1], umaban3=u[2], layer=RD.layer.get(rid, ''),
                             model='P4_basebag+P3rank', train_end='2025-12-31'))
        pd.DataFrame(rows).to_csv(sd / 'box_p4_graded.csv', index=False)
    env = dict(os.environ, BANMA_REBUILD_SHARE=str(SH), BANMA_CONSENSUS_RUNS=str(W / 'work/consensus_runs'),
               BANMA_DATA_RO=str(W / 'work/data_ro_unused'), PYTHONDONTWRITEBYTECODE='1')
    for cmd in ([sys.executable, str(ROOT / 'ops/prod/graded_p4_apply.py'), '--date', D, '--mode', 'dryrun', '--prod-dir', str(pdir)],
                [sys.executable, str(ROOT / 'ops/prod/consensus_rain_apply.py'), '--date', D, '--mode', 'dryrun', '--prod-dir', str(pdir),
                 '--out-root', str(OUTROOT), '--no-wait']):
        r = subprocess.run(cmd, env=env, capture_output=True, text=True)
        log.write(json.dumps({'date': D, 'cmd': cmd[1].split('/')[-1], 'rc': r.returncode, 'out': r.stdout.strip()[-600:], 'err': r.stderr.strip()[-600:]}, ensure_ascii=False) + '\n')
        if r.returncode != 0: print('ERR', D, cmd[1], r.stderr[-400:])
print('done', len(dates))
