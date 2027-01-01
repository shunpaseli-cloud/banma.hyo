"use strict";
(async () => {
    const { shell, read, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const S = O + "/h2_lam1_shadow";
    const mk = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""frozen_rule_2019_2023.json（読むだけ）の H2減点 lam1・強さ0.5 の係数を、Grok Bot 版 frozen_rule.json と同じ形に写して frozen_rule_lam1.json を作る（1回だけ。既にあれば止まる）。"""
import json, os, hashlib
H=os.path.dirname(os.path.abspath(__file__)); SRC=os.path.join(os.path.dirname(H),'frozen_rule_2019_2023.json'); P=os.path.join(H,'frozen_rule_lam1.json')
if os.path.exists(P): raise SystemExit('frozen_rule_lam1.json は既にある')
r=json.load(open(SRC)); c=r['chosen']['main_2020_2023|R3_H2減点']
assert c['lam']==1.0 and c['strength']==0.5
cols=['zb','h19_starts','h19_top3_rate','h19_best_time','h19_top3_rate_miss','h19_best_time_miss']   # common_ef.h2_design の列順
out=dict(name='H2 減点のみ lam1・強さ0.5（2020〜2023年で選択・学習）',frozen_at=r['saved_at_jst'],source_rule=SRC,source_rule_sha256=hashlib.sha256(open(SRC,'rb').read()).hexdigest(),
  train_range='2020年1月1日〜2023年12月31日の全レース（2020〜2022年は再現スコア C_horse_scores_v4、2023年は既存 H_prev_all3）。評価期間（2024年1月1日〜）より前',
  h2_history_rule='学習時のH2は「発走日より前 かつ 2022年1月1日より前」の走歴（2023年以降は2019〜2021年の全走歴と同じ）',
  lam=c['lam'],strength=c['strength'],delta_sd_2023=c['delta_sd'],delta_sd_note='キー名は Grok Bot 版と同じにしたが、値は2020〜2023年の学習行の delta の標準偏差',
  features=cols[1:],feature_transform='Grok Bot 版と同じ（レース内z、pandas std ddof=1、欠損は0＋欠損フラグ。zb はスコアのレース内z、numpy std ddof=0）',
  formula='delta = pred([zb,X]) - pred([zb,0])、adj = zb + min(delta/delta_sd_2023*strength, 0)',
  models={L:dict(x_mean=m[0],x_sd=m[1],coef=m[2],cols=cols) for L,m in c['models'].items()},selection_metrics_2020_2023=c['metrics_sel_all'])
json.dump(out,open(P,'w'),ensure_ascii=False,indent=1); print('written',P,{L:len(m['coef']) for L,m in out['models'].items()})
`;
    await writeFile({ path: S + "/make_rule.py", contents: mk });
    let src = (await read({ path: "/home/workdir/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/shadow_rule.py", limit: 1000 })).content;
    src = src.replace(/^"""H2 減点のみ 固定ルール（frozen_rule.json: lam=100、2023年で学習した係数）の影の記録用判定スクリプト。/m, '"""H2 減点のみ lam1・強さ0.5（frozen_rule_lam1.json: 2020〜2023年で学習した係数）の影の記録用判定スクリプト。\n元: validations/h2_penalty_frozen_20270101_grokbot/shadow_rule.py（Grok Bot 版）。入出力（引数・入力・出力の列と形式）は同じで、係数ファイルと lam だけが違う。');
    src = src.replace("RULE=os.path.join(HERE,'frozen_rule.json')", "RULE=os.path.join(HERE,'frozen_rule_lam1.json')");
    src = src.replace("rule=json.load(open(RULE)); assert rule['lam']==100.0", "rule=json.load(open(RULE)); assert rule['lam']==1.0");
    src = src.replace("kind='h2_penalty_only_shadow'", "kind='h2_penalty_only_shadow_lam1'");
    src = src.replace("choices=[0.5,0.25,0.0],help='強さ。0.5=固定ルール（既定）、0.25=事後参考の別シャドー、0=本番再現の確認用'", "choices=[0.5,0.25,0.0],help='強さ。0.5=固定ルール（既定）、0.25=参考、0=本番再現の確認用'");
    src = src.replace("ap=argparse.ArgumentParser(description='H2 減点のみ 固定ルールの影の記録（本番には組み込まない）')", "ap=argparse.ArgumentParser(description='H2 減点のみ lam1 固定ルールの影の記録（本番には組み込まない）')");
    await writeFile({ path: S + "/shadow_rule.py", contents: src });
    const r = await shell({ command: `cd ${S} && PYTHONDONTWRITEBYTECODE=1 python3 make_rule.py && diff /home/workdir/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/shadow_rule.py shadow_rule.py | head -40; for d in 2026-12-28 2026-12-29 2026-12-30 2027-01-02; do for s in 0.5 0; do PYTHONDONTWRITEBYTECODE=1 python3 shadow_rule.py $d --strength $s; echo "exit=$?"; done; done; ls /home/workdir/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/shadow_out/*`, block_until_ms: 600000 });
    console.log(r.stdout.slice(-6000), r.stderr.slice(-2000));
})().catch(e => { console.error("CELLERR", e && e.message); });
