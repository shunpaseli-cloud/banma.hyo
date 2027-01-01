import pathlib, difflib, ast, os
R=pathlib.Path('/home/workdir/banma-hyo')
O=R/'ops/added_shadows_h2lam1_20270101'
texts={f:(O/'originals/prod'/f).read_text() for f in ['h2_shadows.py','added_shadows_save.py','added_shadows_settle.py']}
orig=dict(texts)
def rep(f,a,b,count=1):
 n=texts[f].count(a)
 assert n==count,(f,a,n,count)
 texts[f]=texts[f].replace(a,b)

f='h2_shadows.py'
rep(f,"HISTORY = ROOT", """H2_LAM1DIR = ROOT / 'validations/baseline_backfill_2019_2022_lambda2/h2_lam1_shadow'
H2_LAM1_FROZEN_SHA256 = '640e94b66706136117185ed8a81c7d6d4a938280d039bba91c30ad5c813d4f81'
H2_LAM1_SCRIPT_SHA256 = 'dde62a7596e431073a662832ec6fde10746ae5b11b52ce42f913684236a2b403'
HISTORY = ROOT""")
rep(f,"H2KINDS = {'h2_penalty_s050': 0.5, 'h2_penalty_s025': 0.25}",
"H2KINDS = {'h2_penalty_s050': 0.5, 'h2_penalty_s025': 0.25, 'h2_lam1_s050': 0.5}")
a=texts[f].index('def save_h2')
head,body=texts[f][:a],texts[f][a:]
def repbody(x,y,count=1):
 global body
 assert body.count(x)==count,(x,body.count(x))
 body=body.replace(x,y)
repbody("    checks = {\n        H2DIR / 'frozen_rule.json': FROZEN_SHA256,\n        H2DIR / 'shadow_rule.py': SCRIPT_SHA256,",
"""    if kind == 'h2_lam1_s050':
        rule_dir = H2_LAM1DIR
        frozen_path = rule_dir / 'frozen_rule_lam1.json'
        frozen_sha = H2_LAM1_FROZEN_SHA256
        script_sha = H2_LAM1_SCRIPT_SHA256
    else:
        rule_dir = H2DIR
        frozen_path = rule_dir / 'frozen_rule.json'
        frozen_sha = FROZEN_SHA256
        script_sha = SCRIPT_SHA256
    checks = {
        frozen_path: frozen_sha,
        rule_dir / 'shadow_rule.py': script_sha,""")
repbody("FROZEN_SHA256,","frozen_sha,",3)
repbody("str(H2DIR / 'shadow_rule.py')","str(rule_dir / 'shadow_rule.py')")
repbody("cwd=str(H2DIR)","cwd=str(rule_dir)")
repbody("'shadow_rule_sha256': SCRIPT_SHA256","'shadow_rule_sha256': script_sha")
repbody("or meta.get('history_sha256') != HISTORY_SHA256):",
"""or meta.get('history_sha256') != HISTORY_SHA256
        or (kind == 'h2_lam1_s050' and (meta.get('kind') != 'h2_penalty_only_shadow_lam1' or float(meta.get('lam', -1)) != 1.0))):""")
repbody("        res = commit(c, kind, kept, tmp, extra)",
"""        if kind == 'h2_lam1_s050':
            extra['rule'] = 'H2減点のみ lam1・強さ0.5固定版（2020〜2023年で学習）。2019〜2021年の走歴による補正を、本番がBOXを決めているスコアへ適用。'
            extra['role'] = '固定ルール（lam1）'
        res = commit(c, kind, kept, tmp, extra)""")
texts[f]=head+body

f='added_shadows_save.py'
rep(f,"usage: added_shadows_save.py --date YYYY-MM-DD [--mode live|dryrun] [--prod-dir DIR] [--out-root DIR] [--only graded|rain|h2|h2_050|h2_025|wtdiff]",
"usage: added_shadows_save.py --date YYYY-MM-DD [--mode live|dryrun] [--prod-dir DIR] [--out-root DIR] [--only graded|rain|h2|h2_050|h2_025|h2_lam1|wtdiff]")
rep(f,"choices=['graded','rain','h2','h2_050','h2_025','wtdiff']","choices=['graded','rain','h2','h2_050','h2_025','h2_lam1','wtdiff']")
rep(f,"a.only in ('h2','h2_050','h2_025','wtdiff')","a.only in ('h2','h2_050','h2_025','h2_lam1','wtdiff')")
rep(f,"'h2_025':['h2_penalty_s025'],","'h2_025':['h2_penalty_s025'], 'h2_lam1':['h2_lam1_s050'],")
rep(f,"else ['rain_slow_4box','h2_penalty_s050','h2_penalty_s025']","else ['rain_slow_4box','h2_penalty_s050','h2_penalty_s025','h2_lam1_s050']")
rep(f,"if k in ('h2_penalty_s050','h2_penalty_s025'):","if k in ('h2_penalty_s050','h2_penalty_s025','h2_lam1_s050'):")

f='added_shadows_settle.py'
rep(f,"'h2_penalty_s050':'shadow_h2_penalty_s050','h2_penalty_s025':'shadow_h2_penalty_s025',",
"'h2_penalty_s050':'shadow_h2_penalty_s050','h2_penalty_s025':'shadow_h2_penalty_s025',\n         'h2_lam1_s050':'shadow_h2_lam1_s050',")
rep(f,"H2KINDS = ('h2_penalty_s050','h2_penalty_s025')","H2KINDS = ('h2_penalty_s050','h2_penalty_s025','h2_lam1_s050')")

diff=''
for f in texts:
 ast.parse(texts[f])
 assert (R/'ops/prod'/f).read_text()==orig[f],f
 diff+=''.join(difflib.unified_diff(orig[f].splitlines(True),texts[f].splitlines(True),fromfile='before/ops/prod/'+f,tofile='after/ops/prod/'+f))
with open(O/'changes.diff','x') as out: out.write(diff)
for f in texts:
 p=R/'ops/prod'/f
 tmp=O/(f+'.new')
 with open(tmp,'x') as out: out.write(texts[f])
 os.chmod(tmp,p.stat().st_mode)
 os.replace(tmp,p)
print(diff)
