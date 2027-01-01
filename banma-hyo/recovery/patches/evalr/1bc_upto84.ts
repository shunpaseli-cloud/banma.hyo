import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo && cat behavior_norms.md && echo ---- && ls -la validations/past_logs_salvage_audit_20261228/ && echo ---- && ls validations/ && echo ---- && ls -la validations/forward_check_b1_h2h_20270101 2>&1; find . -name 'learned_model*.json' -not -path '*/node_modules/*' | head -50; date", description: "Inspect audit dir and norms"});
console.log(r.stdout, r.stderr);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/past_logs_salvage_audit_20261228 && cat report.md && echo ===== && cat reaggr_salvage.py && echo ==== && cat run_reaggr_final.log", description: "Read audit report and script"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo && ls; find / -name learned_model.json -not -path '*/node_modules/*' 2>/dev/null | xargs sha256sum 2>/dev/null | grep e657cd39 ; echo; find / -name 'learned_model*.json' -not -path '*/node_modules/*' 2>/dev/null | xargs sha256sum 2>/dev/null | grep -E 'e657cd39|5194e13b|470165d1'", description: "Locate protected model files"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo && sha256sum frontend/src/data/learned_model.json frontend/src/data/learned_model_y_signals_p9.json frontend/src/data/learned_model_rain.json; ls frontend/src/data | head; cd validations/past_logs_salvage_audit_20261228 && cat reaggr_salvage.py", description: "Hash protected files and read script"});
console.log(r.stdout);
;
import { read } from "bot/box";
const r = await read({path: "/home/workdir/banma-hyo/validations/past_logs_salvage_audit_20261228/report.md"});
console.log(r.content.slice(3000));
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/past_logs_salvage_audit_20261228 && grep -n \"組み合わせ\\|combo_rank_margin\\|B1\\|ramp_off\" report.md | head -60; echo ====; head -3 partial_adoption_hybrids.csv; echo; head -3 candidate_index.csv; grep -n \"B1\\|combo_rank_margin\\|ramp_off_m01.8_m12.2\" candidate_index.csv | head -40; ls ../h2h_feature_trial_20261228 ../moisture_planC_deep_dive_20261228 ../continuous_moisture_feature_20261228 ../adjusted_time_salvage_20261228", description: "Find candidate names and combination details"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo && sha256sum frontend/src/data/learned_model.json frontend/src/data/learned_model_y_signals_p9.json frontend/src/data/learned_model_rain.json 2>&1; head -3 validations/adjusted_time_salvage_20261228/baseline_race_outcomes.csv; wc -l validations/adjusted_time_salvage_20261228/baseline_race_outcomes.csv", description: "Protected hashes and baseline columns"});
console.log(r.stdout);
;
import { read } from "bot/box";
const r = await read({path: "/home/workdir/banma-hyo/validations/past_logs_salvage_audit_20261228/report.md", offset: 55, limit: 90});
console.log(r.content);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo && find frontend -maxdepth 3 -name 'learned_model*.json' | head; cat validations/past_logs_salvage_audit_20261228/protected_before.sha256 | grep -E 'banma-hyo/frontend' | head; ls validations/h2h_feature_trial_20261228/; python3 -c \"\nimport pickle\nhc=pickle.load(open('validations/h2h_feature_trial_20261228/_eval_cache.pkl','rb'))\nprint(len(hc)); ks=list(hc.keys()); print(ks[:5]); \nimport collections\nprint(collections.Counter(k[0] for k in ks)); print(collections.Counter(k[2] for k in ks))\nd=hc[ks[0]]; print(d.columns.tolist()); print(d.head(3))\n\"", description: "Inspect h2h cache keys"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/h2h_feature_trial_20261228 && python3 -c \"\nimport pickle,collections\nhc=pickle.load(open('_eval_cache.pkl','rb'))\nks=[k for k in hc if '層' in str(k) or 'layer' in str(k).lower() or isinstance(k[1],(tuple,dict,str))]\nprint(len(ks)); print(ks[:40])\nprint([k for k in hc if k[0]=='combo_rank_margin'])\n\"; grep -n \"層別\" report.md | head -20; head -5 salvage_breakdown_layer_mband_half.csv; grep -n \"層別\" salvage_reaggr.py | head -20", description: "Find layer-weighted h2h candidate"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo && cat validations/h2h_feature_trial_20261228/protected_before.json | head -20; find . -path ./frontend -prune -o -name learned_model.json -print | head -3; ls frontend | head", description: "Find protected model paths"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo && ls -la --time-style=+%m-%d_%H:%M validations/ | tail -8; rg -l \"B1 ＋ 対戦歴|B1＋対戦歴|combo_rank_margin\" --glob '*.py' . 2>/dev/null | head; ls /tmp | grep -i -E \"salv|combo|audit\" | head", description: "Look for combination script"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations && python3 - <<'EOF'\nimport pandas as pd\nidx=pd.read_csv('past_logs_salvage_audit_20261228/candidate_index.csv',encoding='utf-8-sig')\nfor s in ['continuous_moisture_feature_20261228','moisture_planC_deep_dive_20261228']:\n    print(s); print(idx[idx.source==s][['cand','box_changed','hits_all']].to_string())\nh=idx[idx.source=='h2h_feature_trial_20261228']\nprint(h[h.cand.str.contains('0.2') & h.cand.str.contains('0.1')].to_string())\nfor f in ['continuous_moisture_feature_20261228/race_boxes_by_candidate.csv','moisture_planC_deep_dive_20261228/race_boxes_by_candidate.csv']:\n    d=pd.read_csv(f,encoding='utf-8-sig',nrows=2); print(f, d.columns.tolist()[:12], len(d.columns))\nEOF\nls /tmp/audit_build_check | head", description: "List B1 and plan C variants"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations && python3 - <<'EOF'\nimport pandas as pd, pickle\nidx=pd.read_csv('past_logs_salvage_audit_20261228/candidate_index.csv',encoding='utf-8-sig')\nh=idx[idx.source=='h2h_feature_trial_20261228']\nprint(h.box_changed.isna().sum(), len(h))\nprint(h[h.cand.str.contains('combo_rank_margin') & h.cand.str.contains('≤3歳', regex=False)][['cand','box_changed','hits_all']].to_string())\nhc=pickle.load(open('h2h_feature_trial_20261228/_eval_cache.pkl','rb'))\nk=('combo_rank_margin', (('≤3歳', 0.2), ('≥4歳平場', 0.1), ('重賞', 0.0)), None)\nd=hc[k]; print(d.columns.tolist(), d.box.head().tolist(), d.box.isna().sum())\nEOF", description: "Check h2h box availability"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "mkdir -p /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && cd /home/workdir/banma-hyo/validations && python3 - <<'EOF'\nimport pandas as pd, pickle, numpy as np\nV='.'\nbase=pd.read_csv('adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')\ndef nb(s):\n    return tuple(sorted(int(x) for x in str(s).replace(',','-').split('-')))\nbb=[nb(x) for x in base.box]\nb1=pd.read_csv('continuous_moisture_feature_20261228/race_boxes_by_candidate.csv',encoding='utf-8-sig')\nprint((b1.rid.values==base.rid.values).all())\nB1=[nb(x) for x in b1['box__B1_band4_features']]\nhc=pickle.load(open('h2h_feature_trial_20261228/_eval_cache.pkl','rb'))\nk=('combo_rank_margin', (('≤3歳', 0.2), ('≥4歳平場', 0.1), ('重賞', 0.0)), None)\nd=hc[k]\nif (d.rid.values!=base.rid.values).any(): d=d.set_index('rid').loc[base.rid].reset_index()\nH=[nb(x) for x in d.box]\nprint(base.band.value_counts(dropna=False))\ndry=(base.band=='乾<1.8').values; rain=(base.band=='雨1.8-2.9').values\nc=pd.read_csv('moisture_planC_deep_dive_20261228/race_boxes_by_candidate.csv',encoding='utf-8-sig')\nprint((c.rid.values==base.rid.values).all(), 'box__ramp_off_m01.8_m12.2' in c.columns)\nC=[nb(x) for x in c['box__ramp_off_m01.8_m12.2']]\nb1ch=np.array([a!=b for a,b in zip(B1,bb)]); hch=np.array([a!=b for a,b in zip(H,bb)])\nprint('b1 changed',b1ch.sum(),'h2h changed',hch.sum(),'h2h dry changed',(hch&dry).sum(),'overlap',(b1ch&hch&dry).sum())\nprint('overlap boxes equal', sum(1 for i in range(len(bb)) if b1ch[i] and hch[i] and dry[i] and B1[i]==H[i]))\nprint(base.layer[b1ch].value_counts())\nEOF", description: "Check combination overlap"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations && head -2 one_hit_vs_zero_hit_20261228/race_level_h_prev_all3.csv | cut -c1-400 && python3 - <<'EOF'\nimport pandas as pd, pickle, numpy as np, ast\nbase=pd.read_csv('adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')\nrl=pd.read_csv('one_hit_vs_zero_hit_20261228/race_level_h_prev_all3.csv',encoding='utf-8-sig')\nprint((base.rid.values==rl.rid.values).all(), rl.columns.tolist())\nPAYS=[ast.literal_eval(s) for s in rl.pays]\nTOP3=[set(int(x) for x in str(s).split('-')) for s in rl.placed]\nDEAD=[len(p)>=2 for p in PAYS]\ndef ev(bx,i):\n    bs=set(bx); hit=0; pay=0.0\n    for combo,amt in PAYS[i]:\n        if set(combo)==bs: hit=1; pay+=amt\n    k=len(bs&TOP3[i]); zero=int(k==0) if not (DEAD[i] and hit==0) else 0\n    return hit,pay,zero\ndef nb(s): return tuple(sorted(int(x) for x in str(s).replace(',','-').split('-')))\nbb=[nb(x) for x in base.box]\nb1=pd.read_csv('continuous_moisture_feature_20261228/race_boxes_by_candidate.csv',encoding='utf-8-sig')\nB1=[nb(x) for x in b1['box__B1_band4_features']]\nhc=pickle.load(open('h2h_feature_trial_20261228/_eval_cache.pkl','rb'))\nd=hc[('combo_rank_margin', (('≤3歳', 0.2), ('≥4歳平場', 0.1), ('重賞', 0.0)), None)]\nif (d.rid.values!=base.rid.values).any(): d=d.set_index('rid').loc[base.rid].reset_index()\nH=[nb(x) for x in d.box]\nc=pd.read_csv('moisture_planC_deep_dive_20261228/race_boxes_by_candidate.csv',encoding='utf-8-sig')\nC=[nb(x) for x in c['box__ramp_off_m01.8_m12.2']]\ndry=(base.band=='乾<1.8').values; rain=(base.band=='雨1.8-2.9').values\ndef summ(boxes,label):\n    r=np.array([ev(b,i) for i,b in enumerate(boxes)])\n    yr=base.year.values\n    print(label, r[:,0].sum(), round(r[:,1].sum()/(600*len(r))*100,2), r[:,2].sum(), [r[yr==y,0].sum() for y in [2023,2024,2025,2026]], 'roi24', round(r[yr==2024,1].sum()/(600*(yr==2024).sum())*100,2))\nsumm(bb,'base')\nsumm(B1,'B1')\n# h2h dry\nsumm([H[i] if dry[i] else bb[i] for i in range(len(bb))],'h2h dry')\nsumm([C[i] if rain[i] else bb[i] for i in range(len(bb))],'C rain')\n# combo priorities\nfor pr in ['h2h','b1']:\n  for cc in [False,True]:\n    out=[]\n    for i in range(len(bb)):\n        b=B1[i]\n        if dry[i]:\n            if pr=='h2h': b=H[i]\n            else: b = B1[i] if B1[i]!=bb[i] else H[i]\n        if cc and rain[i]:\n            b = C[i] if not (B1[i]!=bb[i]) or True else b\n            # C overrides rain; B1 may also change rain\n        out.append(b)\n    summ(out, f'AB pr={pr} C={cc}')\nEOF", description: "Reproduce fixed combinations"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations && python3 - <<'EOF'\nimport pandas as pd\nidx=pd.read_csv('past_logs_salvage_audit_20261228/candidate_index.csv',encoding='utf-8-sig')\nc=idx[idx.source=='moisture_planC_deep_dive_20261228']\nimport re\nprint(c.cand.str.replace(r'[\\d.]+','',regex=True).value_counts().to_string())\nbase=pd.read_csv('adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')\nprint(base.date.min(), base.date.max())\nm=base.date.str[5:7].astype(int)\nbase['half']=base.year.astype(str)+'H'+((m>6)+1).astype(str)\nprint(base.groupby('half').agg(n=('rid','size'),mn=('date','min'),mx=('date','max'),hits=('hit','sum')))\nprint(base.groupby(['band']).moisture.agg(['min','max']))\nEOF\nsha256sum pipeline_deploy_20261228/repo/frontend/src/data/learned_model.json pipeline_deploy_20261228/repo/frontend/src/data/learned_model_y_signals_p9.json pipeline_deploy_20261228/repo/frontend/src/data/learned_model_rain.json", description: "Half-year counts and plan C families"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations && rg -n \"band\" adjusted_time_salvage_20261228/run_salvage.py | head -20; rg -n \"moisture_official|band\" continuous_moisture_feature_20261228/report.md | head -10; python3 -c \"\nimport pandas as pd\nb=pd.read_csv('adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')\nr=pd.read_csv('one_hit_vs_zero_hit_20261228/race_level_h_prev_all3.csv',encoding='utf-8-sig')\nprint((b.moisture.fillna(-1).values==r.moisture.fillna(-1).values).mean())\nprint(r[['moisture','yhat_prevday']].describe())\n\"", description: "Check moisture band definition"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations && sed -n 60,75p adjusted_time_salvage_20261228/run_salvage.py; rg -n \"公式水分|前日|発走前\" moisture_planC_deep_dive_20261228/report.md | head -12; rg -n \"ramp_off\" moisture_planC_deep_dive_20261228/report.md | head -5", description: "Check whether band uses official moisture"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations && rg -n \"水分\" moisture_planC_deep_dive_20261228/report.md | head -15; rg -n \"meta *=|band\" adjusted_time_salvage_20261228/run_salvage.py | head -8; rg -ln \"band\" adjusted_time_salvage_20261228/*.py", description: "Moisture source notes"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && P=../pipeline_deploy_20261228/repo/frontend/src/data && sha256sum $P/learned_model.json $P/learned_model_y_signals_p9.json $P/learned_model_rain.json > protected_before.sha256 && cat protected_before.sha256 && cd .. && find . -type f -not -path './forward_check_b1_h2h_20270101/*' -printf '%p\\t%s\\t%T@\\n' | sort > forward_check_b1_h2h_20270101/existing_files_before.tsv && wc -l forward_check_b1_h2h_20270101/existing_files_before.tsv", description: "Record protected hashes and file inventory"});
console.log(r.stdout);
;
import { writeFile } from "bot/box";
const spec = `# 前向き検証の事前固定ルール（forward_check_b1_h2h_20270101）

固定日時: 2027年1月1日、テスト半期の結果を一切見る前に固定。

## 分割
- 半年刻みの拡張窓。テスト半期 = 2024年前半 / 2024年後半 / 2025年前半 / 2025年後半 / 2026年前半 / 2026年後半（12月21日まで）。
- 各テスト半期の選択には、その半期より前の全レース（2023年1月2日から）だけを使う。

## 候補空間
- A枠（B1系）: continuous_moisture_feature_20261228 の保存候補（基準 A_H_prev_all3 を除く14変種）× 差し替え範囲16通り（全体・3層・3水分帯・3層×3水分帯）、＋「使わない」。
- B枠（対戦歴系）: h2h_feature_trial_20261228 の保存候補307設定（特徴4種 × 重み × ゲート、層別重みを含む）× 差し替え範囲16通り、＋「使わない」。
- 組み合わせ: A枠のBOXを先に置き、B枠の差し替え範囲ではB枠のBOXで上書きする（12月28日の「B1＋対戦歴乾」と同じ優先順位。再現確認済み）。
- C枠（参考）: 前向きABで選ばれた構成の上に、moisture_planC_deep_dive_20261228 の保存候補（基準系を除く）× 差し替え範囲16通りを上書きで足すかを選ぶ。
- 水分帯は12月28日監査と同じ baseline_race_outcomes.csv の band（公式当日測定水分。乾<1.8 / 雨1.8〜2.9 / 重≥3.0 / 不明35R）。

## 選択ルール（主ルール R1）
前期間で「的中数 ≥ 基準」かつ「回収率 ≥ 基準」の構成のうち、的中増が最大のものを選ぶ。
同点なら 回収率が高い方 → 0頭絡みが少ない方 → 構成要素が少ない方 → 名前順。
条件を満たす構成がなければ基準のまま。

## 補助ルール（事前に併記、主判定には使わない）
- R2: 前期間で的中数 ≥ 基準 の構成のうち、回収率が最大のもの（同点は的中数 → 0頭絡み少 → 単純さ → 名前順）。なければ基準。
- R3: 前期間の基準比 的中差（レースあたり）と回収率差（pt/100）の和が最大のもの。和が0以下なら基準。

## 勝敗の定義
- 的中数で 勝（>基準）・分（=基準）・負（<基準）。回収率についても別に勝分負を数える。
`;
await writeFile({path: "/home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101/preregistered_rule.md", contents: spec});
console.log("ok");
;
import { writeFile } from "bot/box";
const code = String.raw`#!/usr/bin/env python3
"""B1＋乾馬場対戦歴の前向き検証（保存済みBOXの再集計のみ・学習/再推論なし）。
既存ファイルは読み取りのみ。出力は forward_check_b1_h2h_20270101/ のみ（既存名は上書きしない）。"""
import os, ast, pickle, json
import numpy as np, pandas as pd

V = '/home/workdir/banma-hyo/validations'
OUT = os.path.join(V, 'forward_check_b1_h2h_20270101')

def opath(name):
    p = os.path.join(OUT, name)
    if os.path.exists(p):
        i = 2
        while os.path.exists(os.path.join(OUT, f'run{i}_{name}')):
            i += 1
        p = os.path.join(OUT, f'run{i}_{name}')
    return p

base = pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv', encoding='utf-8-sig')
rl = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/race_level_h_prev_all3.csv', encoding='utf-8-sig')
assert (base.rid.values == rl.rid.values).all()
base['year'] = base.date.str[:4].astype(int)
mon = base.date.str[5:7].astype(int)
base['half'] = base.year.astype(str) + 'H' + ((mon > 6) + 1).astype(str)
PAYS = [ast.literal_eval(s) for s in rl.pays]
TOP3 = [set(int(x) for x in str(s).split('-')) for s in rl.placed]
DEAD = [len(p) >= 2 for p in PAYS]
N = len(base)

def norm_box(b):
    s = str(b).strip()
    return tuple(sorted(int(x) for x in s.replace(',', '-').split('-') if x != ''))

def eval_box(bx, i):
    bs = set(bx); hit, pay = 0, 0.0
    for combo, amt in PAYS[i]:
        if set(combo) == bs:
            hit = 1; pay += amt
    k = len(bs & TOP3[i])
    zero = int(k == 0) if not (DEAD[i] and hit == 0) else 0
    return hit, pay, zero

BB = [norm_box(x) for x in base.box]
BOXEVAL = {}
def box_outcomes(boxes):
    h = np.zeros(N); p = np.zeros(N); z = np.zeros(N)
    for i, bx in enumerate(boxes):
        key = (i, bx)
        if key not in BOXEVAL:
            BOXEVAL[key] = eval_box(bx, i)
        h[i], p[i], z[i] = BOXEVAL[key]
    return h, p, z

BH, BP, BZ = box_outcomes(BB)
assert (BH == base.hit.values).all() and np.allclose(BP, base.pay.values) and (BZ == base.zero.values).all()

layer = base.layer.values; band = base.band.values; half = base.half.values
LAYERS = ['≤3歳', '≥4歳平場', '重賞']
BANDS = ['乾<1.8', '雨1.8-2.9', '重≥3.0']
PARTS = [('全体', np.ones(N, bool))] + [('層:' + L, layer == L) for L in LAYERS] + [('水分帯:' + b, band == b) for b in BANDS] + \
        [(f'{L}|{b}', (layer == L) & (band == b)) for L in LAYERS for b in BANDS]
PN = [p[0] for p in PARTS]; PM = [p[1] for p in PARTS]

# ---------- 候補BOXの読み込み ----------
def load_wide(path, exclude_prefix):
    d = pd.read_csv(path, encoding='utf-8-sig')
    assert (d.rid.values == base.rid.values).all()
    out = {}
    for c in sorted(set(c.split('__', 1)[1] for c in d.columns if c.startswith('box__'))):
        if any(c.startswith(x) for x in exclude_prefix):
            continue
        out[c] = [norm_box(x) for x in d[f'box__{c}']]
    return out

A_BOX = load_wide(f'{V}/continuous_moisture_feature_20261228/race_boxes_by_candidate.csv', ['A_H_prev_all3'])
C_BOX = load_wide(f'{V}/moisture_planC_deep_dive_20261228/race_boxes_by_candidate.csv', ['baseline_H_prev_all3'])
hc = pickle.load(open(f'{V}/h2h_feature_trial_20261228/_eval_cache.pkl', 'rb'))
B_BOX = {}
for key, d in hc.items():
    feat, w, gate = key
    if (d.rid.values != base.rid.values).any():
        d = d.set_index('rid').loc[base.rid].reset_index()
    B_BOX[f'{feat}|w={w}|gate={gate or "none"}'] = [norm_box(x) for x in d.box]
print('A variants', len(A_BOX), 'B variants', len(B_BOX), 'C variants', len(C_BOX))

def changed(boxes):
    return np.array([a != b for a, b in zip(boxes, BB)])

# ---------- 構成の生成 ----------
# 構成 = dict(a=(name,part) or None, b=..., c=...) ; 優先順位 A → B で上書き → C で上書き
def build(cfg, src):
    boxes = list(BB)
    for slot in ['a', 'b', 'c']:
        if cfg.get(slot) is None:
            continue
        name, part = cfg[slot]
        m = PM[PN.index(part)]
        bx = src[slot][name]
        for i in np.where(m)[0]:
            boxes[i] = bx[i]
    return boxes

SRC = dict(a=A_BOX, b=B_BOX, c=C_BOX)

def outcomes_cfg(cfg):
    return box_outcomes(build(cfg, SRC))

# ---------- 12月28日の固定構成の再現 ----------
A_FIX = dict(a=('B1_band4_features', '全体'))
BKEY = "combo_rank_margin|w=(('≤3歳', 0.2), ('≥4歳平場', 0.1), ('重賞', 0.0))|gate=none"
assert BKEY in B_BOX, BKEY
B_FIX = dict(b=(BKEY, '水分帯:乾<1.8'))
AB_FIX = dict(a=('B1_band4_features', '全体'), b=(BKEY, '水分帯:乾<1.8'))
ABC_FIX = dict(a=('B1_band4_features', '全体'), b=(BKEY, '水分帯:乾<1.8'), c=('ramp_off_m01.8_m12.2', '水分帯:雨1.8-2.9'))
FIXED = {'基準': {}, 'A: B1全体': A_FIX, 'B: 対戦歴 乾のみ': B_FIX, 'A+B': AB_FIX, 'A+B+C': ABC_FIX}
FO = {k: outcomes_cfg(v) for k, v in FIXED.items()}
repro = {k: (int(v[0].sum()), round(v[1].sum() / (600 * N) * 100, 2), int(v[2].sum())) for k, v in FO.items()}
print('reproduction', repro)
assert repro['基準'] == (456, 89.21, 691)
assert repro['A: B1全体'] == (471, 91.82, 686)
assert repro['B: 対戦歴 乾のみ'] == (473, 91.18, 663)
assert repro['A+B'] == (480, 93.36, 655)
assert repro['A+B+C'] == (484, 93.84, 656)

# ---------- 前向き選択 ----------
HALVES = ['2024H1', '2024H2', '2025H1', '2025H2', '2026H1', '2026H2']
order = ['2023H1', '2023H2'] + HALVES

def slot_options(slot, boxes_dict):
    """各選択肢の (ラベル, 差し替え後の hit/pay/zero, 差し替え範囲index, 候補index)"""
    opts = []
    names = sorted(boxes_dict)
    cache = {n: box_outcomes(boxes_dict[n]) for n in names}
    for n in names:
        h, p, z = cache[n]
        for pi, (pn, pm) in enumerate(PARTS):
            if not (changed(boxes_dict[n]) & pm).any():
                continue
            opts.append(dict(name=n, part=pn, pi=pi, h=np.where(pm, h, BH), p=np.where(pm, p, BP), z=np.where(pm, z, BZ)))
    return opts

AO = slot_options('a', A_BOX)
BO = slot_options('b', B_BOX)
CO = slot_options('c', C_BOX)
print('options A', len(AO), 'B', len(BO), 'C', len(CO))

def select(cands, mask, rule):
    """cands: list of dict(h,p,z,label,k). 前期間 mask で選ぶ。"""
    n = mask.sum()
    bh = BH[mask].sum(); bp = BP[mask].sum()
    best = None
    for c in cands:
        h = c['h'][mask].sum(); p = c['p'][mask].sum(); z = c['z'][mask].sum()
        dh = h - bh; dp = p - bp
        if rule == 'R1':
            ok = dh >= 0 and dp >= -1e-9 and not (dh == 0 and abs(dp) < 1e-9)
            key = (dh, dp, -z, -c['k'])
        elif rule == 'R2':
            ok = dh >= 0 and not (dh == 0 and abs(dp) < 1e-9)
            key = (dp, dh, -z, -c['k'])
        elif rule == 'R3':
            score = dh / n + (dp / (600 * n) * 100) / 100
            ok = score > 0
            key = (score, dh, -z, -c['k'])
        if not ok:
            continue
        if best is None or key > best[0] or (key == best[0] and c['label'] < best[1]['label']):
            best = (key, c)
    if best is None:
        return None
    return best[1]

# AB 組み合わせ候補を行列で作る（前期間ごとに評価）
# combo outcome = A_out + maskB*(B_out - A_out)
def ab_candidates_eval(mask):
    """全 AB 組み合わせの前期間集計を返す"""
    n = mask.sum()
    A_list = [dict(h=BH, p=BP, z=BZ, name=None, part=None, pi=None)] + AO
    B_list = [dict(h=BH, p=BP, z=BZ, name=None, part=None, pi=None)] + BO
    # A側
    Ah = np.stack([a['h'] for a in A_list]); Ap = np.stack([a['p'] for a in A_list]); Az = np.stack([a['z'] for a in A_list])
    res = []
    # Bなし
    res.append(dict(bh_none=True))
    out = []
    for ai, a in enumerate(A_list):
        out.append(dict(ai=ai, bi=0, h=Ah[ai], p=Ap[ai], z=Az[ai]))
    # B の範囲ごとに
    for pi in range(len(PARTS)):
        bis = [j + 1 for j, b in enumerate(BO) if b['pi'] == pi]
        if not bis:
            continue
        m = PM[pi] & mask
        # sum over m of A outcomes
        sAh = Ah[:, m].sum(1); sAp = Ap[:, m].sum(1); sAz = Az[:, m].sum(1)
        tAh = Ah[:, mask].sum(1); tAp = Ap[:, mask].sum(1); tAz = Az[:, mask].sum(1)
        for bi in bis:
            b = BO[bi - 1]
            bmh = b['h'][m].sum(); bmp = b['p'][m].sum(); bmz = b['z'][m].sum()
            H = tAh - sAh + bmh; P = tAp - sAp + bmp; Z = tAz - sAz + bmz
            for ai in range(len(A_list)):
                out.append(dict(ai=ai, bi=bi, H=H[ai], P=P[ai], Z=Z[ai], n=n))
    return A_list, B_list, out

def label_cfg(cfg):
    parts = []
    for s, nm in [('a', 'A'), ('b', 'B'), ('c', 'C')]:
        if cfg.get(s):
            parts.append(f"{nm}={cfg[s][0]}@{cfg[s][1]}")
    return ' + '.join(parts) if parts else '基準のまま'

sel_rows = []
FWD = {r: {h: None for h in HALVES} for r in ['R1', 'R2', 'R3']}
FWD_ABC = {h: None for h in HALVES}
fwd_out = {r: dict(h=BH.copy(), p=BP.copy(), z=BZ.copy()) for r in ['R1', 'R2', 'R3']}
fwdabc_out = dict(h=BH.copy(), p=BP.copy(), z=BZ.copy())
fwd_boxes = {r: list(BB) for r in ['R1', 'R2', 'R3']}

for th in HALVES:
    prior = np.isin(half, order[:order.index(th)])
    test = half == th
    A_list, B_list, combos = ab_candidates_eval(prior)
    bh = BH[prior].sum(); bp = BP[prior].sum(); bz = BZ[prior].sum(); n = prior.sum()
    cands = []
    for c in combos:
        a = A_list[c['ai']]; b = B_list[c['bi']]
        cfg = {}
        if a['name'] is not None: cfg['a'] = (a['name'], a['part'])
        if b['name'] is not None: cfg['b'] = (b['name'], b['part'])
        if 'H' in c:
            H, P, Z = c['H'], c['P'], c['Z']
        else:
            H, P, Z = c['h'][prior].sum(), c['p'][prior].sum(), c['z'][prior].sum()
        k = int(bool(cfg.get('a'))) + int(bool(cfg.get('b')))
        cands.append(dict(cfg=cfg, label=label_cfg(cfg), k=k, H=H, P=P, Z=Z,
                          h=None))
    # select 用に配列の代わりに前期間合計を使う
    def select_sums(cands, rule):
        best = None
        for c in cands:
            dh = c['H'] - bh; dp = c['P'] - bp
            if c['k'] == 0:
                continue
            if rule == 'R1':
                ok = dh >= 0 and dp >= -1e-9 and not (dh == 0 and abs(dp) < 1e-9)
                key = (dh, dp, -c['Z'], -c['k'])
            elif rule == 'R2':
                ok = dh >= 0 and not (dh == 0 and abs(dp) < 1e-9)
                key = (dp, dh, -c['Z'], -c['k'])
            elif rule == 'R3':
                score = dh / n + (dp / (600 * n) * 100) / 100
                ok = score > 0
                key = (score, dh, -c['Z'], -c['k'])
            if not ok:
                continue
            if best is None or key > best[0] or (key == best[0] and c['label'] < best[1]['label']):
                best = (key, c)
        return None if best is None else best[1]
    for rule in ['R1', 'R2', 'R3']:
        s = select_sums(cands, rule)
        cfg = {} if s is None else s['cfg']
        FWD[rule][th] = cfg
        bx = build(cfg, SRC)
        h, p, z = box_outcomes(bx)
        for i in np.where(test)[0]:
            fwd_out[rule]['h'][i] = h[i]; fwd_out[rule]['p'][i] = p[i]; fwd_out[rule]['z'][i] = z[i]
            fwd_boxes[rule][i] = bx[i]
        sel_rows.append(dict(test_half=th, rule=rule, space='AB組み合わせ', prior_races=int(n), choice=label_cfg(cfg),
                             prior_base_hits=bh, prior_hits=(bh if s is None else s['H']), prior_d_hits=(0 if s is None else s['H'] - bh),
                             prior_base_roi=bp / (600 * n) * 100, prior_roi=(bp if s is None else s['P']) / (600 * n) * 100,
                             prior_d_zero=(0 if s is None else s['Z'] - bz), n_candidates=len(cands)))
    # 参考: 前向きAB(R1) の上に C を足すか
    base_cfg = dict(FWD['R1'][th])
    ab_boxes = build(base_cfg, SRC)
    abh, abp, abz = box_outcomes(ab_boxes)
    best = None
    for c in CO:
        m = PM[c['pi']]
        h = np.where(m, c['h'], abh); p = np.where(m, c['p'], abp); z = np.where(m, c['z'], abz)
        H = h[prior].sum(); P = p[prior].sum(); Z = z[prior].sum()
        dh = H - bh; dp = P - bp
        if not (dh >= 0 and dp >= -1e-9):
            continue
        if H <= abh[prior].sum() and not (H == abh[prior].sum() and P > abp[prior].sum() + 1e-9):
            continue  # ABより前期間の的中が増えないなら足さない
        lab = f"C={c['name']}@{c['part']}"
        key = (H, P, -Z)
        if best is None or key > best[0] or (key == best[0] and lab < best[1]):
            best = (key, lab, (c['name'], c['part']), h, p, z)
    cfg2 = dict(base_cfg)
    if best is not None:
        cfg2['c'] = best[2]
        h, p, z = best[3], best[4], best[5]
    else:
        h, p, z = abh, abp, abz
    FWD_ABC[th] = cfg2
    for i in np.where(test)[0]:
        fwdabc_out['h'][i] = h[i]; fwdabc_out['p'][i] = p[i]; fwdabc_out['z'][i] = z[i]
    sel_rows.append(dict(test_half=th, rule='R1', space='AB+C（参考）', prior_races=int(n), choice=label_cfg(cfg2),
                         prior_base_hits=bh, prior_hits=h[prior].sum(), prior_d_hits=h[prior].sum() - bh,
                         prior_base_roi=bp / (600 * n) * 100, prior_roi=p[prior].sum() / (600 * n) * 100,
                         prior_d_zero=z[prior].sum() - bz, n_candidates=len(CO)))
    print(th, {r: label_cfg(FWD[r][th]) for r in FWD}, '| ABC:', label_cfg(cfg2), flush=True)

pd.DataFrame(sel_rows).to_csv(opath('forward_selections.csv'), index=False, encoding='utf-8-sig')

# ---------- 前向き単独（部分採用ハイブリッド全体空間から1つ選ぶ）参考 ----------
# ---------- 集計 ----------
OOS = np.isin(half, HALVES)
SERIES = {'基準': (BH, BP, BZ)}
for k, v in FO.items():
    if k != '基準':
        SERIES['固定 ' + k] = v
SERIES['前向きAB R1'] = (fwd_out['R1']['h'], fwd_out['R1']['p'], fwd_out['R1']['z'])
SERIES['前向きAB R2'] = (fwd_out['R2']['h'], fwd_out['R2']['p'], fwd_out['R2']['z'])
SERIES['前向きAB R3'] = (fwd_out['R3']['h'], fwd_out['R3']['p'], fwd_out['R3']['z'])
SERIES['前向きAB+C R1'] = (fwdabc_out['h'], fwdabc_out['p'], fwdabc_out['z'])

def metrics(s, m):
    h, p, z = s
    n = int(m.sum())
    if n == 0:
        return dict(races=0)
    return dict(races=n, hits=int(h[m].sum()), hit_rate=h[m].sum() / n * 100, roi=p[m].sum() / (600 * n) * 100, zero=int(z[m].sum()))

rows = []
periods = [(h, half == h) for h in HALVES] + [('前向き期間通算(2024年前半〜2026年後半)', OOS), ('全期間(2023年含む)', np.ones(N, bool))]
slices = [('全体', '全', np.ones(N, bool))] + [('層', L, layer == L) for L in LAYERS] + [('水分帯', b, band == b) for b in BANDS + ['水分不明']] + \
         [('層×水分帯', f'{L}|{b}', (layer == L) & (band == b)) for L in LAYERS for b in BANDS]
for pname, pm in periods:
    for st, sv, sm in slices:
        m = pm & sm
        bm = metrics(SERIES['基準'], m)
        for sname, s in SERIES.items():
            r = metrics(s, m)
            rec = dict(period=pname, slice_type=st, slice=sv, series=sname, **r)
            if r['races']:
                rec.update(base_hits=bm['hits'], base_hit_rate=bm['hit_rate'], base_roi=bm['roi'], base_zero=bm['zero'],
                           d_hits=r['hits'] - bm['hits'], d_roi=r['roi'] - bm['roi'], d_zero=r['zero'] - bm['zero'])
            rows.append(rec)
M = pd.DataFrame(rows)
M.to_csv(opath('metrics_by_half_slice.csv'), index=False, encoding='utf-8-sig')

# レース単位出力
race = base[['rid', 'date', 'half', 'layer', 'band', 'moisture']].copy()
race['base_box'] = ['-'.join(map(str, b)) for b in BB]
for sname, s in SERIES.items():
    race[f'hit|{sname}'] = s[0].astype(int); race[f'pay|{sname}'] = s[1]; race[f'zero|{sname}'] = s[2].astype(int)
for r in ['R1', 'R2', 'R3']:
    race[f'box|前向きAB {r}'] = ['-'.join(map(str, b)) for b in fwd_boxes[r]]
race.to_csv(opath('race_level_outcomes.csv'), index=False, encoding='utf-8-sig')

# ---------- 勝敗 ----------
wl = []
for sname, s in SERIES.items():
    if sname == '基準':
        continue
    rec = dict(series=sname)
    wh = dh_ = lh = 0; wr = dr = lr = 0
    for hlf in HALVES:
        m = half == hlf
        d = s[0][m].sum() - BH[m].sum(); droi = s[1][m].sum() - BP[m].sum()
        rec[f'{hlf}_d_hits'] = int(d); rec[f'{hlf}_d_roi'] = droi / (600 * m.sum()) * 100
        rec[f'{hlf}_hits_result'] = '勝' if d > 0 else ('分' if d == 0 else '負')
        rec[f'{hlf}_roi_result'] = '勝' if droi > 1e-9 else ('分' if abs(droi) < 1e-9 else '負')
        wh += d > 0; lh += d < 0; dh_ += d == 0
        wr += droi > 1e-9; lr += droi < -1e-9; dr += abs(droi) < 1e-9
    rec.update(hits_W=wh, hits_D=dh_, hits_L=lh, roi_W=wr, roi_D=dr, roi_L=lr)
    wl.append(rec)
pd.DataFrame(wl).to_csv(opath('win_loss_by_half.csv'), index=False, encoding='utf-8-sig')

# ---------- 偶然性の目安 ----------
from math import comb
def sign_p(w, l):
    n = w + l
    if n == 0:
        return np.nan
    return sum(comb(n, k) for k in range(w, n + 1)) / 2 ** n

rng = np.random.default_rng(20270101)
stats = []
for sname, s in SERIES.items():
    if sname == '基準':
        continue
    idx = np.where(OOS)[0]
    dh = s[0][idx] - BH[idx]; dp = s[1][idx] - BP[idx]
    bs_h = []; bs_r = []
    for _ in range(5000):
        j = rng.integers(0, len(idx), len(idx))
        bs_h.append(dh[j].sum()); bs_r.append(dp[j].sum())
    bs_h = np.array(bs_h); bs_r = np.array(bs_r)
    # 開催日単位ブロックブートストラップ
    days = base.date.values[idx]
    ud = np.unique(days)
    day_h = np.array([dh[days == d].sum() for d in ud]); day_p = np.array([dp[days == d].sum() for d in ud]); day_n = np.array([(days == d).sum() for d in ud])
    bl_h = []; bl_r = []
    for _ in range(5000):
        j = rng.integers(0, len(ud), len(ud))
        bl_h.append(day_h[j].sum()); bl_r.append(day_p[j].sum() / (600 * day_n[j].sum()) * 100)
    bl_h = np.array(bl_h); bl_r = np.array(bl_r)
    w = pd.DataFrame(wl).set_index('series').loc[sname]
    stats.append(dict(series=sname, oos_d_hits=int(dh.sum()), oos_d_roi=dp.sum() / (600 * len(idx)) * 100,
                      races_changed_outcome=int(((dh != 0) | (dp != 0)).sum()),
                      boot_race_d_hits_p2.5=np.percentile(bs_h, 2.5), boot_race_d_hits_p97.5=np.percentile(bs_h, 97.5),
                      boot_race_p_d_hits_le0=float((bs_h <= 0).mean()),
                      boot_day_d_hits_p2.5=np.percentile(bl_h, 2.5), boot_day_d_hits_p97.5=np.percentile(bl_h, 97.5),
                      boot_day_p_d_hits_le0=float((bl_h <= 0).mean()),
                      boot_day_d_roi_p2.5=np.percentile(bl_r, 2.5), boot_day_d_roi_p97.5=np.percentile(bl_r, 97.5),
                      boot_day_p_d_roi_le0=float((bl_r <= 0).mean()),
                      sign_hits_W=w.hits_W, sign_hits_L=w.hits_L, sign_hits_p_one_sided=sign_p(w.hits_W, w.hits_L),
                      sign_roi_W=w.roi_W, sign_roi_L=w.roi_L, sign_roi_p_one_sided=sign_p(w.roi_W, w.roi_L)))
pd.DataFrame(stats).to_csv(opath('chance_diagnostics.csv'), index=False, encoding='utf-8-sig')
print('done')
`;
await writeFile({path: "/home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101/forward_check.py", contents: code});
console.log("written");
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && sed -i 's/boot_race_d_hits_p2\\.5=/boot_race_d_hits_p025=/; s/boot_race_d_hits_p97\\.5=/boot_race_d_hits_p975=/; s/boot_day_d_hits_p2\\.5=/boot_day_d_hits_p025=/; s/boot_day_d_hits_p97\\.5=/boot_day_d_hits_p975=/; s/boot_day_d_roi_p2\\.5=/boot_day_d_roi_p025=/; s/boot_day_d_roi_p97\\.5=/boot_day_d_roi_p975=/' forward_check.py && python3 -m py_compile forward_check.py && echo compiled && python3 forward_check.py 2>&1 | tail -30", description: "Run forward check script", block_until_ms: 600000});
console.log(r.stdout, r.stderr);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && ls && python3 - <<'EOF'\nimport pandas as pd\npd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_colwidth',120)\ns=pd.read_csv('forward_selections.csv',encoding='utf-8-sig'); print(s.drop(columns=['n_candidates']).round(2).to_string())\nm=pd.read_csv('metrics_by_half_slice.csv',encoding='utf-8-sig')\nx=m[(m.slice_type=='全体')]\nprint(x[['period','series','races','hits','hit_rate','roi','zero','d_hits','d_roi','d_zero']].round(2).to_string())\nprint(pd.read_csv('win_loss_by_half.csv',encoding='utf-8-sig').to_string())\nprint(pd.read_csv('chance_diagnostics.csv',encoding='utf-8-sig').round(3).T.to_string())\nEOF", description: "Inspect forward results"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && python3 - <<'EOF'\nimport pandas as pd\npd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_colwidth',150)\ns=pd.read_csv('forward_selections.csv',encoding='utf-8-sig'); print(s.iloc[10:].drop(columns=['n_candidates']).round(2).to_string())\nm=pd.read_csv('metrics_by_half_slice.csv',encoding='utf-8-sig')\nx=m[(m.slice_type=='全体')]\nprint(x[['period','series','races','hits','hit_rate','roi','zero','d_hits','d_roi','d_zero']].round(2).to_string())\nw=pd.read_csv('win_loss_by_half.csv',encoding='utf-8-sig'); print(w.to_string())\nc=pd.read_csv('chance_diagnostics.csv',encoding='utf-8-sig'); print(c.series.tolist())\nEOF", description: "Show selections and totals"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && python3 - <<'EOF'\nimport pandas as pd\npd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_colwidth',150)\ns=pd.read_csv('forward_selections.csv',encoding='utf-8-sig'); print(s.iloc[20:].drop(columns=['n_candidates']).round(2).to_string())\nm=pd.read_csv('metrics_by_half_slice.csv',encoding='utf-8-sig')\nx=m[(m.slice_type=='全体')]\nfor p,g in x.groupby('period',sort=False):\n    print('##',p); print(g[['series','races','hits','hit_rate','roi','zero','d_hits','d_roi','d_zero']].round(2).to_string(index=False))\nw=pd.read_csv('win_loss_by_half.csv',encoding='utf-8-sig')\nprint(w[['series']+[c for c in w.columns if c.endswith('_result') or c in ['hits_W','hits_D','hits_L','roi_W','roi_D','roi_L']]].to_string())\nprint(w[['series']+[c for c in w.columns if '_d_' in c]].round(2).to_string())\nEOF", description: "Show totals and win/loss compactly"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && python3 - <<'EOF'\nimport pandas as pd, numpy as np\nr=pd.read_csv('race_level_outcomes.csv',encoding='utf-8-sig')\norder=['2023H1','2023H2','2024H1','2024H2','2025H1','2025H2','2026H1','2026H2']\nS=['固定 A: B1全体','固定 B: 対戦歴 乾のみ','固定 A+B','固定 A+B+C']\nfor th in order[2:]:\n    pr=r[r.half.isin(order[:order.index(th)])]; n=len(pr)\n    out=[th,n]\n    for s in S:\n        dh=pr[f'hit|{s}'].sum()-pr['hit|基準'].sum(); droi=(pr[f'pay|{s}'].sum()-pr['pay|基準'].sum())/(600*n)*100\n        out.append(f'{s}: {dh:+d} / {droi:+.2f}pt')\n    print(' | '.join(map(str,out)))\n# layer breakdown OOS\nm=pd.read_csv('metrics_by_half_slice.csv',encoding='utf-8-sig')\nx=m[(m.period.str.startswith('前向き期間'))&(m.slice_type!='層×水分帯')]\nfor s in ['固定 A: B1全体','固定 B: 対戦歴 乾のみ','固定 A+B','固定 A+B+C','前向きAB R1','前向きAB+C R1']:\n    print('==',s); print(x[x.series==s][['slice_type','slice','races','hits','hit_rate','roi','zero','base_hits','base_roi','base_zero','d_hits','d_roi','d_zero']].round(2).to_string(index=False))\nEOF", description: "Prior performance of fixed rules and layers"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && python3 - <<'EOF'\nimport pandas as pd, numpy as np\npd.set_option('display.width',250); pd.set_option('display.max_columns',30)\nr=pd.read_csv('race_level_outcomes.csv',encoding='utf-8-sig')\norder=['2023H1','2023H2','2024H1','2024H2','2025H1','2025H2','2026H1','2026H2']\nS=['固定 A: B1全体','固定 B: 対戦歴 乾のみ','固定 A+B','固定 A+B+C']\n# adoption decision using prior only, R1 condition\nrows=[]\nfor s in S:\n    adopt=[]\n    hh=pp=zz=0; bh=bp=bz=0; n=0\n    for th in order[2:]:\n        pr=r[r.half.isin(order[:order.index(th)])]; te=r[r.half==th]\n        dh=pr[f'hit|{s}'].sum()-pr['hit|基準'].sum(); droi=pr[f'pay|{s}'].sum()-pr['pay|基準'].sum()\n        ok = dh>=0 and droi>=-1e-9\n        adopt.append('採用' if ok else '基準')\n        src = s if ok else '基準'\n        hh+=te[f'hit|{src}'].sum(); pp+=te[f'pay|{src}'].sum(); zz+=te[f'zero|{src}'].sum()\n        bh+=te['hit|基準'].sum(); bp+=te['pay|基準'].sum(); bz+=te['zero|基準'].sum(); n+=len(te)\n    print(s, adopt, f'OOS hits {hh} ({hh-bh:+d}) roi {pp/(600*n)*100:.2f} ({(pp-bp)/(600*n)*100:+.2f}) zero {zz} ({zz-bz:+d})')\nm=pd.read_csv('metrics_by_half_slice.csv',encoding='utf-8-sig')\nx=m[(m.period.str.startswith('前向き期間'))&(m.slice_type=='層×水分帯')]\nfor s in ['固定 A: B1全体','固定 B: 対戦歴 乾のみ','固定 A+B','固定 A+B+C','前向きAB R1']:\n    print('==',s); print(x[x.series==s][['slice','races','hits','roi','zero','base_hits','base_roi','base_zero','d_hits','d_roi','d_zero']].round(2).to_string(index=False))\n# per half layer for fixed A+B and A\nfor s in ['固定 A: B1全体','固定 A+B']:\n  y=m[(m.series==s)&(m.slice_type=='層')&(m.period.isin(order[2:]))]\n  print(s); print(y[['period','slice','races','d_hits','d_roi','d_zero']].round(2).to_string(index=False))\nEOF", description: "Adoption check and layer x band breakdown"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations && sed -n 1,30p continuous_moisture_feature_20261228/report.md; rg -n \"walk|wf|学習期間|train|2024|fit\" continuous_moisture_feature_20261228/report.md | head -20; rg -n \"walk|wf|学習|train\" h2h_feature_trial_20261228/report.md | head -12; rg -n \"学習|train|walk|wf\" moisture_planC_deep_dive_20261228/report.md | head -12", description: "Check if candidate boxes are out-of-sample"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && python3 - <<'EOF'\nimport pandas as pd, numpy as np\nr=pd.read_csv('race_level_outcomes.csv',encoding='utf-8-sig')\nsub=r[r.half.isin(['2025H1','2025H2','2026H1','2026H2'])]; n=len(sub)\nfor s in ['基準','固定 A: B1全体','固定 B: 対戦歴 乾のみ','固定 A+B','固定 A+B+C','前向きAB R1','前向きAB+C R1']:\n    h=sub[f'hit|{s}'].sum(); p=sub[f'pay|{s}'].sum(); z=sub[f'zero|{s}'].sum()\n    print(s, n, h, round(h/n*100,2), round(p/(600*n)*100,2), z)\n# bootstrap for adoption series: build adoption outcomes\norder=['2023H1','2023H2','2024H1','2024H2','2025H1','2025H2','2026H1','2026H2']\nrng=np.random.default_rng(7)\noos=r.half.isin(order[2:]).values\nfor s in ['固定 A: B1全体','固定 B: 対戦歴 乾のみ','固定 A+B','固定 A+B+C']:\n    H=r['hit|基準'].values.astype(float).copy(); P=r['pay|基準'].values.astype(float).copy(); Z=r['zero|基準'].values.astype(float).copy()\n    for th in order[2:]:\n        pr=r[r.half.isin(order[:order.index(th)])]\n        ok = pr[f'hit|{s}'].sum()>=pr['hit|基準'].sum() and pr[f'pay|{s}'].sum()>=pr['pay|基準'].sum()-1e-9\n        if ok:\n            t=(r.half==th).values\n            H[t]=r.loc[t,f'hit|{s}']; P[t]=r.loc[t,f'pay|{s}']; Z[t]=r.loc[t,f'zero|{s}']\n    dh=(H-r['hit|基準'].values)[oos]; dp=(P-r['pay|基準'].values)[oos]\n    days=r.date.values[oos]; ud=np.unique(days)\n    dayh=np.array([dh[days==d].sum() for d in ud]); dayp=np.array([dp[days==d].sum() for d in ud]); dayn=np.array([(days==d).sum() for d in ud])\n    bh=[];br=[]\n    for _ in range(5000):\n        j=rng.integers(0,len(ud),len(ud)); bh.append(dayh[j].sum()); br.append(dayp[j].sum()/(600*dayn[j].sum())*100)\n    print('採用判定付き',s,'d_hits',dh.sum(),'CI',np.percentile(bh,[2.5,97.5]),'p(<=0)',np.mean(np.array(bh)<=0),'d_roi CI',np.percentile(br,[2.5,97.5]).round(2),'p',np.mean(np.array(br)<=0))\n    # 2025以降のみ\n    m25=r.half.isin(order[4:]).values\n    print('   2025H1以降 d_hits', (H-r['hit|基準'].values)[m25].sum(), 'd_roi', ((P-r['pay|基準'].values)[m25].sum())/(600*m25.sum())*100)\nEOF\nrg -n \"選択|2025|重み\" ../h2h_feature_trial_20261228/report.md | head -15", description: "2025+ subset and adoption bootstrap"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && python3 - <<'EOF'\nimport pandas as pd\nc=pd.read_csv('chance_diagnostics.csv',encoding='utf-8-sig')\nfor _,x in c.iterrows(): print(x.round(3).to_dict())\nm=pd.read_csv('metrics_by_half_slice.csv',encoding='utf-8-sig')\norder=['2024H1','2024H2','2025H1','2025H2','2026H1','2026H2']\nfor s in ['固定 A: B1全体','固定 A+B']:\n  y=m[(m.series==s)&(m.slice_type=='水分帯')&(m.period.isin(order))]\n  print(s); print(y[['period','slice','races','d_hits','d_roi','d_zero']].round(2).to_string(index=False))\nEOF\ncd .. && find . -type f -not -path './forward_check_b1_h2h_20270101/*' -printf '%p\\t%s\\t%T@\\n' | sort > /tmp/fc_after.tsv && diff <(cat forward_check_b1_h2h_20270101/existing_files_before.tsv) /tmp/fc_after.tsv && echo EXISTING_UNCHANGED; P=pipeline_deploy_20261228/repo/frontend/src/data; sha256sum $P/learned_model.json $P/learned_model_y_signals_p9.json $P/learned_model_rain.json | tee forward_check_b1_h2h_20270101/protected_after.sha256; diff forward_check_b1_h2h_20270101/protected_before.sha256 forward_check_b1_h2h_20270101/protected_after.sha256 && echo PROTECTED_SAME; date", description: "Chance stats, band breakdown, integrity checks"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && python3 - <<'EOF'\nimport pandas as pd\nc=pd.read_csv('chance_diagnostics.csv',encoding='utf-8-sig')\nfor _,x in c.iterrows(): print(x.round(3).to_dict())\nm=pd.read_csv('metrics_by_half_slice.csv',encoding='utf-8-sig')\norder=['2024H1','2024H2','2025H1','2025H2','2026H1','2026H2']\nfor s in ['固定 A: B1全体','固定 A+B']:\n  y=m[(m.series==s)&(m.slice_type=='水分帯')&(m.period.isin(order))]\n  print(s); print(y[['period','slice','races','d_hits','d_roi','d_zero']].round(2).to_string(index=False))\nEOF", description: "Print chance diagnostics"});
console.log(r.stdout, r.stderr);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && python3 - <<'EOF'\nimport pandas as pd\npd.set_option('display.width',250); pd.set_option('display.max_columns',30)\nc=pd.read_csv('chance_diagnostics.csv',encoding='utf-8-sig')\nprint(c.round(3).T.to_string())\nm=pd.read_csv('metrics_by_half_slice.csv',encoding='utf-8-sig')\norder=['2024H1','2024H2','2025H1','2025H2','2026H1','2026H2']\nfor s in ['固定 A: B1全体','固定 A+B']:\n  y=m[(m.series==s)&(m.slice_type=='水分帯')&(m.period.isin(order))]\n  print(s); print(y[['period','slice','races','d_hits','d_roi','d_zero']].round(2).to_string(index=False))\nEOF", description: "Print chance diagnostics table"});
console.log(r.stdout, r.stderr);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && cat > adoption_check.py <<'EOF'\n#!/usr/bin/env python3\n\"\"\"補助分析（結果を見た後に追加）: 12月28日の固定構成を、各テスト半期より前のデータで主ルールR1の条件\n（的中数・回収率がともに基準以上）を満たすときだけ採用し、満たさなければ基準のままにする。\"\"\"\nimport os, numpy as np, pandas as pd\nOUT=os.path.dirname(os.path.abspath(__file__))\nr=pd.read_csv(os.path.join(OUT,'race_level_outcomes.csv'),encoding='utf-8-sig')\norder=['2023H1','2023H2','2024H1','2024H2','2025H1','2025H2','2026H1','2026H2']\nrng=np.random.default_rng(7)\nrows=[]; races=r[['rid','date','half','layer','band']].copy()\nfor s in ['固定 A: B1全体','固定 B: 対戦歴 乾のみ','固定 A+B','固定 A+B+C']:\n    H=r['hit|基準'].values.astype(float).copy(); P=r['pay|基準'].values.astype(float).copy(); Z=r['zero|基準'].values.astype(float).copy()\n    dec={}\n    for th in order[2:]:\n        pr=r[r.half.isin(order[:order.index(th)])]\n        dh=pr[f'hit|{s}'].sum()-pr['hit|基準'].sum(); dp=pr[f'pay|{s}'].sum()-pr['pay|基準'].sum()\n        ok=bool(dh>=0 and dp>=-1e-9); dec[th]=ok\n        if ok:\n            t=(r.half==th).values\n            H[t]=r.loc[t,f'hit|{s}']; P[t]=r.loc[t,f'pay|{s}']; Z[t]=r.loc[t,f'zero|{s}']\n    races[f'hit|採用判定付き {s}']=H.astype(int); races[f'pay|採用判定付き {s}']=P\n    for per,mask in [(h,(r.half==h).values) for h in order[2:]]+[('前向き期間通算',r.half.isin(order[2:]).values),('2025年前半以降',r.half.isin(order[4:]).values)]:\n        n=mask.sum()\n        rec=dict(series=s,period=per,decision=('採用' if dec[per] else '基準') if per in dec else '',races=int(n),\n                 hits=int(H[mask].sum()),roi=P[mask].sum()/(600*n)*100,zero=int(Z[mask].sum()),\n                 base_hits=int(r.loc[mask,'hit|基準'].sum()),base_roi=r.loc[mask,'pay|基準'].sum()/(600*n)*100,base_zero=int(r.loc[mask,'zero|基準'].sum()))\n        rec.update(d_hits=rec['hits']-rec['base_hits'],d_roi=rec['roi']-rec['base_roi'],d_zero=rec['zero']-rec['base_zero'])\n        rows.append(rec)\n    oos=r.half.isin(order[2:]).values\n    dh=(H-r['hit|基準'].values)[oos]; dp=(P-r['pay|基準'].values)[oos]\n    days=r.date.values[oos]; ud=np.unique(days)\n    dayh=np.array([dh[days==d].sum() for d in ud]); dayp=np.array([dp[days==d].sum() for d in ud]); dayn=np.array([(days==d).sum() for d in ud])\n    bh=[];br=[]\n    for _ in range(5000):\n        j=rng.integers(0,len(ud),len(ud)); bh.append(dayh[j].sum()); br.append(dayp[j].sum()/(600*dayn[j].sum())*100)\n    bh=np.array(bh); br=np.array(br)\n    rows.append(dict(series=s,period='開催日ブートストラップ(前向き期間)',d_hits=dh.sum(),boot_d_hits_p025=np.percentile(bh,2.5),boot_d_hits_p975=np.percentile(bh,97.5),boot_p_d_hits_le0=(bh<=0).mean(),boot_d_roi_p025=np.percentile(br,2.5),boot_d_roi_p975=np.percentile(br,97.5),boot_p_d_roi_le0=(br<=0).mean()))\np=os.path.join(OUT,'adoption_check_fixed_rules.csv'); assert not os.path.exists(p)\npd.DataFrame(rows).to_csv(p,index=False,encoding='utf-8-sig')\np=os.path.join(OUT,'adoption_check_race_level.csv'); assert not os.path.exists(p)\nraces.to_csv(p,index=False,encoding='utf-8-sig')\nprint(pd.DataFrame(rows).round(3).to_string())\nEOF\npython3 adoption_check.py", description: "Run supplementary adoption check"});
console.log(r.stdout, r.stderr);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && python3 - <<'EOF'\nimport pandas as pd\nm=pd.read_csv('metrics_by_half_slice.csv',encoding='utf-8-sig')\norder=['2024H1','2024H2','2025H1','2025H2','2026H1','2026H2']\njp={'2024H1':'2024年前半','2024H2':'2024年後半','2025H1':'2025年前半','2025H2':'2025年後半','2026H1':'2026年前半','2026H2':'2026年後半'}\nser=['基準','固定 A: B1全体','固定 B: 対戦歴 乾のみ','固定 A+B','固定 A+B+C','前向きAB R1','前向きAB+C R1','前向きAB R2','前向きAB R3']\nfor p in order:\n    x=m[(m.period==p)&(m.slice_type=='全体')].set_index('series')\n    print(f\"\\n**{jp[p]}（{int(x.loc['基準','races'])}R）**\\n\")\n    print('| 系列 | 的中 | 的中率 | 回収率 | 0頭絡み | 的中差 | 回収率差 | 0頭差 |')\n    print('| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')\n    for s in ser:\n        y=x.loc[s]\n        d='' if s=='基準' else f\"{int(y.d_hits):+d} | {y.d_roi:+.2f}pt | {int(y.d_zero):+d}\"\n        if s=='基準': d='― | ― | ―'\n        print(f\"| {s} | {int(y.hits)} | {y.hit_rate:.2f}% | {y.roi:.2f}% | {int(y.zero)} | {d} |\")\nfor st in ['層','水分帯','層×水分帯']:\n  for p in ['前向き期間通算(2024年前半〜2026年後半)']:\n    x=m[(m.period==p)&(m.slice_type==st)]\n    print('\\n',st)\n    print('| 区分 | 系列 | R | 的中（基準） | 回収率（基準） | 0頭絡み（基準） | 的中差 | 回収率差 | 0頭差 |')\n    print('| --- | --- | ---: | --- | --- | --- | ---: | ---: | ---: |')\n    for s in ser[1:7]:\n        for _,y in x[x.series==s].iterrows():\n            print(f\"| {y.slice} | {s} | {int(y.races)} | {int(y.hits)}（{int(y.base_hits)}） | {y.roi:.2f}%（{y.base_roi:.2f}%） | {int(y.zero)}（{int(y.base_zero)}） | {int(y.d_hits):+d} | {y.d_roi:+.2f}pt | {int(y.d_zero):+d} |\")\nEOF", description: "Generate markdown tables for report"});
console.log(r.stdout);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && python3 - > tables_for_report.md <<'EOF'\nimport pandas as pd\nm=pd.read_csv('metrics_by_half_slice.csv',encoding='utf-8-sig')\norder=['2024H1','2024H2','2025H1','2025H2','2026H1','2026H2']\njp={'2024H1':'2024年前半','2024H2':'2024年後半','2025H1':'2025年前半','2025H2':'2025年後半','2026H1':'2026年前半','2026H2':'2026年後半'}\nser=['基準','固定 A: B1全体','固定 B: 対戦歴 乾のみ','固定 A+B','固定 A+B+C','前向きAB R1','前向きAB+C R1','前向きAB R2','前向きAB R3']\nfor p in order:\n    x=m[(m.period==p)&(m.slice_type=='全体')].set_index('series')\n    print(f\"\\n**{jp[p]}（{int(x.loc['基準','races'])}R）**\\n\")\n    print('| 系列 | 的中 | 的中率 | 回収率 | 0頭絡み | 的中差 | 回収率差 | 0頭差 |')\n    print('| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')\n    for s in ser:\n        y=x.loc[s]\n        d='― | ― | ―' if s=='基準' else f\"{int(y.d_hits):+d} | {y.d_roi:+.2f}pt | {int(y.d_zero):+d}\"\n        print(f\"| {s} | {int(y.hits)} | {y.hit_rate:.2f}% | {y.roi:.2f}% | {int(y.zero)} | {d} |\")\nfor st in ['層','水分帯','層×水分帯']:\n    x=m[(m.period.str.startswith('前向き期間'))&(m.slice_type==st)]\n    print('\\n###',st)\n    print('| 区分 | 系列 | R | 的中（基準） | 回収率（基準） | 0頭絡み（基準） | 的中差 | 回収率差 | 0頭差 |')\n    print('| --- | --- | ---: | --- | --- | --- | ---: | ---: | ---: |')\n    for s in ser[1:7]:\n        for _,y in x[x.series==s].iterrows():\n            print(f\"| {y.slice} | {s} | {int(y.races)} | {int(y.hits)}（{int(y.base_hits)}） | {y.roi:.2f}%（{y.base_roi:.2f}%） | {int(y.zero)}（{int(y.base_zero)}） | {int(y.d_hits):+d} | {y.d_roi:+.2f}pt | {int(y.d_zero):+d} |\")\nEOF\nwc -l tables_for_report.md", description: "Write markdown tables file"});
console.log(r.stdout);
;
import { read } from "bot/box";
const r = await read({path: "/home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101/tables_for_report.md"});
console.log(r.content);
;
import { read } from "bot/box";
const r = await read({path: "/home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101/tables_for_report.md", offset: 68, limit: 75});
console.log(r.content);
;
import { shell } from "bot/box";
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && python3 - <<'EOF'\nt=open('tables_for_report.md',encoding='utf-8').read()\nreport = r'''# B1＋乾馬場対戦歴の前向き検証（2027年1月1日）

- 作成: 2027年1月1日 08:10頃 JST
- 作業場所: `/home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101/`
- 方法: 学習・再推論なし。保存済みBOX（`continuous_moisture_feature_20261228/race_boxes_by_candidate.csv`、`h2h_feature_trial_20261228/_eval_cache.pkl`、`moisture_planC_deep_dive_20261228/race_boxes_by_candidate.csv`）と基準 `adjusted_time_salvage_20261228/baseline_race_outcomes.csv`、払戻 `one_hit_vs_zero_hit_20261228/race_level_h_prev_all3.csv` の再集計のみ。
- 行動規範: `/home/workdir/banma-hyo/behavior_norms.md` の7項目（忖度しない を含む）に従う。

## 0. 結論

**前向きに選び直すと、12月28日の組み合わせの優位は残らない。**

- 主ルール（前向きAB R1）で、各テスト半期より前のデータだけから B1系の変種・対戦歴の重み・差し替え範囲を選び直すと、前向き期間（2024年前半〜2026年後半、5,191R）は **357的中 / 6.88% / 回収率88.32% / 0頭絡み470**。同じ期間の基準は **362的中 / 6.97% / 96.59% / 532**。**的中 −5、回収率 −8.27pt** で、基準を下回った。的中の半期勝敗は **3勝3敗**。
- 12月28日に通算で選んだ固定ルールは、同じ前向き期間で A+B が **377的中（+15）/ 99.34%（+2.75pt）/ 0頭507（−25）**、A+B+C が **380的中（+18）/ 101.86%（+5.27pt）**。ただしこれは結果を見た後に選んだ切り方をそのまま当てた参考値で、選択バイアスを含む。
- 前向きの選択は、6半期のどれでも「B1＋対戦歴 combo_rank_margin（≤3歳0.2・≥4歳平場0.1・重賞0）を乾馬場だけ」を選ばなかった。前期間で的中増が最大になるのは別の対戦歴設定（的中は増えるが回収率が伸びない、0頭絡みを大きく減らすタイプ）で、それがテスト半期で崩れた。
- 補助的に、固定構成そのものを「前期間で的中・回収率がともに基準以上なら採用、そうでなければ基準」とする判定を後から当てると、**B1単独は6半期すべてで採用され、前向き期間 +12的中 / +1.42pt**。A+B は3半期だけ採用で +9的中 / +1.74pt、B（乾馬場の対戦歴）単独は2025年前半以降ずっと不採用で +1的中 / −3.32pt。この補助分析は結果を見た後に追加したもので、しかも固定構成自体が全期間を見て選ばれているので、前向き選択の代わりにはならない。
- したがって、**「B1＋乾馬場の対戦歴」を組み合わせとして本番候補にする根拠は、前向きでは確認できなかった。** 残るのは B1 単独の小さな上積み（≤3歳のみ）で、これも回収率の改善は偶然の範囲を否定できない。

## 1. 再現確認

保存BOXの差し替えで12月28日の数字を完全再現した（組み合わせは B1 のBOXを置き、乾馬場では対戦歴のBOXで上書き、雨帯では案CのBOXで上書き）。

| 構成 | 通算 的中 / 回収率 / 0頭絡み |
| --- | --- |
| 基準 H_prev_all3 | 456 / 89.21% / 691 |
| A: B1全体 | 471 / 91.82% / 686 |
| B: 対戦歴 乾のみ | 473 / 91.18% / 663 |
| A+B | 480 / 93.36% / 655 |
| A+B+C | 484 / 93.84% / 656 |

## 2. 前向き検証の設計（結果を見る前に固定）

`preregistered_rule.md` に保存。

- 拡張窓。テスト半期は 2024年前半・2024年後半・2025年前半・2025年後半・2026年前半・2026年後半（12月21日まで）。選択には各テスト半期より前の全レースだけを使う。
- 候補空間: A枠 = 連続水分検証の保存候補14変種（B1含む）× 差し替え範囲16通り（全体・3層・3水分帯・3層×3水分帯）＋使わない。B枠 = 対戦歴の保存候補307設定（特徴4種×重み×ゲート、層別重み含む）× 16通り＋使わない。A枠を先に置き、B枠の範囲はB枠で上書き。組み合わせ候補は約30万通り。参考の AB+C は、前向きABで選んだ構成の上に案C系226変種×16通りを足すかを同じ条件で選ぶ。
- 主ルール R1: 前期間で的中数 ≥ 基準 かつ 回収率 ≥ 基準 の構成のうち、的中増が最大のもの。同点は回収率 → 0頭絡みの少なさ → 単純さ → 名前順。なければ基準のまま。
- 補助ルール R2（的中 ≥ 基準のうち回収率最大）、R3（的中差率＋回収率差の和が最大）。

### 前向きで選ばれた構成

| テスト半期 | R1（主） | R2 | R3 | AB+C（参考、R1） |
| --- | --- | --- | --- | --- |
| 2024年前半 | 対戦歴 rank_recent_win 層別(0.6/0.4/0) multi を全体 | C3_cont_m_forced_alpha@≤3歳×雨 ＋ margin_recent_time 層別@乾 | C3_cont_m_forced_alpha@≤3歳×雨 ＋ combo_rank_margin w=−0.3 multi@≥4歳平場 | R1 ＋ ramp_est_m01.5_m12.2@≤3歳×乾 |
| 2024年後半 | 同上 rank_recent_win 全体 | combo_rank_margin 層別(0.4/−0.1/0) cov50 全体 | 同左 | 同上 |
| 2025年前半 | 対戦歴 rank_recent_win 層別(0.6/0.6/0) multi を全体 | C3_band4_onehot_only_forced_alpha@全体 ＋ rank_recent_rank 層別@雨 | 同左 | R1 ＋ ramp_est_m01.5_m12.2@≤3歳×乾 |
| 2025年後半 | C3_band4_onehot_only_forced_alpha@全体 ＋ rank_recent_win 層別@雨 | C3_cont_m_forced_alpha@全体 ＋ rank_recent_rank 層別@雨 | 同左 | R1と同じ（C追加なし） |
| 2026年前半 | B1@全体 ＋ margin_recent_time 層別(0.4/0.3/0) multi@雨 | C3_cont_m_forced_alpha@全体 ＋ rank_recent_rank 層別@雨 | B1@全体 ＋ rank_recent_win w=−0.3 cov50@乾 | R1と同じ |
| 2026年後半 | B1@全体 ＋ margin_recent_time 層別(−0.02/0.6/0) cov50@≥4歳平場×乾 | C3_cont_m_forced_alpha@全体 ＋ rank_recent_rank 層別@雨 | B1@全体 ＋ rank_recent_win w=−0.3 cov50@乾 | R1 ＋ ramp_est_m01.8_m12.3@≤3歳×雨 |

B1 が前向きに選ばれたのは2026年前半・2026年後半の2回だけ。対戦歴 combo_rank_margin の層別(0.2/0.1/0)を乾馬場だけで使う形は一度も選ばれていない。詳細は `forward_selections.csv`。

## 3. 前向き期間の通算（2024年前半〜2026年後半、5,191R）

| 系列 | 的中 | 的中率 | 回収率 | 0頭絡み | 的中差 | 回収率差 | 0頭差 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 基準 H_prev_all3 | 362 | 6.97% | 96.59% | 532 | ― | ― | ― |
| 前向きAB R1（主） | 357 | 6.88% | 88.32% | 470 | −5 | −8.27pt | −62 |
| 前向きAB+C R1（参考） | 358 | 6.90% | 94.34% | 479 | −4 | −2.26pt | −53 |
| 前向きAB R2（補助） | 337 | 6.49% | 84.92% | 516 | −25 | −11.67pt | −16 |
| 前向きAB R3（補助） | 355 | 6.84% | 93.32% | 526 | −7 | −3.28pt | −6 |
| 固定 A: B1全体（参考・事後選択） | 374 | 7.20% | 98.02% | 525 | +12 | +1.42pt | −7 |
| 固定 B: 対戦歴 乾のみ（参考・事後選択） | 373 | 7.19% | 98.84% | 516 | +11 | +2.24pt | −16 |
| 固定 A+B（参考・事後選択） | 377 | 7.26% | 99.34% | 507 | +15 | +2.75pt | −25 |
| 固定 A+B+C（参考・事後選択） | 380 | 7.32% | 101.86% | 509 | +18 | +5.27pt | −23 |

前向きで残ったのは0頭絡みの減少（R1 −62）だけで、的中と回収率は残らなかった。0頭絡みが減っても的中は増えていないので、買い目の改善ではなく「当たりに絡まない買い目が増えた」状態に近い。

2023〜2024年はB1の係数が学習内（連続水分検証の報告どおり、2025年以前は2023〜2024年学習モデル）なので、B1が学習外になる2025年前半以降（3,403R）だけでも見た。基準 271的中 / 105.82% / 0頭342 に対し、固定A 279（+8）/ 108.91%、固定A+B 284（+13）/ 114.96%、前向きAB R1 258（−13）/ 99.88%。結論は変わらない。

## 4. 半期ごとの勝敗

的中数で判定（回収率は別に数える）。

| 系列 | 2024年前半 | 2024年後半 | 2025年前半 | 2025年後半 | 2026年前半 | 2026年後半 | 的中 勝-分-敗 | 回収率 勝-分-敗 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 前向きAB R1 | 勝(+2) | 勝(+6) | 負(−2) | 負(−14) | 負(−1) | 勝(+4) | 3-0-3 | 2-0-4 |
| 前向きAB+C R1 | 勝(+5) | 勝(+4) | 負(−1) | 負(−14) | 負(−1) | 勝(+3) | 3-0-3 | 4-0-2 |
| 前向きAB R2 | 負(−3) | 勝(+5) | 負(−1) | 負(−5) | 負(−4) | 負(−17) | 1-0-5 | 1-0-5 |
| 前向きAB R3 | 負(−6) | 勝(+5) | 負(−1) | 負(−5) | 勝(+1) | 負(−1) | 2-0-4 | 2-0-4 |
| 固定 A: B1全体 | 分(±0) | 勝(+4) | 勝(+1) | 分(±0) | 勝(+4) | 勝(+3) | 4-2-0 | 5-0-1 |
| 固定 B: 対戦歴 乾のみ | 勝(+1) | 分(±0) | 勝(+2) | 勝(+1) | 勝(+1) | 勝(+6) | 5-1-0 | 5-0-1 |
| 固定 A+B | 勝(+1) | 勝(+1) | 勝(+2) | 分(±0) | 勝(+4) | 勝(+7) | 5-1-0 | 3-0-3 |
| 固定 A+B+C | 分(±0) | 勝(+5) | 勝(+3) | 勝(+1) | 勝(+3) | 勝(+6) | 5-1-0 | 5-0-1 |

固定ルールは的中では負けがないが、固定A+Bの回収率は2024年後半 −20.13pt、2025年前半 −0.27pt、2025年後半 −0.16pt と3半期で負けている。固定A+Bの前向き期間の +15的中のうち +7 は2026年後半の1半期に集中している。

## 5. 半期ごとの内訳
''' + t.split('### 層')[0] + r'''
## 6. 層別・水分帯別（前向き期間通算）

### 層
''' + t.split('### 層\n')[1] + r'''

要点:
- 固定A（B1）の +12的中はすべて ≤3歳（+12、回収率 +2.52pt）。≥4歳平場・重賞は不変。
- 固定B（乾馬場の対戦歴）は ≤3歳で +9的中だが回収率 −3.67pt、≥4歳平場で +2的中・回収率 +10.25pt。≤3歳では的中が増えても回収率は下がる。
- 固定A+B は ≤3歳 +13的中・回収率 −2.78pt、≥4歳平場 +2的中・回収率 +10.25pt。≥4歳平場の回収率改善は2026年後半（+70.36pt）に大きく依存する。
- 前向きAB R1 は ≤3歳 −3的中・−10.28pt、≥4歳平場 −2的中・−5.87pt で、どの層でも改善していない。
- 水分帯では、固定A+B の乾 <1.8% が +11的中 / +4.32pt、雨 1.8〜2.9% が +4的中 / +1.22pt。前向きAB R1 は乾 ±0的中 / −11.84pt、雨 −6的中 / −5.48pt。

## 7. 偶然でこうなる確率の目安

| 系列 | 前向き期間 的中差 | 開催日ブートストラップ 的中差95%区間 | 的中差≤0の割合 | 回収率差95%区間 | 回収率差≤0の割合 | 的中の符号検定（片側） |
| --- | ---: | --- | ---: | --- | ---: | ---: |
''' 
import pandas as pd
c=pd.read_csv('chance_diagnostics.csv',encoding='utf-8-sig')
for _,x in c.iterrows():
    report += f"| {x.series} | {int(x.oos_d_hits):+d} | [{x.boot_day_d_hits_p025:+.0f}, {x.boot_day_d_hits_p975:+.0f}] | {x.boot_day_p_d_hits_le0:.3f} | [{x.boot_day_d_roi_p025:+.2f}, {x.boot_day_d_roi_p975:+.2f}]pt | {x.boot_day_p_d_roi_le0:.3f} | {x.sign_hits_p_one_sided:.3f}（{int(x.sign_hits_W)}勝{int(x.sign_hits_L)}敗） |\n"
report += r'''
- 半期は6つしかないので符号検定の検出力は低い。固定ルールの的中 5勝0敗でも p=0.031 だが、これは事後選択を含む系列の値。
- 固定ルールは的中差の区間が0をまたがない、または下限が0付近のものがあるが、回収率差の区間はすべて0をまたぐ。回収率の改善は偶然と区別できない。
- 前向きR1は的中差・回収率差とも区間の中心がマイナス側。

## 8. 補助分析（結果を見た後に追加）: 固定構成を前期間の条件で採用するか判定

各テスト半期より前のデータで、その固定構成が主ルールR1の条件（的中数・回収率がともに基準以上）を満たすときだけ採用し、満たさなければ基準のままにした。構成自体は全期間を見て選ばれているので、選択バイアスは完全には外れない。

| 固定構成 | 2024年前半 | 2024年後半 | 2025年前半 | 2025年後半 | 2026年前半 | 2026年後半 | 前向き期間 的中差 / 回収率差 / 0頭差 | 開催日ブートストラップ 的中差≤0の割合 |
| --- | --- | --- | --- | --- | --- | --- | --- | ---: |
| A: B1全体 | 採用 | 採用 | 採用 | 採用 | 採用 | 採用 | +12 / +1.42pt / −7 | 0.016 |
| B: 対戦歴 乾のみ | 採用 | 採用 | 基準 | 基準 | 基準 | 基準 | +1 / −3.32pt / −5 | 0.454 |
| A+B | 採用 | 採用 | 基準 | 基準 | 基準 | 採用 | +9 / +1.74pt / −16 | 0.068 |
| A+B+C | 採用 | 採用 | 基準 | 基準 | 基準 | 採用 | +11 / +2.41pt / −11 | 0.048 |

B と A+B が2025年前半〜2026年前半に不採用になったのは、前期間の回収率が基準を下回っていたため（例: 2026年前半の前期間で A+B は +13的中だが回収率 −0.48pt）。的中は前期間でも増えていたが、回収率の条件で落ちた。

## 9. 注意点

- 水分帯は12月28日監査と同じく `baseline_race_outcomes.csv` の band で、NAR公式の当日測定水分に基づく。B1 の馬別帯別成績と案C の ramp_off も公式当日測定水分を使う。当日の公式水分が発走前にどこまで公表されているかは、今回確認していない。発走前に使えないなら、乾馬場・雨帯の切り分け自体が発走前情報だけで再現できるかを別に確かめる必要がある。
- 前向き選択の候補空間は約30万通りと広く、R1は前期間の的中増を最大化するので、的中は増えるが回収率が低い対戦歴設定を拾いやすかった。ルールを変えた R2・R3 でも前向き期間は基準を下回ったので、ルール固有の失敗とは言い切れない。
- B1 の保存BOXは2023〜2024年が学習内。

## 10. 保全と保護ファイル

- 保護モデル3ファイル（`validations/pipeline_deploy_20261228/repo/frontend/src/data/`）の sha256 は作業前後で一致。
  - `learned_model.json`: `e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893`
  - `learned_model_y_signals_p9.json`: `5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3`
  - `learned_model_rain.json`: `470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b`
- `validations/` 配下の既存 19,089 ファイルは、作業前後でパス・サイズ・更新時刻が完全一致（削除・上書きなし）。
- 本番、main、gh-pages には触れていない。

## salvage候補

1. **B1単独（≤3歳のみ）**: 固定でも補助の採用判定でも前向き期間 +12的中 / +1.42pt / 0頭 −7、2025年前半以降でも +8的中 / +3.09pt。的中は半期で負けなし（4勝2分）。ただし回収率差のブートストラップ区間は [−2.65, +5.09]pt で0をまたぎ、2024年前半は −8.03pt。**小さく残るが、回収率の改善は確認できない。** 本番投入ではなく、シャドー運用で前向きに記録する対象。
2. **乾馬場の対戦歴**: 固定なら前向き期間 +11的中だが、前期間の回収率条件では2025年前半以降ずっと不採用になり、採用判定付きでは +1的中 / −3.32pt。≤3歳では回収率 −3.67pt。**単独の買い目変更としては残らない。** 0頭絡みの減少（前向き期間 −16）は補助指標としての用途が残る。
3. **A+B の ≥4歳平場×乾**: +2的中 / +19.83pt / 0頭 −8。ただし2026年後半に偏っており、単独では根拠が弱い。記録だけしておく。
4. **前向き選択が拾った0頭絡み減少**: 前向きAB R1 は0頭絡み −62 だが的中 −5・回収率 −8.27pt。買い目には使えないが、0頭絡みを避ける危険判定の補助としては検討余地がある。

## 次にすべきこと（提案）

1. B1単独を、12月22日以降の新しいレース（12月28日〜30日など、保存済みの結果がある範囲）でシャドー評価し、前向きの記録を増やす。今回の前向き期間の外なので、本当の意味での未使用データになる。
2. 乾馬場・雨帯の判定を、公式当日水分ではなく発走前に使える水分（前日までの推定や保存済みの予測値）で置き換えた場合に、B1 の上積みが残るかを保存済み出力で確認する。
3. 「B1＋乾馬場の対戦歴」の組み合わせは、本番候補から外して記録扱いにする。
'''
open('report.md','x',encoding='utf-8').write(report)
EOF
wc -c report.md; grep -n "^## " report.md; tail -3 report.md; ls", description: "Write report.md"});
console.log(r.stdout, r.stderr);
;
import { writeFile, shell } from "bot/box";
await writeFile({path: "/home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101/_report_template.md", contents: "placeholder"});
console.log('ok');
;
import { writeFile } from "bot/box";
const py = String.raw`import pandas as pd, os
os.chdir('/home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101')
t = open('tables_for_report.md', encoding='utf-8').read()
head = """# B1＋乾馬場対戦歴の前向き検証（2027年1月1日）

- 作成: 2027年1月1日 08:15 JST
- 作業場所: ` + "`/home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101/`" + """
- 方法: 学習・再推論なし。保存済みBOX（` + "`continuous_moisture_feature_20261228/race_boxes_by_candidate.csv`、`h2h_feature_trial_20261228/_eval_cache.pkl`、`moisture_planC_deep_dive_20261228/race_boxes_by_candidate.csv`" + """）と基準 ` + "`adjusted_time_salvage_20261228/baseline_race_outcomes.csv`" + """、払戻 ` + "`one_hit_vs_zero_hit_20261228/race_level_h_prev_all3.csv`" + """ の再集計のみ。
- 行動規範: ` + "`/home/workdir/banma-hyo/behavior_norms.md`" + """ の7項目（「忖度しない」を含む）に従う。

## 0. 結論

**前向きに選び直すと、12月28日の組み合わせの優位は残らない。**

- 主ルール（前向きAB R1）で、各テスト半期より前のデータだけから B1系の変種・対戦歴の重み・差し替え範囲を選び直すと、前向き期間（2024年前半〜2026年後半、5,191R）は **357的中 / 6.88% / 回収率88.32% / 0頭絡み470**。同じ期間の基準は **362的中 / 6.97% / 96.59% / 532**。**的中 −5、回収率 −8.27pt** で基準を下回った。的中の半期勝敗は **3勝3敗**。
- 12月28日に通算で選んだ固定ルールは、同じ前向き期間で A+B が **377的中（+15）/ 99.34%（+2.75pt）/ 0頭507（−25）**、A+B+C が **380的中（+18）/ 101.86%（+5.27pt）**。ただし結果を見た後に選んだ切り方をそのまま当てた参考値で、選択バイアスを含む。
- 前向きの選択は、6半期のどれでも「B1＋対戦歴 combo_rank_margin（≤3歳0.2・≥4歳平場0.1・重賞0）を乾馬場だけ」を選ばなかった。前期間で的中増が最大になるのは別の対戦歴設定（的中は増えるが0頭絡みを大きく減らすタイプ）で、それがテスト半期で崩れた。
- 補助的に、固定構成そのものを「前期間で的中・回収率がともに基準以上なら採用、そうでなければ基準」とする判定を後から当てると、**B1単独は6半期すべてで採用され、前向き期間 +12的中 / +1.42pt**。A+B は3半期だけ採用で +9的中 / +1.74pt、B（乾馬場の対戦歴）単独は2025年前半以降ずっと不採用で +1的中 / −3.32pt。この補助分析は結果を見た後に追加したもので、固定構成自体も全期間を見て選ばれているので、前向き選択の代わりにはならない。
- したがって、**「B1＋乾馬場の対戦歴」を組み合わせとして本番候補にする根拠は、前向きでは確認できなかった。** 残るのは B1 単独の小さな上積み（≤3歳のみ）で、これも回収率の改善は偶然の範囲を否定できない。

## 1. 再現確認

保存BOXの差し替えで12月28日の数字を完全再現した（組み合わせは B1 のBOXを置き、乾馬場では対戦歴のBOXで上書き、雨帯では案CのBOXで上書き）。

| 構成 | 通算 的中 / 回収率 / 0頭絡み |
| --- | --- |
| 基準 H_prev_all3 | 456 / 89.21% / 691 |
| A: B1全体 | 471 / 91.82% / 686 |
| B: 対戦歴 乾のみ | 473 / 91.18% / 663 |
| A+B | 480 / 93.36% / 655 |
| A+B+C | 484 / 93.84% / 656 |

## 2. 前向き検証の設計（結果を見る前に固定）

` + "`preregistered_rule.md`" + """ に保存。

- 拡張窓。テスト半期は 2024年前半・2024年後半・2025年前半・2025年後半・2026年前半・2026年後半（12月21日まで）。選択には各テスト半期より前の全レースだけを使う。
- 候補空間: A枠 = 連続水分検証の保存候補14変種（B1含む）× 差し替え範囲16通り（全体・3層・3水分帯・3層×3水分帯）＋使わない。B枠 = 対戦歴の保存候補307設定（特徴4種×重み×ゲート、層別重み含む）× 16通り＋使わない。A枠を先に置き、B枠の範囲はB枠で上書き。参考の AB+C は、前向きABで選んだ構成の上に案C系226変種×16通りを足すかを同じ条件で選ぶ。
- 主ルール R1: 前期間で的中数 ≥ 基準 かつ 回収率 ≥ 基準 の構成のうち、的中増が最大のもの。同点は回収率 → 0頭絡みの少なさ → 単純さ → 名前順。なければ基準のまま。
- 補助ルール R2（的中 ≥ 基準のうち回収率最大）、R3（的中差率＋回収率差の和が最大）。

### 前向きで選ばれた構成

| テスト半期 | R1（主） | R2 | R3 | AB+C（参考、R1） |
| --- | --- | --- | --- | --- |
| 2024年前半 | 対戦歴 rank_recent_win 層別(0.6/0.4/0) multi を全体 | C3_cont_m_forced_alpha@≤3歳×雨 ＋ margin_recent_time 層別@乾 | C3_cont_m_forced_alpha@≤3歳×雨 ＋ combo_rank_margin w=−0.3 multi@≥4歳平場 | R1 ＋ ramp_est_m01.5_m12.2@≤3歳×乾 |
| 2024年後半 | 同上 rank_recent_win 全体 | combo_rank_margin 層別(0.4/−0.1/0) cov50 全体 | 同左 | 同上 |
| 2025年前半 | 対戦歴 rank_recent_win 層別(0.6/0.6/0) multi を全体 | C3_band4_onehot_only_forced_alpha@全体 ＋ rank_recent_rank 層別@雨 | 同左 | R1 ＋ ramp_est_m01.5_m12.2@≤3歳×乾 |
| 2025年後半 | C3_band4_onehot_only_forced_alpha@全体 ＋ rank_recent_win 層別@雨 | C3_cont_m_forced_alpha@全体 ＋ rank_recent_rank 層別@雨 | 同左 | R1と同じ（C追加なし） |
| 2026年前半 | B1@全体 ＋ margin_recent_time 層別(0.4/0.3/0) multi@雨 | C3_cont_m_forced_alpha@全体 ＋ rank_recent_rank 層別@雨 | B1@全体 ＋ rank_recent_win w=−0.3 cov50@乾 | R1と同じ |
| 2026年後半 | B1@全体 ＋ margin_recent_time 層別(−0.02/0.6/0) cov50@≥4歳平場×乾 | C3_cont_m_forced_alpha@全体 ＋ rank_recent_rank 層別@雨 | B1@全体 ＋ rank_recent_win w=−0.3 cov50@乾 | R1 ＋ ramp_est_m01.8_m12.3@≤3歳×雨 |

B1 が前向きに選ばれたのは2026年前半・2026年後半の2回だけ。対戦歴 combo_rank_margin の層別(0.2/0.1/0)を乾馬場だけで使う形は一度も選ばれていない。詳細は ` + "`forward_selections.csv`" + """。

## 3. 前向き期間の通算（2024年前半〜2026年後半、5,191R）

| 系列 | 的中 | 的中率 | 回収率 | 0頭絡み | 的中差 | 回収率差 | 0頭差 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 基準 H_prev_all3 | 362 | 6.97% | 96.59% | 532 | ― | ― | ― |
| 前向きAB R1（主） | 357 | 6.88% | 88.32% | 470 | −5 | −8.27pt | −62 |
| 前向きAB+C R1（参考） | 358 | 6.90% | 94.34% | 479 | −4 | −2.26pt | −53 |
| 前向きAB R2（補助） | 337 | 6.49% | 84.92% | 516 | −25 | −11.67pt | −16 |
| 前向きAB R3（補助） | 355 | 6.84% | 93.32% | 526 | −7 | −3.28pt | −6 |
| 固定 A: B1全体（参考・事後選択） | 374 | 7.20% | 98.02% | 525 | +12 | +1.42pt | −7 |
| 固定 B: 対戦歴 乾のみ（参考・事後選択） | 373 | 7.19% | 98.84% | 516 | +11 | +2.24pt | −16 |
| 固定 A+B（参考・事後選択） | 377 | 7.26% | 99.34% | 507 | +15 | +2.75pt | −25 |
| 固定 A+B+C（参考・事後選択） | 380 | 7.32% | 101.86% | 509 | +18 | +5.27pt | −23 |

前向きで残ったのは0頭絡みの減少（R1 −62）だけで、的中と回収率は残らなかった。0頭絡みが減っても的中は増えていないので、買い目の改善ではなく、当たりに絡まない方向へ買い目が動いた状態に近い。

2023〜2024年はB1の係数が学習内（連続水分検証の報告どおり、2025年以前は2023〜2024年学習モデル）なので、B1が学習外になる2025年前半以降（3,403R）だけでも見た。基準 271的中 / 105.82% / 0頭342 に対し、固定A 279（+8）/ 108.91%、固定A+B 284（+13）/ 114.96%、前向きAB R1 258（−13）/ 99.88%。結論は変わらない。

## 4. 半期ごとの勝敗

的中数で判定（回収率は別に数える）。

| 系列 | 2024年前半 | 2024年後半 | 2025年前半 | 2025年後半 | 2026年前半 | 2026年後半 | 的中 勝-分-敗 | 回収率 勝-分-敗 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 前向きAB R1 | 勝(+2) | 勝(+6) | 負(−2) | 負(−14) | 負(−1) | 勝(+4) | 3-0-3 | 2-0-4 |
| 前向きAB+C R1 | 勝(+5) | 勝(+4) | 負(−1) | 負(−14) | 負(−1) | 勝(+3) | 3-0-3 | 4-0-2 |
| 前向きAB R2 | 負(−3) | 勝(+5) | 負(−1) | 負(−5) | 負(−4) | 負(−17) | 1-0-5 | 1-0-5 |
| 前向きAB R3 | 負(−6) | 勝(+5) | 負(−1) | 負(−5) | 勝(+1) | 負(−1) | 2-0-4 | 2-0-4 |
| 固定 A: B1全体 | 分(±0) | 勝(+4) | 勝(+1) | 分(±0) | 勝(+4) | 勝(+3) | 4-2-0 | 5-0-1 |
| 固定 B: 対戦歴 乾のみ | 勝(+1) | 分(±0) | 勝(+2) | 勝(+1) | 勝(+1) | 勝(+6) | 5-1-0 | 5-0-1 |
| 固定 A+B | 勝(+1) | 勝(+1) | 勝(+2) | 分(±0) | 勝(+4) | 勝(+7) | 5-1-0 | 3-0-3 |
| 固定 A+B+C | 分(±0) | 勝(+5) | 勝(+3) | 勝(+1) | 勝(+3) | 勝(+6) | 5-1-0 | 5-0-1 |

固定ルールは的中では負けがないが、固定A+Bの回収率は2024年後半 −20.13pt、2025年前半 −0.27pt、2025年後半 −0.16pt と3半期で負けている。固定A+Bの前向き期間の +15的中のうち +7 は2026年後半の1半期に集中している。

## 5. 半期ごとの内訳
"""
mid = t.split('### 層')[0]
layers = "\n## 6. 層別・水分帯別（前向き期間通算）\n\n### 層\n" + t.split('### 層\n')[1]
tail = """

要点:
- 固定A（B1）の +12的中はすべて ≤3歳（+12、回収率 +2.52pt）。≥4歳平場・重賞は不変。
- 固定B（乾馬場の対戦歴）は ≤3歳で +9的中だが回収率 −3.67pt、≥4歳平場で +2的中・回収率 +10.25pt。≤3歳では的中が増えても回収率は下がる。
- 固定A+B は ≤3歳 +13的中・回収率 −2.78pt、≥4歳平場 +2的中・回収率 +10.25pt。≥4歳平場の回収率改善は2026年後半（≥4歳平場 +70.36pt）に大きく依存する。
- 前向きAB R1 は ≤3歳 −3的中・−10.28pt、≥4歳平場 −2的中・−5.87pt で、どの層でも改善していない。
- 水分帯では、固定A+B の乾 <1.8% が +11的中 / +4.32pt、雨 1.8〜2.9% が +4的中 / +1.22pt。前向きAB R1 は乾 ±0的中 / −11.84pt、雨 −6的中 / −5.48pt。

## 7. 偶然でこうなる確率の目安

| 系列 | 前向き期間 的中差 | 開催日ブートストラップ 的中差95%区間 | 的中差≤0の割合 | 回収率差95%区間 | 回収率差≤0の割合 | 的中の符号検定（片側） |
| --- | ---: | --- | ---: | --- | ---: | ---: |
"""
c = pd.read_csv('chance_diagnostics.csv', encoding='utf-8-sig')
for _, x in c.iterrows():
    tail += f"| {x.series} | {int(x.oos_d_hits):+d} | [{x.boot_day_d_hits_p025:+.0f}, {x.boot_day_d_hits_p975:+.0f}] | {x.boot_day_p_d_hits_le0:.3f} | [{x.boot_day_d_roi_p025:+.2f}, {x.boot_day_d_roi_p975:+.2f}]pt | {x.boot_day_p_d_roi_le0:.3f} | {x.sign_hits_p_one_sided:.3f}（{int(x.sign_hits_W)}勝{int(x.sign_hits_L)}敗） |\n"
tail += """
- 半期は6つしかないので符号検定の検出力は低い。固定ルールの的中 5勝0敗でも p=0.031 だが、これは事後選択を含む系列の値。
- 固定ルールは的中差で改善方向だが、回収率差の区間はすべて0をまたぐ。回収率の改善は偶然と区別できない。
- 前向きR1は的中差・回収率差とも区間の中心がマイナス側。

## 8. 補助分析（結果を見た後に追加）: 固定構成を前期間の条件で採用するか判定

各テスト半期より前のデータで、その固定構成が主ルールR1の条件（的中数・回収率がともに基準以上）を満たすときだけ採用し、満たさなければ基準のままにした。構成自体は全期間を見て選ばれているので、選択バイアスは完全には外れない。

| 固定構成 | 2024年前半 | 2024年後半 | 2025年前半 | 2025年後半 | 2026年前半 | 2026年後半 | 前向き期間 的中差 / 回収率差 / 0頭差 | 開催日ブートストラップ 的中差≤0の割合 |
| --- | --- | --- | --- | --- | --- | --- | --- | ---: |
| A: B1全体 | 採用 | 採用 | 採用 | 採用 | 採用 | 採用 | +12 / +1.42pt / −7 | 0.016 |
| B: 対戦歴 乾のみ | 採用 | 採用 | 基準 | 基準 | 基準 | 基準 | +1 / −3.32pt / −5 | 0.454 |
| A+B | 採用 | 採用 | 基準 | 基準 | 基準 | 採用 | +9 / +1.74pt / −16 | 0.068 |
| A+B+C | 採用 | 採用 | 基準 | 基準 | 基準 | 採用 | +11 / +2.41pt / −11 | 0.048 |

B と A+B が2025年前半〜2026年前半に不採用になったのは、前期間の回収率が基準を下回っていたため（例: 2026年前半の前期間で A+B は +13的中だが回収率 −0.48pt）。的中は前期間でも増えていたが、回収率の条件で落ちた。

## 9. 注意点

- 水分帯は12月28日監査と同じく ` + "`baseline_race_outcomes.csv`" + """ の band で、NAR公式の当日測定水分に基づく。B1 の馬別帯別成績と案C の ramp_off も公式当日測定水分を使う。当日の公式水分が発走前にどこまで公表されているかは、今回確認していない。発走前に使えないなら、乾馬場・雨帯の切り分け自体が発走前情報だけで再現できるかを別に確かめる必要がある。
- 前向き選択の候補空間は広く（A枠71通り × B枠4,295通り程度）、R1は前期間の的中増を最大化するので、的中は増えるが回収率が低い対戦歴設定を拾いやすかった。ルールを変えた R2・R3 でも前向き期間は基準を下回ったので、ルール固有の失敗とは言い切れない。
- B1 の保存BOXは2023〜2024年が学習内。

## 10. 保全と保護ファイル

- 保護モデル3ファイル（` + "`validations/pipeline_deploy_20261228/repo/frontend/src/data/`" + """）の sha256 は作業前後で一致。
  - ` + "`learned_model.json`" + `: ` + "`e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893`" + `
  - ` + "`learned_model_y_signals_p9.json`" + `: ` + "`5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3`" + `
  - ` + "`learned_model_rain.json`" + `: ` + "`470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b`" + `
- ` + "`validations/`" + """ 配下の既存 19,089 ファイルは、作業前後でパス・サイズ・更新時刻が完全一致（削除・上書きなし）。
- 本番、main、gh-pages には触れていない。

## salvage候補

1. **B1単独（≤3歳のみ）**: 固定でも補助の採用判定でも前向き期間 +12的中 / +1.42pt / 0頭 −7、2025年前半以降でも +8的中 / +3.09pt。的中は半期で負けなし（4勝2分）。ただし回収率差のブートストラップ区間は [−2.65, +5.09]pt で0をまたぎ、2024年前半は −8.03pt。**小さく残るが、回収率の改善は確認できない。** 本番投入ではなく、シャドー運用で前向きに記録する対象。
2. **乾馬場の対戦歴**: 固定なら前向き期間 +11的中だが、前期間の回収率条件では2025年前半以降ずっと不採用になり、採用判定付きでは +1的中 / −3.32pt。≤3歳では回収率 −3.67pt。**単独の買い目変更としては残らない。** 0頭絡みの減少（前向き期間 −16）は補助指標としての用途が残る。
3. **A+B の ≥4歳平場×乾**: +2的中 / +19.83pt / 0頭 −8。ただし2026年後半に偏っており、単独では根拠が弱い。記録だけしておく。
4. **前向き選択が拾った0頭絡み減少**: 前向きAB R1 は0頭絡み −62 だが的中 −5・回収率 −8.27pt。買い目には使えないが、0頭絡みを避ける危険判定の補助としては検討余地がある。

## 次にすべきこと（提案）

1. B1単独を、12月22日以降の新しいレース（12月28日〜30日など、保存済みの結果がある範囲）でシャドー評価し、前向きの記録を増やす。今回の前向き期間の外なので、本当の意味での未使用データになる。
2. 乾馬場・雨帯の判定を、公式当日水分ではなく発走前に使える水分（前日までの推定や保存済みの予測値）で置き換えた場合に、B1 の上積みが残るかを保存済み出力で確認する。
3. 「B1＋乾馬場の対戦歴」の組み合わせは、本番候補から外して記録扱いにする。
"""
with open('report.md', 'x', encoding='utf-8') as f:
    f.write(head + mid + layers + tail)
print('written')
`;
await writeFile({path: "/home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101/build_report.py", contents: py});
const r = await shell({command: "cd /home/workdir/banma-hyo/validations/forward_check_b1_h2h_20270101 && rm -f _report_template.md && python3 build_report.py && grep -n '^## ' report.md && wc -c report.md && date", description: "Build report.md"});
console.log(r.stdout, r.stderr);