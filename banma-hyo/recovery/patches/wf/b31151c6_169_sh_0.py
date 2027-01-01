s=open('run_h_daily.py').read()
old="""    prod_dir = pathlib.Path(a.prod_dir) if a.prod_dir else None
    if card and card.is_file():"""
new="""    prod_dir = pathlib.Path(a.prod_dir) if a.prod_dir else None
    if card is None:
        # 当日の出走表を NAR 公式の出馬表ページから取得（Grok Bot の fetch_racecard_kit.py。オッズ・人気・馬体重は読まない）
        cdir = HD / 'cards' / DN; c = cdir / f'entries_{DN}.csv'
        if not c.is_file():
            cdir.mkdir(parents=True, exist_ok=True)
            rr = subprocess.run([sys.executable, str(EXT / 'racecard_grokbot/fetch_racecard_kit.py'), '--date', D, '--out', str(cdir)], capture_output=True, text=True, timeout=600)
            log('racecard fetch rc', rr.returncode, rr.stderr[-300:])
        if c.is_file(): card = c
    if card and card.is_file():"""
assert old in s; s=s.replace(old,new); open('run_h_daily.py','w').write(s)
