import pandas as pd
from pathlib import Path
OUT = Path('outputs')
t = (OUT / 'phase1_comparison_tables.md').read_text().split('\n')
# drop sections about 選別 (in-sample refit predictions)
keep, skip = [], False
for line in t:
    if line.startswith('#'):
        skip = '選別' in line
    if not skip:
        keep.append(line)
tables = '\n'.join(keep)

def fmt_sel():
    s = pd.read_csv(OUT / 'phase1_selection_log.csv')
    rows = []
    for tag in ['Split1', 'Split2', 'Split3_Fold2024', 'Split3_Fold2025', 'Split3_Fold2026']:
        g = s[s.tag == tag]
        for m in ['M1_LGBM_top3','M2_LGBM_rank','M3a_LGBM_win','M3b_LGBM_top2','M4_Linear','M5a_CatBoost_top3','M5b_CatBoost_rank','M3_LGBM_multitarget','M6_HeteroBlend']:
            gm = g[g.model == m]
            if m in ('M3_LGBM_multitarget', 'M6_HeteroBlend'):
                r = gm.iloc[0]
                rows.append((tag, m, 'ブレンド', r['選別R'], r['選別的中率%'], r['選別回収率%'], r['config']))
            else:
                # chosen = best by hit then return
                r = gm.sort_values(['選別的中率%', '選別回収率%'], ascending=False).iloc[0]
                rows.append((tag, m, r['config'], r['選別R'], r['選別的中率%'], r['選別回収率%'], ''))
    out = ['| 選別プロセス | モデル | 選択設定 | 選別R | 選別的中率% | 選別回収率% | ブレンド重み |', '|---|---|---|---|---|---|---|']
    for a, b, c, n, h, rr, cfg in rows:
        out.append(f'| {a} | {b} | {c} | {int(n)} | {h:.2f} | {rr:.2f} | {cfg} |')
    return '\n'.join(out)

head = Path('report_head.md').read_text()
tail = Path('report_tail.md').read_text()
rep = head + '\n\n## 選別期間での設定選択（学習期間のみで学習→選別期間で評価した値）\n\n' + fmt_sel() + '\n\n## 全カット比較表\n\n' + tables + '\n\n' + tail
Path('../reports/phase1_baseline_comparison.md').write_text(rep)
print(len(rep))
