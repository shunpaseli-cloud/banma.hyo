from pathlib import Path
p=Path(__file__).with_name('dryrun.py')
s=p.read_text()
bad="for_else=None\n"
assert s.count(bad)==1
exec(compile(s.replace(bad,""),str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
