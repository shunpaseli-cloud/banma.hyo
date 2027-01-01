#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, hashlib, os, datetime
OUT='/home/workdir/banma-hyo/validations/age4flat_3hyp_oneshot_20270101'; PR=OUT+'/preregistered.json'
if os.path.exists(PR): raise SystemExit('exists')
sha=lambda p: hashlib.sha256(open(p,'rb').read()).hexdigest()
pr=dict(
 created_jst=datetime.datetime.now().strftime('%Y-%m-%d %H:%M JST'),
 rule='仮説は3つに固定。評価（2024-01-01〜2026-12-21）は1回だけ。評価後に案・設定を追加・変更しない。',
 disclosure='2024〜2026年は、これまでの検証（前回の≥4歳平場専用特徴量の検証を含む）で何度も見た期間。H1は前回の評価結果を見たうえで設計した改良版なので、2024〜2026年はH1にとって完全な未見期間ではない。',
 inputs=dict(features_builder=sha(OUT+'/scripts/build_features_3hyp_v2.py'), features_pkl=sha(OUT+'/features_3hyp_v2.pkl'), lib=sha(OUT+'/scripts/lib3.py'),
   old_features='age4flat_specific_features_20270101/_features_age4flat.pkl（H1の2023年以降、読み取りのみ）'),
 base=dict(main='H_prev_all3（保存スコア）。2024〜2026年 5,191R・362的中・96.59%、≥4歳平場 2,184R・192的中・77.44%',
   morning='leak_check_20270101 の (b)（朝のv2予測S1、無い日は(a)）349的中・86.76%。≥4歳平場のBOXは基準と同じなので、仮説の≥4歳平場の変更を (b) の≤3歳・重賞と合わせて並べる'),
 common=dict(apply='≥4歳平場のレースだけ、ZB（基準スコアのレース内z）に delta を足して三連単3頭BOX（age4_pl、メムロ強制は基準どおり）を作り直す。他の層は基準のまま。見送り・フィルタなし',
   model='Plackett-Luce（上位3着）で ZB係数 a と特徴量の重み w を同時推定、L2罰則。delta=λ·(X·w)/a。特徴量はレース内z化、欠損は0（レース平均）',
   parts='both=そのまま、plus=max(delta,0)（加点のみ）、minus=min(delta,0)（減点のみ）',
   selection='選択は2023年だけ: 2023年1〜6月の≥4歳平場で学習、2023年7〜12月の top3 PL 平均対数尤度で L2 と λ を選ぶ（a0 は2023年1〜6月のZBのみの係数、効用 a0·(ZB+delta)）',
   schemes=dict(expanding='評価年Yの重みを 2023-01-01〜Y-1年末の≥4歳平場で再学習', rolling_1y='評価年Yの重みを Y-1年の1年分で再学習（2024年は両方式同一）')),
 hypotheses=dict(
  H1=dict(name='来ない馬を下げる減点の強化', features='前回の14特徴（class_up, class_drop, class_width, same_class_margin, sled_rel, sled_diff, layoff, tataki2, moist_apt, fin_std, prev_bw_change, age5, age6p, depth）',
     primary='H2M（lam=1.0・scale=0.5 固定、前回と同じ）＋ λ·ALL_minus', L2=100, L2_note='前回の2023年選択値を固定', lambda_grid=[1.0,1.5,2.0],
     lambda_selection='2023年7〜12月の尤度 a0·(ZB + H2M(select2023) + λ·min(X·w/a,0)) が最大の λ',
     parts=dict(minus_only='λ·ALL_minus のみ（H2Mなし）', H2M_only='H2M のみ', plus_ref='同じ重みの ALL_plus（λ同じ、加点のみの参照）', prev_ref='λ=1.0 の H2M+ALL_minus（前回の再現、参照）')),
  H2=dict(name='≥4歳平場専用の斤量特徴', features=dict(s_diff1='今回斤量−前走斤量', s_vs_avg3='今回斤量−近3走平均斤量', s_trend3='近3回の斤量変化（前々々走→…→今回）の符号の和（増=+1、減=−1）', s_upstreak='今回まで連続して斤量が増えた回数', s_per_prevbw='今回斤量÷前走の公式馬体重', s_over_top3max='今回斤量−近10走で3着内に来たときの最大斤量'),
     primary='λ·both', L2_grid=[1,10,100], lambda_grid=[0.5,1.0], parts=['plus','minus']),
  H3=dict(name='人気薄（モデル順位4〜7位）の配当構造', features=dict(p_class_drop='前走より下のクラス（降級）', p_class_gap='今回クラス−前走クラス（＋＝降級幅）', p_fin_std5='近5走の着順率のばらつき', p_best_fp5='近5走の最高着順率（符号反転）', p_sc_best_margin='近10走のうち今回と同じクラスでの最小着差（秒、符号反転）', p_sc_top3rate='近10走の同クラスでの3着内率（(k+0.9)/(n+3) で縮約）'),
     apply_mask='特徴量は ZB のレース内順位が4〜7位の馬だけ値を持ち、他の馬は0。学習も同じ形', primary='λ·both', L2_grid=[1,10,100], lambda_grid=[0.5,1.0], parts=['plus','minus'])),
 evaluation=dict(period='2024-01-01〜2026-12-21、1回だけ', metrics='的中数・的中率・回収率(600円/R、三連単3頭BOX)・0頭絡み・上位3レース除外回収率・開催日ブートストラップ95%区間（2000回、seed 20270101）・最小検出差（ブートストラップSE×2.8）',
   slices='全体・3層・水分帯（prerace_moist: 乾<1.8・雨1.8-2.9・重≥3.0）・年・≥4歳平場×水分帯・≥4歳平場×年・仮説・片側パーツ'),
 judgement=dict(honmei='主案が拡大型・移動窓の両方で、全体の的中数≥362 かつ 回収率≥96.59%', roi_only='両方式で回収率≥96.59% だが、的中数が362未満の方式がある', one_scheme='片方の方式だけ両方基準以上（本命にしない）', morning='(b)基準（349・86.76%）でも同じ判定を併記'),
 auxiliary_2019_2022=dict(what='v4e 再現スコア（moisture_backfill_2019_2022_lambda2/horse_scores_2019_2026_v4e.csv）の≥4歳平場で、固定設定を1回だけ当てる補助確認',
   setting='L2・λ・パーツは選択済みの値。重みは2023年1年分の≥4歳平場で1回学習（H1は a_* の近似14特徴で学習・H2Mは2019〜2022年に無いので減点のみ、H2は s_*、H3は p_*）',
   base='v4e の保存BOX（in_box と一致）', note='2019年は走歴が2019年からしかないので特徴量が薄い。前回の14特徴は2019〜2022年用に a_* として近似で作り直したもの'),
 prohibited='レースの見送り・フィルタ、オッズ、人気、発走後の情報、当日の馬体重、同じ日の前のレースの公式水分、騎手×馬、厩舎×騎手',
 known_gaps='2026年11月中旬以降は clean json が無く、走歴は horse_dataset で補ったが、そのレースのクラス・着差・馬体重は無い（H3のクラス系・着差系特徴はその期間0）')
s=json.dumps(pr,ensure_ascii=False,indent=1)
open(PR,'x').write(s)
open(OUT+'/preregistered.sha256','x').write(hashlib.sha256(s.encode()).hexdigest()+'  preregistered.json  '+pr['created_jst']+'\n')
print(open(OUT+'/preregistered.sha256').read())
