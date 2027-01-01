import pathlib, difflib, ast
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
"""+"HISTORY = ROOT")
rep(f,"H2KINDS = {'h2_penalty_s050': 0.5, 'h2_penalty_s025': 0.25}",
"H2KINDS = {'h2_penalty_s050': 0.5, 'h2_penalty_s025': 0.25, 'h2_lam1_s050': 0.5}")
marker="    checks = {\n        H2DIR / 'frozen_rule.json': FROZEN_SHA256,"
print(texts[f][texts[f].index('def save_h2'):texts[f].index('checks =')].__len__())
rep(f,"    checks = {\n".replace("\\n","\n"),"")
