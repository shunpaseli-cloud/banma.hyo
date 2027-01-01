import pandas as pd, numpy as np
JP={'prev_fs':'前走着順スコア（頭数補正）','last5_fs_mean':'近5走平均着順スコア','last5_fs_std':'近5走着順ばらつき','prev25_fs_mean':'2〜5走前平均着順スコア',
'career_top3':'通算3着内率','past_form':'通算着順スコア（past_form）','opp_diff':'相手平均実力の変化（負=相手弱化）','opp_strength':'今回相手平均実力','j_top3_sh':'今回騎手の過去3着内率',
'j_win_sh':'今回騎手の過去勝率','p_top3_sh':'騎手×馬の過去3着内率','sled':'負担重量','rel_sled_calc':'レース内相対斤量','sled_diff':'前走比斤量変化','prev_bw':'前走公式馬体重',
'prev_bw_rel':'レース内相対・前走馬体重','prev_bw_change':'前走馬体重の前々走比変化','age':'年齢','career_starts':'過去出走数','days_since':'前走からの日数','umaban':'馬番','field':'頭数','jockey_upgrade':'騎手の質の変化（乗替）',
'career_win':'通算勝率','top3_streak':'連続3着内数','p_dtop3_h':'騎手×馬の相性差','band_top3_cur':'同水分帯3着内率','no_prev':'前走なし','sled_change_vs_last3':'近3走平均比斤量変化','form_slope':'近3走フォーム傾き','win_rate_10':'近10走勝率',
'prev_finish_ratio':'前走着順÷頭数','p25_best_fin':'近5走最高着順','layer_change':'クラス変更','band_fit_diff':'水分帯適性差','moist_diff':'前走比水分変化','sex_male':'牡','sex_gelding':'セン','is_le3':'3歳以下層','is_graded':'重賞','pair_n':'騎手×馬の過去騎乗数','same_prev_jockey':'前走と同じ騎手','jockey_change':'騎手乗替','prev_j_top3_sh':'前走騎手の3着内率','moisture':'水分','race_no':'レース番号','prev_opp_strength':'前走時点の相手平均実力'}
def base_of(c): return c.replace('__z','').replace('__rp','')
def kind_of(c): return 'レース内Z' if c.endswith('__z') else ('レース内順位pct' if c.endswith('__rp') else '実値')
def p1tab(segfile):
    d=pd.read_csv(segfile,index_col=0)
    d['base']=[base_of(c) for c in d.index]
    best=d.sort_values('min_sep',ascending=False).groupby('base').head(1).sort_values('min_sep',ascending=False)
    rows=['| 順位 | 生特徴量 | 表現 | train レース内AUC | 2026年 レース内AUC | train 平均差（3着内−4着以下） | 2026年 平均差 | train p値 | 2026年 p値 |','|---:|---|---|---:|---:|---:|---:|---:|---:|']
    for i,(c,r) in enumerate(best.head(15).iterrows(),1):
        rows.append(f"| {i} | {JP.get(r.base,r.base)} | {kind_of(c)} | {r.train_within_race_auc:.3f} | {r.test_within_race_auc:.3f} | {r.train_diff:+.3f} | {r.test_diff:+.3f} | {r.train_p:.3g} | {r.test_p:.3g} |")
    return '\n'.join(rows)
U=pd.read_csv('p1_univariate_all.csv')
def p1req():
    keys=['prev_fs','last5_fs_mean','last5_fs_std','prev25_fs_mean','career_top3','opp_diff','opp_strength','j_top3_sh','j_win_sh','p_top3_sh','sled_diff','rel_sled_calc','prev_bw','prev_bw_rel','age','career_starts','days_since','umaban']
    segs=['外れ全体','0頭絡み','1頭絡み','2頭絡み']
    rows=['| 生特徴量 | '+' | '.join([f'{s} train / 2026年' for s in segs])+' |','|---|---|---|---|---|']
    for k in keys:
        cells=[]
        for s in segs:
            u=U[(U.segment==s)&(U.kind=='実値')&(U.feature==k)].set_index('period').within_race_auc
            cells.append(f"{u['train']:.3f} / {u['test2026']:.3f}")
        rows.append(f'| {JP[k]} | '+' | '.join(cells)+' |')
    return '\n'.join(rows)
P=pd.read_csv('p2_interactions_long.csv')
def p2tab(a,b):
    s=P[(P.fa==a)&(P.fb==b)]
    rows=[f'| {a} | {b} | train 頭数 | train 3着内率 | 2026年 頭数 | 2026年 3着内率 |','|---|---|---:|---:|---:|---:|']
    for (x,y),g in s.groupby(['a','b'],sort=True):
        t=g[g.period=='train']; e=g[g.period=='test2026']
        tn=int(t.n.iloc[0]) if len(t) else 0; en=int(e.n.iloc[0]) if len(e) else 0
        tr=f'{100*t.rate.iloc[0]:.1f}%' if len(t) else '—'; er=f'{100*e.rate.iloc[0]:.1f}%' if len(e) else '—'
        rows.append(f'| {x} | {y} | {tn} | {tr} | {en} | {er} |')
    return '\n'.join(rows)
bt=P[P.period=='train'].base.iloc[0]; be=P[P.period=='test2026'].base.iloc[0]
M=pd.read_csv('p3_metrics_by_period_layer.csv')
def short(p):
    return p.replace('確認期間（2025年1月1日〜2026年11月7日）','確認期間').replace('全期間（2023年1月2日〜2026年12月21日）','全期間')
SHOW=[('現行 H_prev_all3','現行 H_prev_all3'),
 ('ZB ens（2023〜2024年学習）','ゼロベース最良（2023〜2024年学習）'),
 ('ZB ens（展開版 2023〜2025年学習）','ゼロベース最良・展開版（2023〜2025年学習）'),
 ('ZB ens（ウォークフォワードOOF）','ゼロベース最良・ウォークフォワードOOF'),
 ('ZB logit_rel_only_C0.01（2023〜2024年学習）','ゼロベース線形 logit（2023〜2024年学習）'),
 ('ZB hgbclf_raw+rel_it100（2023〜2024年学習）','ゼロベース非線形 HGB（2023〜2024年学習）')]
def m3(layer):
    rows=['| モデル | 期間 | R数 | 的中 | 的中率 | 参考回収率 | 0頭絡み |','|---|---|---:|---:|---:|---:|---:|']
    for key,lab in SHOW:
        x=M[(M.model==key)&(M.layer==layer)]
        for _,r in x.iterrows():
            rows.append(f'| {lab} | {short(r.period)} | {r.races} | {r.hits} | {r.hit_rate:.2f}% | {r.roi:.2f}% | {r.zero} |')
    return '\n'.join(rows)
def layer_tab():
    rows=['| 期間 | 層 | 現行 的中（的中率 / 回収率 / 0頭） | ZB最良 的中（的中率 / 回収率 / 0頭） | ZB展開版 的中（的中率 / 回収率 / 0頭） |','|---|---|---|---|---|']
    for p in ['2025年内部検証','2026年テスト','確認期間（2025年1月1日〜2026年11月7日）','全期間（2023年1月2日〜2026年12月21日）']:
        for lay in ['≤3歳','≥4歳平場','重賞','3層合計']:
            def g(mn):
                r=M[(M.model==mn)&(M.layer==lay)&(M.period==p)].iloc[0]
                return f"{int(r.hits)}（{r.hit_rate:.2f}% / {r.roi:.2f}% / {int(r.zero)}）"
            rows.append(f'| {short(p)} | {lay} | {g("現行 H_prev_all3")} | {g("ZB ens（2023〜2024年学習）")} | {g("ZB ens（展開版 2023〜2025年学習）")} |')
    return '\n'.join(rows)
BO=pd.read_csv('p3_bootstrap_vs_current.csv')
def boot_tab():
    rows=['| モデル | 期間 | Δ的中 | Δ的中率 | Δ回収率 | レース単位95%CI Δ的中率 | レース単位95%CI Δ回収率 | 日別ブロック95%CI Δ的中率 | 日別ブロック95%CI Δ回収率 |','|---|---|---:|---:|---:|---|---|---|---|']
    for key,lab in SHOW[1:4]:
        for _,r in BO[BO.model==key].iterrows():
            p=short(r.period)
            extra=''
            if 'ウォークフォワード' in key and p in ('全期間','2023〜2024年'):
                extra='（※基準と母集団不一致のため参考外）'
            rows.append(f'| {lab} | {p}{extra} | {int(r.d_hits):+d} | {r.d_hit_rate:+.2f}pt | {r.d_roi:+.2f}pt | {r.race_dhr_lo:+.2f}〜{r.race_dhr_hi:+.2f} | {r.race_droi_lo:+.2f}〜{r.race_droi_hi:+.2f} | {r.day_dhr_lo:+.2f}〜{r.day_dhr_hi:+.2f} | {r.day_droi_lo:+.2f}〜{r.day_droi_hi:+.2f} |')
    return '\n'.join(rows)
SEL=pd.read_csv('p3_model_selection_2025.csv')
def sel_tab():
    rows=['| 順位 | 候補 | 2025年内部検証 的中 | 的中率 | 参考回収率 | 0頭絡み |','|---:|---|---:|---:|---:|---:|']
    for i,(_,r) in enumerate(SEL.head(12).iterrows(),1):
        rows.append(f'| {i} | {r["name"]} | {int(r.val_hits)} | {100*r.val_hits/1656:.2f}% | {r.val_roi:.2f}% | {int(r.val_zero)} |')
    return '\n'.join(rows)
D4=pd.read_csv('p4_diff_vs_current.csv')
def d4tab():
    rows=['| モデル | 期間 | 現行的中 | ZB的中 | 両方的中 | 新たに的中 | 落とした的中 | 同一BOX | 現行0頭絡みのうちZB的中 | 現行1頭絡みのうちZB的中 | 現行2頭絡みのうちZB的中 |','|---|---|---:|---:|---:|---:|---:|---:|---|---|---|']
    for key,lab in SHOW[1:4]:
        for _,r in D4[(D4.model==key)&(D4.layer=='3層合計')].iterrows():
            rows.append(f'| {lab} | {short(r.period)} | {r.cur_hit} | {r.zb_hit} | {r.both} | {r.new_hit} | {r.lost_hit} | {r.same_box}/{r.races} | {r.zb_hit_cur_miss_k0}/{r.cur_miss_k0} | {r.zb_hit_cur_miss_k1}/{r.cur_miss_k1} | {r.zb_hit_cur_miss_k2}/{r.cur_miss_k2} |')
    return '\n'.join(rows)
IMP=pd.read_csv('p4_permutation_importance_2026.csv')
cur={'prev_fs':'搭載（form_last1）','prev_finish_ratio':'搭載（form_last1相当）','past_form':'搭載（通算着順系）','last5_fs_mean':'搭載（last5_fin_mean）','last5_fs_std':'搭載（last5_fin_std）',
 'sled':'搭載','sled_diff':'搭載（sled_change_prev）','sled_change_vs_last3':'搭載（sled_change_vs_last3mean）','prev_bw':'搭載（body_weight）','age':'搭載','career_starts':'搭載','field':'搭載',
 'career_win':'搭載近縁（horse_win_rate_10）','win_rate_10':'搭載','career_top3':'一部','opp_diff':'未搭載','opp_strength':'未搭載','prev_opp_strength':'未搭載','p_top3_sh':'一部（same_jockey系）','p_dtop3_h':'一部'}
def imp_tab(model):
    g=IMP[IMP.model==model].sort_values('auc_drop',ascending=False).head(15)
    rows=['| 順位 | 特徴量 | 表現 | AUC低下 | BOX的中低下（3回平均） | 現行モデルでの扱い |','|---:|---|---|---:|---:|---|']
    for i,(_,r) in enumerate(g.iterrows(),1):
        b=base_of(r.feature)
        rows.append(f"| {i} | {JP.get(b,b)} | {kind_of(r.feature)} | {r.auc_drop:+.4f} | {r.hits_drop:+.1f} | {cur.get(b,'—')} |")
    return '\n'.join(rows)
rep=f"""# ばん馬表 ゼロベース生特徴量空間の比較検証（2026年12月28日）

対象: 全6,979R・65,063走（2023年1月2日〜2026年12月21日）。本番には何も反映していない。

## 結論
- 現行モデルの重み・スコアを一切使わず、発走前の生特徴量だけでゼロベース再学習しても、**現行 H_prev_all3 をOOSで上回らなかった**。2025年内部検証で選ばれた最良（線形logit＋非線形HGBのレース内順位平均）は、2025年内部検証 114的中（現行133）、2026年テスト 106的中（現行138）、確認期間 208的中（現行257）。2026年テストの参考回収率は 69.94%（現行123.57%）。
- 外れレースで3着内馬と4着以下馬を最もよく分けた生特徴量は、**近5走平均・前走着順・通算実績・騎手×馬の3着内率**で、いずれも現行モデルが既に取り込んでいる種類の情報。**相手平均実力の変化（相手弱化）**は一貫して分離力があるが（外れ全体レース内AUC train 0.442 / 2026年 0.439、低いほど3着内）、上位の近走成績ほどではない。
- **0頭絡みレースでは近走成績の分離力が逆転**する（近5走平均 AUC train 0.464 / 2026年 0.438）。現行が全滅するレースでは、成績の良い馬が沈み、成績の悪い馬が来るため、生の成績特徴量だけでは0頭絡みを救えない。
- 判定: **現行維持**。ゼロベースモデルの本番反映はしない。

## 前提・手順
- 基準検算: H_prev_all3 全期間 456的中・6.53%・89.21%、2026年テスト 138的中・7.90%・123.57%、確認期間（2025年1月1日〜2026年11月7日）257的中・8.09%・106.62%、2025年 133的中・8.03%・87.10% を再現。
- 現行の重み・スコア・モデル順位・BOXは学習入力に不使用。現行が外したレース集合の切り出しと、最後の比較にのみ使用。
- 発走前情報のみ。当日オッズ・人気・当日測定馬体重は不使用。馬体重は前走公式馬体重のみ。baseline由来の非出走5行は除外（65,063走）。
- 0頭絡みは「BOX3頭のうち3着内0頭」で数え、同着でBOX全滅した5Rを含む696R（基準CSVの zero 列は691R）。
- 三連単3頭BOX（600円/R）。的中・払戻は払戻組合せとBOXの一致で判定（基準と100%一致を確認）。同点は馬番昇順。
- 学習手順: 2023〜2024年学習 → 2025年内部検証で候補選定 → 2026年テストでOOS評価。展開版（2023〜2025年学習→2026年）と、ウォークフォワードOOF（2024年←2023年学習、2025年←2023〜2024年学習、2026年←2023〜2025年学習。2023年は学習外予測が作れないためOOFは2024〜2026年の5,191R）も併記。

## 柱1 外れレースでの「3着内馬 vs 4着以下馬」生特徴量比較（重みなし）
レース内AUC: 同じレース内で3着内馬が4着以下馬より高い値を持つ確率（0.5が無関係、0.5未満は値が低いほど3着内）。各特徴量について実値・レース内順位pct・レース内Zのうち分離力が最大の表現を採用。p値はプールしたMann-Whitney検定。

### 外れ全体（6,523R）上位15
{p1tab('p1_ranking_miss_all_within.csv')}

### 0頭絡み 上位15
{p1tab('p1_ranking_miss_0.csv')}

### 1頭絡み 上位15
{p1tab('p1_ranking_miss_1.csv')}

### 2頭絡み 上位15
{p1tab('p1_ranking_miss_2.csv')}

### 依頼された主要特徴量の実値・レース内AUC（区分別）
{p1req()}

読み取り:
- 外れ全体では近5走平均、前走着順、通算実績、騎手×馬3着内率、通算3着内率が上位で、trainと2026年で一貫。
- 相手平均実力の変化は中位で、相手弱化ほど3着内。今回相手平均実力は自分以外の平均なので、自分の弱さの裏返しを含む。
- 斤量は前走比減・レース内軽めがわずかに有利。前走公式馬体重は重い方がやや有利。休み明け日数・馬番はほぼ無関係。
- 2頭絡みでは成績系の分離が強く、0頭絡みでは逆転する。0頭絡み上位の no_prev は p値が大きく（train 0.21 / 2026年 0.52）有意ではない。

## 柱2 非線形交互作用（外れレース内の3着内率）
外れレースの平均3着内率: train {100*bt:.1f}% / 2026年 {100*be:.1f}%。バケットはtrain三分位（前走大敗は6着以下・中止の定義）。

### 前走大敗 × 相手変化
{p2tab('前走大敗','相手変化')}

### 前走成績 × 相手変化
{p2tab('前走成績','相手変化')}

### 斤量変化 × 年齢
{p2tab('斤量変化','年齢')}

### 斤量変化 × 休み
{p2tab('斤量変化','休み')}

### 騎手変化 × 斤量レース内
{p2tab('騎手変化','斤量レース内')}

### 前走成績 × 2〜5走前
{p2tab('前走成績','2-5走前')}

読み取り:
- 最も大きい組合せ効果は「前走良い × 相手弱化」。「前走良い × 相手強化」では3着内率が大きく落ち、前走好走でも相手が強くなると失速する。
- 「前走大敗 × 相手弱化」は「前走大敗 × 相手強化」より高いが、水準は外れ平均以下。
- 斤量増×間隔短は低く、騎手強化×レース内軽い斤量は高め。
- 加法期待からのずれは最大でも6〜7pt程度で、主効果（前走成績・相手変化）の組合せとして説明できる範囲。詳細は p2_interactions_miss_races.csv。

## 柱3 ゼロベース再学習モデルのOOS検証
候補: 線形（ロジスティック・Ridge）×特徴セット3種（実値 / 実値+レース内相対 / レース内相対のみ）×正則化3通り、非線形（HistGradientBoosting 分類 max_iter=100、RandomForest 分類・回帰 depth 6/10）。計34候補＋最良線形と最良非線形のアンサンブル。LightGBM/CatBoostは未導入のため未使用。実行時間の都合でHGB回帰とmax_iter=200は候補から外した（途中までの結果では2025年104〜111的中で上位に入らず）。

### 2025年内部検証での選定（上位12）
基準 2025年: 133的中・8.03%・87.10%。
{sel_tab()}

選定: ens_bestlin_bestnl（logit_rel_only_C0.01 と hgbclf_raw+rel_it100 のレース内順位平均）、2025年114的中。

### 3層合計
{m3('3層合計')}

※「2023〜2024年学習」の全期間・2023〜2024年、「展開版」の2025年以前は学習内（過学習を含む）。OOSとして読めるのは、2023〜2024年学習モデルの2025年・2026年・確認期間、展開版の2026年、ウォークフォワードOOFの各行。ウォークフォワードOOFの「2023〜2024年」は2024年のみ（1,788R）。

ウォークフォワードOOFの2024〜2026年（5,191R）比較: 現行 362的中・6.97%・96.59%・0頭絡み537R（k=0基準）、ゼロベース最良 337的中・6.49%・70.87%・0頭絡み435R。

### 3層別（現行 vs ゼロベース最良 vs 展開版）
{layer_tab()}

### 現行との差の95%CI（ブートストラップ2,000回）
{boot_tab()}

## 柱4 ゼロベース最良 vs 現行の差分解剖
{d4tab()}

- 2026年テスト（選定モデル）: 現行が外したレースのうち新たに当てたのは57R（0頭絡み2/176、1頭絡み19/760、2頭絡み36/673）に対し、現行が当てていた89Rを落とした。
- ゼロベースは0頭絡みを減らす（2026年 152 vs 176）が、的中も大きく減る。0頭絡みの救済はほぼできていない。

### permutation importance 上位15（2026年テスト、2023〜2024年学習）
非線形HGB（raw+rel）:
{imp_tab('hgbclf_raw+rel_it100')}

線形logit（rel_only）:
{imp_tab('logit_rel_only_C0.01')}

切り分け:
- ゼロベースモデルが頼っている上位は前走着順・通算実績・近5走で、現行線形モデルがすでに取れている情報。
- 現行に無い情報としては相手平均実力の変化（opp_diff）と前走時点の相手平均実力が中位に入るが、寄与は小さく、ゼロベース全体でも現行を超えられない。
- したがって今回の生特徴量セット（着順・斤量・騎手・相手変化・馬体重など）の中には、BOX的中を押し上げるほど強い未使用情報は見つからなかった。

## 判定
**現行維持**。ゼロベース再学習は2025年内部検証・2026年テスト・確認期間のいずれでも的中率・参考回収率が現行を下回る。本番反映なし。

## 保護モデル sha256
| ファイル | 開始前 | 終了後 | 期待値一致 |
|---|---|---|---|
| learned_model.json | e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893 | 同左 | 一致 |
| learned_model_y_signals_p9.json | 5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3 | 同左 | 一致 |
| learned_model_rain.json | 470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b | 同左 | 一致 |

## ファイル
- 本レポート: /home/workdir/banma-hyo/validations/zero_base_raw_features_20261228/report.md
- 柱1: p1_univariate_all.csv, p1_ranking_miss_all_within.csv, p1_ranking_miss_all_pooled.csv, p1_ranking_miss_0.csv, p1_ranking_miss_1.csv, p1_ranking_miss_2.csv
- 柱2: p2_interactions_long.csv, p2_interactions_miss_races.csv
- 柱3: p3_model_selection_2025.csv, p3_metrics_by_period_layer.csv, p3_bootstrap_vs_current.csv, pred_*.csv
- 柱4: p4_diff_vs_current.csv, p4_permutation_importance_2026.csv
- スクリプト: build_features.py, pillar12.py, pillar2.py, pillar3_fast.py, pillar34_eval.py, make_report.py
"""
open('report.md','w').write(rep)
print(len(rep))
