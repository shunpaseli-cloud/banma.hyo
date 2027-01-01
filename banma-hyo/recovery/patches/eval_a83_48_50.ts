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