from pathlib import Path
root=Path('/home/workdir/banma-hyo/ops')
src=Path('/home/workdir/banma-hyo/recovery_patches/h2_patch_settle.py').read_text()
ns={}
exec(src.split('\nfor rel')[0], ns)
for rel, changes in ns['data'].items():
 if rel not in ('run_prod_prediction_save.sh','run_shadow_settle.sh'): continue
 p=root/rel; s=p.read_text()
 for old,new in changes:
  if s.count(old)!=1: raise SystemExit(rel+': expected one: '+repr(old[:80]))
  s=s.replace(old,new)
 p.write_text(s); print('patched',rel,len(s.encode()))
