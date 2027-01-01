from pathlib import Path
p=Path(__file__).with_name('patch_v2.py')
s=p.read_text()
old='repbody("FROZEN_SHA256,","frozen_sha,",3)'
assert s.count(old)==1
new="""repbody("!= FROZEN_SHA256","!= frozen_sha")
repbody("'frozen_rule_sha256': FROZEN_SHA256","'frozen_rule_sha256': frozen_sha")"""
exec(compile(s.replace(old,new),str(p),'exec'))
