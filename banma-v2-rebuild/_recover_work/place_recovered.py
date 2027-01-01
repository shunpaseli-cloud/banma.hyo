#!/usr/bin/env python3
import os, re, json, shutil, py_compile, tempfile, collections
ROOT = '/workspace/banma-v2-rebuild'
STAGE = ROOT + '/_recover_work/stage2'
WORK = ROOT + '/_recover_work'

versions = json.load(open(WORK + '/versions2.json'))
KNOWN_PARTIAL = {'reports/phase5_preregistration.md': '初期の writeFile 5回分（8時46分〜9時21分）の本文が復元できず、9時43分・9時44分の追記5以降のみ'}
MARKER = re.compile(r'(omitted[- ]chars|chars? omitted|characters omitted|\[\.\.\.\s*\d[\d,]*\s*(?:chars?|characters|bytes)?\s*omitted|output trimmed|\[output truncated|\[truncated)', re.I)

def skip_reason(rel, size, path):
    parts = rel.split('/')
    if '__pycache__' in parts or rel.endswith('.pyc'):
        return '再生時の __pycache__'
    if rel.endswith('.log'):
        return '再生時に作られたログ（失敗メッセージのみ）'
    if size == 0:
        return '空ファイル（再生時の失敗で生成）'
    if os.path.basename(rel).startswith('fwd_bw_') and size <= 64:
        return 'ヘッダーのみの fwd_bw CSV（再生時の失敗で生成）'
    if rel.endswith('_stdout.txt') or rel == 'experiments/outputs/_peek.txt':
        return '再生時の標準出力（トレースバックのみ）'
    return None

def source_of(rel):
    vs = versions.get(rel)
    if rel == 'BRIEF.md':
        return '01MB8NYX3BA3H6（Read 表示から抽出）'
    if rel == 'share_for_lambda/phase5_rebuild/rebuild_features_v2.py':
        return '01MB8NY575Y3KX（9時22分の cp、元は experiments/rebuild_features.py 最終版）'
    if rel in ('experiments/train_phase5_at.py', 'experiments/phase5_young_rules5b.py'):
        return '01MB8NYKHTV6Y6（sed による生成を再適用）'
    if not vs:
        return '不明'
    runs = []
    for x in vs:
        r = x.get('f', '')[:14]
        if r and r not in runs:
            runs.append(r)
    return '、'.join(runs)

def nver(rel):
    vs = versions.get(rel)
    if not vs:
        return 1
    # duplicated loop append recorded twice
    n = len(vs)
    if rel in ('share_for_lambda/README.md', 'data_scraped/README.md'):
        n -= 1
    return n

rows, skipped = [], []
for dp, dn, fn in os.walk(STAGE):
    for f in sorted(fn):
        src = os.path.join(dp, f)
        rel = os.path.relpath(src, STAGE)
        size = os.path.getsize(src)
        why = skip_reason(rel, size, src)
        if why:
            skipped.append((rel, size, why)); continue
        data = open(src, 'rb').read()
        text = data.decode('utf-8', errors='replace')
        partial = rel in KNOWN_PARTIAL or bool(MARKER.search(text))
        note = KNOWN_PARTIAL.get(rel, '')
        if partial and rel not in KNOWN_PARTIAL:
            note = '省略マーカーを検出'
        target = os.path.join(ROOT, rel)
        if partial:
            placed = target + '.partial.recovered'
        elif os.path.exists(target) or os.path.lexists(target):
            placed = target + '.recovered'
        else:
            placed = target
        if os.path.exists(placed):
            if open(placed, 'rb').read() == data:
                status_note = '既に同じ内容で配置済み'
            else:
                placed = placed + '.new'
                status_note = '配置先に別内容があったため .new'
        else:
            status_note = ''
        if not os.path.exists(placed):
            os.makedirs(os.path.dirname(placed), exist_ok=True)
            shutil.copyfile(src, placed)
        if placed != target and not partial:
            note = (note + '；' if note else '') + '同名の既存ファイルがあるため別名で保存'
        rows.append(dict(rel=rel, placed=os.path.relpath(placed, ROOT), bytes=size, partial=partial,
                         note=note, extra=status_note, src=source_of(rel), nver=nver(rel), compile=None))

# compile
fails = []
for r in rows:
    if r['placed'].split('.recovered')[0].endswith('.py') or r['rel'].endswith('.py'):
        p = os.path.join(ROOT, r['placed'])
        try:
            with tempfile.TemporaryDirectory() as td:
                py_compile.compile(p, cfile=os.path.join(td, 'x.pyc'), doraise=True)
            r['compile'] = 'ok'
        except Exception as e:
            r['compile'] = 'fail'
            r['note'] = (r['note'] + '；' if r['note'] else '') + 'py_compile: ' + str(e).splitlines()[-1][:160]
            fails.append(r['rel'])

for r in rows:
    if r['compile'] == 'fail':
        r['status'] = 'コンパイル不可'
    elif r['partial']:
        r['status'] = '部分'
    else:
        r['status'] = '完全'

cnt = collections.Counter(r['status'] for r in rows)
pyrows = [r for r in rows if r['rel'].endswith('.py')]
pyok = sum(1 for r in pyrows if r['compile'] == 'ok')
renamed = [r for r in rows if r['placed'] != r['rel']]

unrec_reports = [
 ('reports/phase1_baseline_comparison.md', 'report_head.md と report_tail.md から組み立て。両部品は experiments/ に復元済みだが、結合結果の全文は記録に無い'),
 ('reports/phase4_results.md', '生成した表（/workspace/p4tables.md）を読み込んで作成。表の本文が残っていない'),
 ('reports/phase6_results.md', '生成した表 tables_phase6.md を含む。全文は記録に無い'),
 ('reports/phase7_results.md', 'heredoc の前後文と生成した表 tables_phase7.md の結合。表の全文が確認できない'),
 ('reports/phase8_results.md', '生成した表を含む書き込みで本文が未解決。後の表示は先頭のみ'),
 ('reports/phase9_age2_analysis.md', '/tmp/phase9_head.md と生成データ phase9_lists_md.txt の結合'),
 ('reports/phase11_results.md', '前後文と生成した表 tables_phase11.md の結合。表の全文が残っていない'),
 ('reports/phase12_p4_rework.md', 'experiments/phase12/write_report.py が生成。生成結果の全文は記録に無い'),
 ('reports/phase13_value_proxy.md', 'experiments/phase13/write_report.py が生成。生成結果の全文は記録に無い'),
 ('reports/phase14_older_flat.md', '生成した表 tables_phase14.md を含む書き込みで本文が未解決'),
 ('reports/forward_log.md', '表示はあるが途中で切れている'),
 ('USER_CONTEXT.md', '表示はあるが途中で切れている（表示分 約2,838バイト、記録上のサイズ 4,306バイト）'),
]
six = [
 'banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_race.csv',
 'banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv',
 'banma-hyo/validations/miss_deep_dive_20261228/_race_features.pkl',
 'banma-hyo/validations/miss_deep_dive_20261228/_horses.pkl',
 'banma-hyo/validations/jockey_and_sled_affinity_20261228/_starts_features.pkl',
 'banma-hyo/validations/zero_base_raw_features_20261228/_zb_horses.pkl',
]
pkls = ['experiments/frozen_candidate/NP_P2_base_bag_preprocessor.pkl','experiments/frozen_candidate/NP_P2_rank_feat_bag_preprocessor.pkl','experiments/frozen_candidate/NP_P3_rank_bag_preprocessor.pkl','experiments/outputs/rebuild_2026.pkl','experiments/phase6/feat_base_noext.pkl','experiments/phase6/feat_ext_hist.pkl','experiments/phase6/feat_ext_hist_v2.pkl','experiments/phase7/feat_pedigree.pkl','experiments/phase7/feat_pedigree_v1_agebug.pkl','experiments/phase9/phase9_race_table.pkl','experiments/phase9/phase9_oos_horses.pkl','experiments/phase9/phase9_horse_table.pkl','experiments/phase10/base_table.pkl','experiments/phase12/components.pkl','data/base_runs_v1.pkl','data/base_runs_v2.pkl']
cbms = [f'experiments/frozen_candidate/{m}_seed{s}.cbm' for m in ('NP_P2_base_bag','NP_P2_rank_feat_bag','NP_P3_rank_bag') for s in (42,7,99,123,2024)]
cbms += ['experiments/frozen_candidate_graded/ 配下の .cbm（NP_P2_base_bag_seed42.cbm など）']
bigcsv = ['data_scraped/history_2019_2021.csv','data_scraped/history_races_2019_2021.csv','data_scraped/pedigree.csv','data_scraped/pedigree_clean.csv','data_scraped/racecard_20270102.csv','data_scraped/body_weight_20261228_20261230.csv','data_scraped/results_races_20261228_20261230.csv','data_scraped/ability_test/ability_test_results_v3.csv','data_scraped/nouryoku_kensa/nouryoku_kensa_results.csv','experiments/outputs/forward_features.csv.gz','experiments/outputs/forward_predictions_all.csv','experiments/outputs/forward_pred_20270102.csv','experiments/outputs/rebuild_match.csv','experiments/outputs/benchmark_H_prev_all3_race_results.csv','share_for_lambda/phase5_rebuild/fwd_bw_20261221.csv','share_for_lambda/phase5_rebuild/fwd_bw_20261228_30.csv','share_for_lambda/daily_20270102/ と daily_20270103/ の box.csv・box_p4_graded.csv・horse_scores.csv（予測CSVから生成。1月2日分・1月3日分の再構築版は既存）','phase4_time_components.csv.gz など学習・評価の中間出力（*.csv.gz）']

L = []
L.append('# 会話記録からの元ファイル復元結果（2027年1月1日）')
L.append('')
L.append('保存済みの会話記録15本から、失われた `/home/workdir/banma-v2-rebuild/` のファイルを取り出し、同じ相対パスで `/workspace/banma-v2-rebuild/` に配置した。各ファイルは記録上いちばん新しい版を使い、後から行われた sed などの編集は再現できるものを適用した。既存ファイルは上書きしていない。')
L.append('')
L.append('## 件数')
L.append('')
L.append(f'- 配置したファイル: {len(rows)} 件')
L.append(f'  - 完全: {cnt["完全"]} 件')
L.append(f'  - 部分: {cnt["部分"]} 件')
L.append(f'  - コンパイル不可: {cnt["コンパイル不可"]} 件')
L.append(f'- .py: {len(pyrows)} 件中 py_compile 成功 {pyok} 件')
L.append(f'- 既存ファイルと重なり別名（.recovered / .partial.recovered）で保存: {len(renamed)} 件')
L.append(f'- 再生時の生成物として除外: {len(skipped)} 件')
L.append(f'- 存在は分かるが復元できないファイル: 下の節を参照')
L.append('')
L.append('## 復元ファイル一覧')
L.append('')
L.append('| 元の相対パス | 配置先 | バイト | 版数 | 状態 | 出典（記録） | 備考 |')
L.append('|---|---|---:|---:|---|---|---|')
for r in sorted(rows, key=lambda r: r['rel']):
    note = '；'.join(x for x in (r['note'], r['extra'], 'py_compile 成功' if r['compile']=='ok' else '') if x)
    L.append(f"| {r['rel']} | {r['placed']} | {r['bytes']} | {r['nver']} | {r['status']} | {r['src']} | {note} |")
L.append('')
L.append('## 除外した再生時の生成物')
L.append('')
L.append('会話記録のコマンドを再生したときに新しくできたもので、元のファイルではない。')
L.append('')
for rel, size, why in sorted(skipped):
    L.append(f'- {rel}（{size} バイト）: {why}')
L.append('')
L.append('## 存在は分かるが復元できないファイル')
L.append('')
L.append('### banma-hyo/validations の元データ6ファイル（読み取り専用の参照元）')
L.append('')
for s in six: L.append(f'- {s}')
L.append('')
L.append('### モデル・前処理のバイナリ（*.pkl）')
L.append('')
for s in pkls: L.append(f'- {s}')
L.append('')
L.append('### 学習済みモデル（*.cbm）')
L.append('')
for s in cbms: L.append(f'- {s}')
L.append('')
L.append('記録にはバイナリの中身が残らないため復元できない。なお experiments/frozen_candidate/ と frozen_candidate_acc_r2/ にある .cbm は、消失後の再構築（r1・acc_r2）で作り直したもので、元のファイルそのものではない。')
L.append('')
L.append('### 大きな CSV・中間出力')
L.append('')
for s in bigcsv: L.append(f'- {s}')
L.append('')
L.append('### 生成した表に依存する結果レポートなど')
L.append('')
for s, why in unrec_reports: L.append(f'- {s}: {why}')
L.append('')
out = ROOT + '/reports/recovered_files_20270101.md'
if os.path.exists(out):
    out = ROOT + '/reports/recovered_files_20270101.md.recovered'
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, 'w', encoding='utf-8').write('\n'.join(L))

print('placed', len(rows), dict(cnt))
print('py', len(pyrows), 'ok', pyok, 'fail', fails)
print('renamed', len(renamed))
for r in renamed: print('  ', r['rel'], '->', r['placed'])
print('partial', [r['rel'] for r in rows if r['partial']])
print('skipped', len(skipped))
print('report', out)
keys = ['experiments/rebuild_features.py','experiments/eval_harness.py','experiments/run_graded_cand.py','experiments/run_forward_eval.py','experiments/prod_compare.py','share_for_lambda/phase5_rebuild/rebuild_features_v2.py','experiments/train_phase1.py','experiments/train_phase2.py','experiments/train_phase2_bag.py','experiments/train_phase3_bag.py','experiments/train_phase4_nop.py','experiments/train_phase4_time.py','experiments/phase4_rules.py','experiments/freeze_phase4.py','experiments/frozen_scoring.py','experiments/frozen_candidate/README.md','experiments/frozen_candidate_graded/README.md','BRIEF.md','share_for_lambda/README.md','data_scraped/README.md','share_for_lambda/daily_20270102/README.md','reports/phase5_preregistration.md']
by = {r['rel']: r for r in rows}
for k in keys:
    r = by.get(k)
    print('KEY', k, 'MISSING' if not r else f"{r['placed']} {r['bytes']} {r['status']} {r['compile']}")
for r in rows:
    if r['rel'].startswith('data_scraped/') and r['rel'].endswith('.py'):
        print('SCRAPER', r['rel'], r['placed'], r['bytes'], r['status'], r['compile'])
