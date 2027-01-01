import pathlib
p=pathlib.Path('ops/prod/settle.py'); s=p.read_text()
old="pub = ROOT / 'ops/prod/h_static_published' / f'{DN}.json'"
new="pub = pathlib.Path(os.environ.get('BANMA_H_STATIC_PUBLISHED_DIR', str(ROOT / 'ops/prod/h_static_published'))) / f'{DN}.json'"
assert old in s; p.write_text(s.replace(old,new)); print('ok')
