import { members } from "bot/lsp";
import { read, shell } from "bot/box";
console.log(await members({module:"bot/support"}));
const r = await shell({command:"cd /home/workdir/banma-hyo && ls -la ops ops/prod ops/lib shadow_records validations/h2_penalty_frozen_20270101_grokbot && cat validations/h2_penalty_frozen_20270101_grokbot/README_shadow.md"});
console.log(r.stdout, r.stderr);
;
import { checkSubscriptionUsage } from "bot/support";
console.log(await checkSubscriptionUsage());
const r2 = await shell({command:"cd /home/workdir/banma-hyo && cat ops/run_prod_prediction_save.sh ops/run_shadow_settle.sh ops/lib/common.sh ops/README.md && find shadow_records -maxdepth 3 -type d | sort && ls -la ops/added_shadows_20270101 && awk '{print}' ops/protected_before.sha256 | grep -E '/(learned_model.json|learned_model_y_signals_p9.json|learned_model_rain.json)$' | while read h f; do sha256sum \"$f\"; done | sort -u -k1,1 | head -20"});
console.log(r2.stdout, r2.stderr);
;
const [a, b, c] = await Promise.all([
read({path:"/home/workdir/banma-hyo/ops/prod/added_shadows_save.py"}),
read({path:"/home/workdir/banma-hyo/ops/prod/added_shadows_settle.py"}),
read({path:"/home/workdir/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/shadow_rule.py"})
]);
console.log(a.content);
console.log("===== SETTLE =====\n", b.content);
console.log("===== H2 =====\n", c.content);
;
console.log(c.content.split('\n').slice(0, 150).join('\n'));
console.log("=====LINES=====");
for (const [n,f] of [["save",a],["settle",b],["h2",c]] as const) {
 f.content.split('\n').forEach((l,i)=>{ if (/^(def |class |if |[A-Z_]+\s*=)/.test(l)) console.log(n, i+1, l.slice(0,140)); });
}
;
function lines(f: {content:string}, s:number, e?:number) { return f.content.split('\n').slice(s-1,e).map((l,i)=>`${s+i}: ${l}`).join('\n'); }
console.log(lines(c,151));
console.log("===== SAVE =====");
console.log(lines(a,240));
;
console.log(lines(a,288,366));
;
console.log(lines(b,1,99));
;
console.log(lines(b,100,195));
;
console.log(lines(a,70,24+70));
console.log(lines(a,238,52+238));
;
const rr = await shell({command:`cd /home/workdir/banma-hyo
cat ops/added_shadows_20270101/protected_before.sha256 ops/added_shadows_20270101/integrate_wrappers.py ops/added_shadows_20270101/verify_dryrun.py
ls -la shadow_records/prod_backfill_20261228_30/days/20261228/ shadow_records/prod_backfill_20261228_30/days/20261228/prod shadow_records/_dryrun/added_shadows_20270101/backfill shadow_records/_dryrun/live_test_20270101
cat shadow_records/prod_backfill_20261228_30/days/20261228/prod/manifest.json
head -3 shadow_records/prod_backfill_20261228_30/days/20261228/prod/races.csv validations/h2_penalty_frozen_20270101_grokbot/shadow_out/20261228/s0.5/boxes.csv
cat validations/h2_penalty_frozen_20270101_grokbot/frozen_rule.json
`});
console.log(rr.stdout,rr.stderr);
;
const r3 = await shell({command:`cd /home/workdir/banma-hyo
rg -n "add_argument|shadow_records|/ 'prod'|def main|BANMA_PROD_EXTRA" ops/prod/prod_predict.py | cut -c1-260
echo '--- manifests'
for d in shadow_records/prod_backfill_20261228_30/days/2026122[89]/prod shadow_records/prod_backfill_20261228_30/days/20261230/prod shadow_records/_dryrun/prod/20261228 shadow_records/_dryrun/live_test_20270101/prod/20270102; do echo $d; ls $d | tr '\\n' ' '; echo; python3 -c 'import json,sys; m=json.load(open(sys.argv[1])); print({k:v for k,v in m.items() if not isinstance(v,(dict,list))})' $d/manifest.json; done
echo '--- results'
find shadow_records -name '*official_results*' -o -name 'ledger.csv' | sort
head -3 shadow_records/prod_backfill_20261228_30/days/20261228/prod/races.csv validations/h2_penalty_frozen_20270101_grokbot/shadow_out/20261228/s0.5/boxes.csv
`});
console.log(r3.stdout,r3.stderr);
;
const r4 = await shell({command:`cd /home/workdir/banma-hyo
sed -n '1,40p;188,250p' ops/prod/prod_predict.py | cut -c1-400
echo '--- settle'
cat ops/prod/settle.py | cut -c1-350
`});
console.log(r4.stdout,r4.stderr);
;
const p = await read({path:"/home/workdir/banma-hyo/ops/prod/prod_predict.py",offset:198,limit:65});
console.log(p.content);
;
const r5 = await shell({command:`cd /home/workdir/banma-hyo
set -e
mkdir ops/added_shadows_h2_20270101 ops/added_shadows_h2_20270101/originals ops/added_shadows_h2_20270101/originals/prod
cp -p ops/prod/added_shadows_save.py ops/prod/added_shadows_settle.py ops/added_shadows_h2_20270101/originals/prod/
cp -p ops/run_prod_prediction_save.sh ops/run_shadow_settle.sh ops/added_shadows_h2_20270101/originals/
cd ops/work/main_ro/frontend/src/data
sha256sum /home/workdir/banma-hyo/ops/work/main_ro/frontend/src/data/learned_model.json /home/workdir/banma-hyo/ops/work/main_ro/frontend/src/data/learned_model_y_signals_p9.json /home/workdir/banma-hyo/ops/work/main_ro/frontend/src/data/learned_model_rain.json > /home/workdir/banma-hyo/ops/added_shadows_h2_20270101/protected_before.sha256
cd /home/workdir/banma-hyo
find shadow_records -type f -print0 | sort -z | xargs -0 sha256sum > ops/added_shadows_h2_20270101/shadow_records_before.sha256
sha256sum validations/h2_penalty_frozen_20270101_grokbot/{shadow_rule.py,frozen_rule.json,README_shadow.md} data_dig_lambda2/outputs/a_history_2019_2022_v2.csv > ops/added_shadows_h2_20270101/h2_sources_before.sha256
cat ops/added_shadows_h2_20270101/h2_sources_before.sha256
rg -n "add_argument|official_results|def judge|def settle" ops/prod/settle.py | cut -c1-300
head -4 shadow_records/_dryrun/settle/ledger.csv
sed -n '1,25p' behavior_norms.md
`});
console.log(r5.stdout,r5.stderr);
;
const p2 = await read({path:"/home/workdir/banma-hyo/ops/prod/prod_predict.py",offset:263,limit:100});
console.log(p2.content);
const s2 = await read({path:"/home/workdir/banma-hyo/ops/prod/settle.py",offset:1,limit:100});
console.log(s2.content);
;
const g = await shell({command:`cd /home/workdir/banma-hyo
rg -n "print\\(json.dumps" ops/prod/prod_predict.py | cut -c1-500
sed -n '1,70p' ops/prod/settle.py | cut -c1-300
rg -n "run_prod_prediction_save|added_shadows_save|added_shadows_settle" ops --glob '!**/work/**' --glob '!**/cache/**' -l
cut -d, -f5 shadow_records/prod_backfill_20261228_30/days/*/prod/races.csv | sort | uniq -c
python3 - <<'PY'
import json,glob
for p in sorted(glob.glob('/home/workdir/banma-hyo/validations/h2_penalty_frozen_20270101_grokbot/shadow_out/*/*/boxes.json')):
 m=json.load(open(p))['meta'];print(p.split('shadow_out/')[1],m['prod_dir'],m['races'],m['changed'],m['not_reproduced'])
PY
`});
console.log(g.stdout,g.stderr);
;
console.log((await read({path:"/home/workdir/banma-hyo/ops/prod/prod_predict.py",offset:308,limit:12})).content);
;
console.log((await read({path:"/home/workdir/banma-hyo/ops/prod/prod_predict.py",offset:298,limit:11})).content);
;
import { writeFile } from "bot/box";

const helper = String.raw`#!/usr/bin/env python3
"""H2減点のみの固定ルールを、無変更のshadow_rule.pyから呼び出して保存する。"""
import sys, os, json, pathlib, subprocess, io, csv
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from added_shadows_save import ROOT, OPS, LAYERS, now, rcsv, wcsv, box, bstr, sha, band, start

H2DIR = ROOT / 'validations/h2_penalty_frozen_20270101_grokbot'
H2KINDS = {'h2_penalty_s050': 0.5, 'h2_penalty_s025': 0.25}
FROZEN_SHA256 = '641cd19a38ccb799dfab49773e6585418592c35897e887467c75449045aec860'
SCRIPT_SHA256 = '3714590c579c921ad649b749a7e4875588aae0603044feecefc203c9074e8671'
HISTORY = ROOT / 'data_dig_lambda2/outputs/a_history_2019_2022_v2.csv'
HISTORY_SHA256 = 'c8de9831eca662d38793d442629a018bb9b4d27f45bce583525a511945379da5'

def exclusive_copy(src, dst):
    with open(dst, 'xb') as f:
        f.write(pathlib.Path(src).read_bytes())
    if sha(src) != sha(dst):
        raise RuntimeError(f'コピー後のsha256が一致しない: {dst}')

def save_h2(c, kind):
    dest = c.out / kind / c.DN
    if dest.exists():
        return {'status': 'already_saved', 'dir': str(dest)}
    t = now()
    eligible = [r for r in c.races if c.mode != 'live' or t < start(c.D, r)]
    if not eligible:
        return {'status': 'all_started_no_save', 'date': c.D}
    checks = {
        H2DIR / 'frozen_rule.json': FROZEN_SHA256,
        H2DIR / 'shadow_rule.py': SCRIPT_SHA256,
        HISTORY: HISTORY_SHA256,
    }
    for p, expected in checks.items():
        if sha(p) != expected:
            raise RuntimeError(f'{p} のsha256が組み込み時と異なる')
    inputs = ['races.csv', 'horses.csv', 'rows.json', 'manifest.json']
    for f in inputs:
        if not (c.prod / f).is_file():
            raise RuntimeError(f'本番保存の入力がない: {c.prod / f}')
    before = {f: sha(c.prod / f) for f in inputs}
    strength = H2KINDS[kind]
    stamp = t.strftime('%Y%m%d_%H%M%S_%f')
    archive = OPS / 'cache/h2_shadows' / c.mode / c.DN / f'{kind}_{stamp}'
    archive.mkdir(parents=True, exist_ok=False)
    cmd = [sys.executable, str(H2DIR / 'shadow_rule.py'), c.D, '--strength', f'{strength:g}',
           '--prod-dir', str(c.prod), '--out', str(archive)]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', TZ='Asia/Tokyo')
    p = subprocess.run(cmd, cwd=str(H2DIR), env=env, capture_output=True, text=True, timeout=600)
    with open(archive / 'run.log', 'x', encoding='utf-8') as f:
        f.write(p.stdout + p.stderr)
    if p.returncode:
        raise RuntimeError(f'H2 shadow_rule.py failed: {p.stderr[-2000:]} {p.stdout[-1000:]}')
    rawdir = archive / c.DN / f's{strength:g}'
    meta_doc = json.loads((rawdir / 'boxes.json').read_text(encoding='utf-8'))
    meta = meta_doc['meta']
    if (meta.get('date') != c.D or float(meta['strength']) != strength
        or pathlib.Path(meta['prod_dir']).resolve() != c.prod.resolve()
        or meta.get('frozen_rule_sha256') != FROZEN_SHA256
        or meta.get('history_sha256') != HISTORY_SHA256):
        raise RuntimeError('H2出力の日付・強さ・入力・固定ルールが一致しない')
    if before != {f: sha(c.prod / f) for f in inputs}:
        raise RuntimeError('H2計算中に本番保存の入力が変化した')
    for f in ['races.csv', 'horses.csv', 'rows.json']:
        if meta['prod_files_sha256'].get(f) != before[f]:
            raise RuntimeError(f'H2出力の入力sha256が一致しない: {f}')
    listing = rcsv(rawdir / 'boxes.csv')
    raw = {r['race_id']: r for r in listing}
    if len(listing) != len(raw) or set(raw) != {r['race_id'] for r in c.races}:
        raise RuntimeError('H2出力レースが本番保存と一致しない')

    rows = []
    for r in c.races:
        rid = r['race_id']; q = raw[rid]
        if r['layer'] not in LAYERS or q['layer'] != r['layer'] or q['date'] != c.D:
            raise RuntimeError(f'{rid}: H2出力の日付または層が一致しない')
        pb = box(r['box']); b = box(q['shadow_box'])
        if len(pb) != 3 or box(q['prod_box']) != pb:
            raise RuntimeError(f'{rid}: H2出力が本番BOXと一致しない')
        horses = {int(h['umaban']) for h in c.horses.get(rid, [])}
        if len(b) != 3 or not b <= horses:
            raise RuntimeError(f'{rid}: H2のBOXが不正')
        changed = b != pb
        rows.append({
            'date': c.D, 'race_id': rid, 'race_no': r['race_no'], 'post_time': r['post_time'],
            'race_name': r['race_name'], 'layer': r['layer'],
            'moisture_pre_start': r.get('moisture_model_pct', ''),
            'moisture_band': band(r.get('moisture_model_pct')),
            'decision': 'BOX変更' if changed else '本番3頭BOX',
            'prod_box': bstr(pb), 'box': bstr(b), 'points': 6, 'stake_yen': 600,
            'strength': f'{strength:g}', 'lam': q['lam'],
            'changed': int(changed), 'reproduced_at_s0': q['reproduced_at_s0'],
            'penalized_horses': q['penalized_horses'], 'h2_matched': q['h2_matched'],
            'note': q['note'],
        })

    final_t = now()
    skipped = [r['race_id'] for r in c.races if c.mode == 'live' and final_t >= start(c.D, r)]
    kept = [r for r in rows if r['race_id'] not in skipped]
    if not kept:
        return {'status': 'all_started_no_save', 'skipped_after_start': skipped, 'archive': str(archive)}

    tmp = c.out / kind / f'.{c.DN}.tmp_{stamp}'
    tmp.mkdir(parents=True, exist_ok=False)
    from added_shadows_save import commit
    try:
        keep_ids = {r['race_id'] for r in kept}
        for name in ['boxes.csv', 'horses.csv']:
            if not skipped:
                exclusive_copy(rawdir / name, tmp / name)
            else:
                data = rcsv(rawdir / name)
                with open(rawdir / name, encoding='utf-8-sig', newline='') as f:
                    cols = next(csv.reader(f))
                wcsv(tmp / name, [r for r in data if r['race_id'] in keep_ids], cols)
        if not skipped:
            exclusive_copy(rawdir / 'boxes.json', tmp / 'boxes.json')
        else:
            from added_shadows_save import wjson
            wjson(tmp / 'boxes.json', {
                'meta': {**meta, 'races': len(kept),
                         'changed': sum(r['changed'] for r in kept),
                         'not_reproduced': sum(str(r['reproduced_at_s0']) == '0' for r in kept)},
                'races': [r for r in meta_doc['races'] if r['race_id'] in keep_ids]})
        extra = {
            'strength': strength, 'lam': meta['lam'],
            'rule': 'H2減点のみ固定版。2019〜2021年の走歴による補正を、本番がBOXを決めているスコアへ適用。',
            'role': '固定ルール' if strength == 0.5 else '事後参考の別シャドー',
            'frozen_rule_sha256': FROZEN_SHA256, 'shadow_rule_sha256': SCRIPT_SHA256,
            'history_sha256': HISTORY_SHA256, 'prod_input_sha256': before,
            'source_archive': str(archive), 'command': cmd,
            'changed_races': sum(r['changed'] for r in kept),
            'not_reproduced': sum(str(r['reproduced_at_s0']) == '0' for r in kept),
            'caveat': '係数は研究用基準スコアで学習。reproduced_at_s0=0のレースは参考値。',
        }
        res = commit(c, kind, kept, tmp, extra)
        if res.get('status') == 'saved':
            res.update(changed_races=extra['changed_races'], not_reproduced=extra['not_reproduced'])
        if tmp.exists():
            os.rename(tmp, archive / 'not_saved')
        return res
    except Exception:
        if tmp.exists():
            os.rename(tmp, archive / 'failed')
        raise
`;
console.log(await writeFile({path:"/home/workdir/banma-hyo/ops/prod/h2_shadows.py",contents:helper}));
;
const patch1 = String.raw`from pathlib import Path
root=Path('/home/workdir/banma-hyo/ops')

def edit(rel, changes):
 p=root/rel
 s=p.read_text()
 for old,new in changes:
  if s.count(old)!=1: raise SystemExit(f'{rel}: expected one occurrence: {old!r}, got {s.count(old)}')
  s=s.replace(old,new)
 if p.suffix=='.py': compile(s,str(p),'exec')
 p.write_text(s)

edit('prod/added_shadows_save.py', [
("""usage: added_shadows_save.py --date YYYY-MM-DD [--mode live|dryrun] [--prod-dir DIR] [--out-root DIR] [--only graded|rain]""",
 """usage: added_shadows_save.py --date YYYY-MM-DD [--mode live|dryrun] [--prod-dir DIR] [--out-root DIR] [--only graded|rain|h2|h2_050|h2_025]"""),
("""ap.add_argument('--only', choices=['graded','rain'])""",
 """ap.add_argument('--only', choices=['graded','rain','h2','h2_050','h2_025'])"""),
("""    dry = (ROOT / 'shadow_records/_dryrun').resolve()""",
 """    if a.mode == 'dryrun' and not a.prod_dir and a.only in ('h2','h2_050','h2_025') and not (c.prod / 'races.csv').exists():
        backfill = ROOT / 'shadow_records/prod_backfill_20261228_30/days' / DN / 'prod'
        if backfill.exists(): c.prod = backfill.resolve()
    dry = (ROOT / 'shadow_records/_dryrun').resolve()"""),
("""    c.log = json.loads(MLOG.read_text())
    kinds = ['graded_conf_filter','rain_slow_4box'] if not a.only else ['graded_conf_filter' if a.only == 'graded' else 'rain_slow_4box']""",
 """    select = {'graded':['graded_conf_filter'], 'rain':['rain_slow_4box'],
              'h2':['h2_penalty_s050','h2_penalty_s025'], 'h2_050':['h2_penalty_s050'], 'h2_025':['h2_penalty_s025']}
    kinds = select[a.only] if a.only else ['graded_conf_filter','rain_slow_4box','h2_penalty_s050','h2_penalty_s025']
    log_error = None
    if any(k in ('graded_conf_filter','rain_slow_4box') for k in kinds):
        try: c.log = json.loads(MLOG.read_text())
        except Exception as e:
            if not any(k.startswith('h2_') for k in kinds): raise
            log_error = e"""),
("""            try: out[k] = run(c,k)
            except Exception as e:""",
 """            try:
                if k in ('h2_penalty_s050','h2_penalty_s025'):
                    from h2_shadows import save_h2
                    out[k] = save_h2(c,k)
                else:
                    if log_error is not None: raise log_error
                    out[k] = run(c,k)
            except Exception as e:"""),
])

edit('run_prod_prediction_save.sh',[
("""  ADDED=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/added_shadows_save.py" --date "$D" --mode live 2>>"$LOG"); ADDED_RC=$?""",
 """  # H2減点のみ（強さ0.5・0.25）も同じ処理で保存する。入力は今回の本番保存が報告したフォルダ。
  PROD_SAVED="/home/workdir/banma-hyo/shadow_records/prod/${D//-/}"
  REPORTED=$(printf '%s\\n' "$OUT" | PYTHONDONTWRITEBYTECODE=1 python3 -c '
import sys,json
for line in reversed(sys.stdin.read().splitlines()):
 try: d=json.loads(line)
 except ValueError: continue
 if isinstance(d,dict) and d.get("dir"):
  print(d["dir"]); break
')
  if [ -n "$REPORTED" ] && [ "$(readlink -f "$REPORTED")" != "$(readlink -f "$PROD_SAVED")" ]; then
    echo "本番保存が報告したパスが異なるため追加の影を保存しない: $REPORTED" | tee -a "$LOG" >&2
    if [ "$RC" -eq 0 ]; then RC=10; fi
    exit "$RC"
  fi
  ADDED=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/added_shadows_save.py" --date "$D" --mode live --prod-dir "${REPORTED:-$PROD_SAVED}" 2>>"$LOG"); ADDED_RC=$?"""),
])
`;
console.log(await writeFile({path:"/home/workdir/banma-hyo/ops/added_shadows_h2_20270101/patch_save.py",contents:patch1}));
const pr=await shell({command:"cd /home/workdir/banma-hyo && python3 ops/added_shadows_h2_20270101/patch_save.py && bash -n ops/run_prod_prediction_save.sh"});
console.log(pr.stdout,pr.stderr);
;
import { writeFile as wf2 } from "bot/box";
const lines1 = [
"from pathlib import Path",
"root=Path('/home/workdir/banma-hyo/ops')",
"",
"def edit(rel, changes):",
" p=root/rel",
" s=p.read_text()",
" for old,new in changes:",
"  if s.count(old)!=1: raise SystemExit(rel+': expected one occurrence: '+repr(old))",
"  s=s.replace(old,new)",
" if p.suffix=='.py': compile(s,str(p),'exec')",
" p.write_text(s)",
"",
"edit('prod/added_shadows_save.py', [",
String.raw`("--only graded|rain""", "--only graded|rain|h2|h2_050|h2_025""")`.replace("--only graded|rain", "--only graded|rain"),
]);
console.log("discard");

;
import { writeFile as wf3 } from "bot/box";
const saveEdits: [string,string][] = [
["--only graded|rain", "--only graded|rain|h2|h2_050|h2_025"],
["ap.add_argument('--only', choices=['graded','rain'])", "ap.add_argument('--only', choices=['graded','rain','h2','h2_050','h2_025'])"],
["    dry = (ROOT / 'shadow_records/_dryrun').resolve()", [
"    if a.mode == 'dryrun' and not a.prod_dir and a.only in ('h2','h2_050','h2_025') and not (c.prod / 'races.csv').exists():",
"        backfill = ROOT / 'shadow_records/prod_backfill_20261228_30/days' / DN / 'prod'",
"        if backfill.exists(): c.prod = backfill.resolve()",
"    dry = (ROOT / 'shadow_records/_dryrun').resolve()"].join('\n')],
[["    c.log = json.loads(MLOG.read_text())",
"    kinds = ['graded_conf_filter','rain_slow_4box'] if not a.only else ['graded_conf_filter' if a.only == 'graded' else 'rain_slow_4box']"].join('\n'),
[
"    select = {'graded':['graded_conf_filter'], 'rain':['rain_slow_4box'],",
"              'h2':['h2_penalty_s050','h2_penalty_s025'], 'h2_050':['h2_penalty_s050'], 'h2_025':['h2_penalty_s025']}",
"    kinds = select[a.only] if a.only else ['graded_conf_filter','rain_slow_4box','h2_penalty_s050','h2_penalty_s025']",
"    log_error = None",
"    if any(k in ('graded_conf_filter','rain_slow_4box') for k in kinds):",
"        try: c.log = json.loads(MLOG.read_text())",
"        except Exception as e:",
"            if not any(k.startswith('h2_') for k in kinds): raise",
"            log_error = e"].join('\n')],
["            try: out[k] = run(c,k)",
[
"            try:",
"                if k in ('h2_penalty_s050','h2_penalty_s025'):",
"                    from h2_shadows import save_h2",
"                    out[k] = save_h2(c,k)",
"                else:",
"                    if log_error is not None: raise log_error",
"                    out[k] = run(c,k)"].join('\n')]
];

const wrapperOld = '  ADDED=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/added_shadows_save.py" --date "$D" --mode live 2>>"$LOG"); ADDED_RC=$?';
const wrapperNew = [
'  # H2減点のみ（強さ0.5・0.25）も同じ処理で保存する。入力は今回の本番保存が報告したフォルダ。',
'  PROD_SAVED="/home/workdir/banma-hyo/shadow_records/prod/${D//-/}"',
"  REPORTED=$(printf '%s\\n' \"$OUT\" | PYTHONDONTWRITEBYTECODE=1 python3 -c '",
'import sys,json',
'for line in reversed(sys.stdin.read().splitlines()):',
' try: d=json.loads(line)',
' except ValueError: continue',
' if isinstance(d,dict) and d.get("dir"):',
'  print(d["dir"]); break',
"')",
'  if [ -n "$REPORTED" ] && [ "$(readlink -f "$REPORTED")" != "$(readlink -f "$PROD_SAVED")" ]; then',
'    echo "本番保存が報告したパスが異なるため追加の影を保存しない: $REPORTED" | tee -a "$LOG" >&2',
'    if [ "$RC" -eq 0 ]; then RC=10; fi',
'    exit "$RC"',
'  fi',
'  ADDED=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/added_shadows_save.py" --date "$D" --mode live --prod-dir "${REPORTED:-$PROD_SAVED}" 2>>"$LOG"); ADDED_RC=$?'
].join('\n');

function patchScript(data: Record<string, [string,string][]>) {
 return [
 'import json',
 'from pathlib import Path',
 "root=Path('/home/workdir/banma-hyo/ops')",
 'data=json.loads(' + '$$' + ')',
 ].join('\n').replace('$$', "'" + JSON.stringify(data).replace(/\\/g, '\\\\').replace(/'/g, "\\'") + "'") + '\n' + [
 'for rel, changes in data.items():',
 ' p=root/rel',
 ' s=p.read_text()',
 ' for old,new in changes:',
 '  if s.count(old)!=1: raise SystemExit(rel+": expected one occurrence: "+repr(old))',
 '  s=s.replace(old,new)',
 ' if p.suffix==".py": compile(s,str(p),"exec")',
 ' p.write_text(s)',
 ''
 ].join('\n');
}
await wf3({path:"/home/workdir/banma-hyo/ops/added_shadows_h2_20270101/patch_save.py",contents:patchScript({
 "prod/added_shadows_save.py":saveEdits,
 "run_prod_prediction_save.sh":[[wrapperOld,wrapperNew]]
})});
const pr1=await shell({command:"cd /home/workdir/banma-hyo && python3 ops/added_shadows_h2_20270101/patch_save.py && bash -n ops/run_prod_prediction_save.sh && cat ops/run_prod_prediction_save.sh"});
console.log(pr1.stdout,pr1.stderr);
;
import { writeFile as wf4 } from "bot/box";

const settleEdits: [string,string][] = [
["KINDS = {'graded_conf_filter':'shadow_graded_conf_filter','rain_slow_4box':'shadow_rain_slow_4box_hist'}",
 "KINDS = {'graded_conf_filter':'shadow_graded_conf_filter','rain_slow_4box':'shadow_rain_slow_4box_hist',\n         'h2_penalty_s050':'shadow_h2_penalty_s050','h2_penalty_s025':'shadow_h2_penalty_s025'}\nH2KINDS = ('h2_penalty_s050','h2_penalty_s025')"],
["for action in ['見送り','4頭BOX']:", "for action in ['見送り','4頭BOX','BOX変更']:"] ,
["        else:\n            row.update(slow=r['slow'],add4=r['add4'],add_umaban=r['add_umaban'])",
 "        elif kind in H2KINDS:\n            if len(b)!=3 or st!=600: raise ValueError(f'{rid}: H2は3頭BOX600円のみ')\n            row.update(strength=r['strength'],changed=r['changed'],reproduced_at_s0=r['reproduced_at_s0'],penalized_horses=r['penalized_horses'])\n        else:\n            row.update(slow=r['slow'],add4=r['add4'],add_umaban=r['add_umaban'])"],
];

const layerFn = [
"def append_h2_layers(root, D, kind, pending):",
"    # その日の確定済み全レースを層別に追記。後から確定したレースがあれば新しい版を追記する。",
"    detail=root/kind/'settle_ledger.csv'",
"    if not detail.exists(): return 0",
"    day=[r for r in rcsv(detail) if r['date']==D and r['system']==KINDS[kind]]",
"    if not day: return 0",
"    path=root/'settle'/'h2_layer_ledger.csv'",
"    previous=[r for r in rcsv(path) if r['date']==D and r['system']==KINDS[kind]] if path.exists() else []",
"    ids='|'.join(sorted(r['race_id'] for r in day))",
"    pend='|'.join(sorted(pending))",
"    if previous and previous[-1]['settled_race_ids']==ids and previous[-1]['pending_race_ids']==pend: return 0",
"    revision=int(previous[-1]['revision'])+1 if previous else 1",
"    out=[]; stamp=iso()",
"    for layer in ['total']+LAYERS:",
"        x=day if layer=='total' else [r for r in day if r['layer']==layer]",
"        s=agg(x); p=agg(x,'prod_')",
"        row={'date':D,'system':KINDS[kind],'layer':label(layer),'revision':revision,'settled_at':stamp}",
"        for k in ['races','hits','hit_rate_pct','stake_yen','return_yen','roi_pct','zero','zero_including_deadheat','roi_ex_top3_pct']:",
"            row[k]='' if s[k] is None else s[k]",
"        for k in ['hits','hit_rate_pct','stake_yen','return_yen','roi_pct','zero','zero_including_deadheat']:",
"            row['prod_'+k]='' if p[k] is None else p[k]",
"        row.update(changed_races=sum(int(r['changed']) for r in x),",
"                   not_reproduced=sum(str(r['reproduced_at_s0'])=='0' for r in x),",
"                   settled_race_ids=ids,pending_race_ids=pend)",
"        out.append(row)",
"    exists=path.exists() and path.stat().st_size>0",
"    path.parent.mkdir(parents=True,exist_ok=True)",
"    with open(path,'a',encoding='utf-8',newline='') as f:",
"        w=csv.DictWriter(f,fieldnames=list(out[0].keys()))",
"        if not exists:w.writeheader()",
"        w.writerows(out)",
"    return len(out)",
"",
"def main():"
].join('\n');

settleEdits.push(["def main():",layerFn]);
settleEdits.push([
"                rows,pending=settle_day(D,k,rcsv(root/k/DN/'races.csv'),official)",
[
"                saved=rcsv(root/k/DN/'races.csv')",
"                if k in H2KINDS:",
"                    sm=json.loads((root/k/DN/'manifest.json').read_text(encoding='utf-8'))",
"                    if sm.get('date')!=D or sm.get('kind')!=k: raise ValueError(f'{k}: 保存記録の日付または種類が一致しない')",
"                    if root==(ROOT/'shadow_records').resolve() and sm.get('mode')!='live': raise ValueError(f'{k}: 正式台帳へ試運転は精算できない')",
"                rows,pending=settle_day(D,k,saved,official)"
].join('\n')
]);
settleEdits.push([
"                doc['systems'][k]={'summary':summarize(rows),'pending_races':pending,'ledger_appended':added,'races':rows}",
[
"                layer_added=append_h2_layers(root,D,k,pending) if k in H2KINDS else 0",
"                doc['systems'][k]={'summary':summarize(rows),'pending_races':pending,'ledger_appended':added,'races':rows}",
"                if k in H2KINDS:",
"                    doc['systems'][k]['layer_ledger_appended']=layer_added",
"                    doc['systems'][k]['not_reproduced_races']=[r['race_id'] for r in rows if str(r['reproduced_at_s0'])=='0']"
].join('\n')
]);

const nightOld='# 2027年1月1日追加: 重賞自信度フィルタと雨帯×slow×4頭目（補う版）を実際の賭け金で精算。';
await wf4({path:"/home/workdir/banma-hyo/ops/added_shadows_h2_20270101/patch_settle.py",contents:patchScript({
 "prod/added_shadows_settle.py":settleEdits,
 "run_shadow_settle.sh":[[nightOld,nightOld+"\n# H2減点のみ（強さ0.5・0.25）も精算し、settle/ledger.csv と settle/h2_layer_ledger.csv に追記する。"]]
})});
const pr2=await shell({command:"cd /home/workdir/banma-hyo && python3 ops/added_shadows_h2_20270101/patch_settle.py && bash -n ops/run_shadow_settle.sh && git diff --no-index --stat ops/added_shadows_h2_20270101/originals/prod ops/prod || true"});
console.log(pr2.stdout,pr2.stderr);