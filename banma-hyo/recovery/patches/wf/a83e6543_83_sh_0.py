from pathlib import Path
for p in ['ops/prod/added_shadows_save.py','ops/prod/added_shadows_settle.py','ops/prod/h2_shadows.py','ops/prod/age4_wtdiff30_shadow.py']:
 compile(Path(p).read_text(),p,'exec')
print('python ok')
