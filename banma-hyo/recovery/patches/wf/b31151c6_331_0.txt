# run_h_daily.py: 月次ZIPが無い（1月分）ときに、夜の精算の競走成績ページから作った official_daily JSON で前日までの結果を補う。
import pathlib
p=pathlib.Path('/home/workdir/banma-hyo/ops/h_daily/run_h_daily.py'); s=p.read_text()
assert 'official_daily' not in s
s=s.replace("""    ap.add_argument('--keep-work', action='store_true')""","""    ap.add_argument('--keep-work', action='store_true')
    ap.add_argument('--official-json', nargs='*', default=[], help='前日までの公式結果（tables 形式）。既定は ops/h_daily/official_daily/ の該当日')
    ap.add_argument('--official-dir', default=str(HD / 'official_daily')); ap.add_argument('--no-zip', action='store_true', help='月次ZIPを取りに行かない（試験用）')""")
s=s.replace("""        tabs = []
        for y, m in months:
            if (y, m) == (int(last_hist[:4]), int(last_hist[5:7])): continue  # 12月分は延長済み
            T, p = fetch_month(y, m, HD / 'official_cache'); tabs.append(T); zips.append(str(p))
        added = races_from_tables(tabs, (datetime.date.fromisoformat(last_hist) + datetime.timedelta(days=1)).isoformat(), prevday)""","""        tabs = []; d_from = (datetime.date.fromisoformat(last_hist) + datetime.timedelta(days=1)).isoformat()
        # 1) 夜の精算の競走成績ページから作った日次JSON（月次ZIPが出るまでの代わり）。同じレースは後の月次ZIPで上書きされる
        offs = [pathlib.Path(x) for x in a.official_json]
        if not offs:
            byday = {}
            for f in sorted(pathlib.Path(a.official_dir).glob('obihiro_daily_*.json')):
                j = json.load(open(f)); dd = j['meta']['date']
                if d_from <= dd <= prevday and (dd not in byday or j['meta']['races'] > byday[dd][0]): byday[dd] = (j['meta']['races'], f)
            offs = [v[1] for _, v in sorted(byday.items())]
        for f in offs:
            tabs.append(json.load(open(f))['tables']); official_daily.append(str(f))
        # 2) 公式月次ZIP（出ていれば優先）。取れない・空でも止めない
        for y, m in months:
            if (y, m) == (int(last_hist[:4]), int(last_hist[5:7])): continue  # 12月分は延長済み
            if a.no_zip: zip_errors.append(f'{y}-{m:02d}: --no-zip'); continue
            try:
                T, p = fetch_month(y, m, HD / 'official_cache'); tabs.append(T); zips.append(str(p))
            except Exception as ex:
                zip_errors.append(f'{y}-{m:02d}: {ex}'); log('月次ZIPなし（日次JSONで代用）', y, m, ex)
        added = races_from_tables(tabs, d_from, prevday)
        # 仮の値の判定: 前日までに出走表がある開催日なのに結果が入っていない
        have_days = {r['date'] for r in added}
        for cdir in [EXT / 'racecard_grokbot', HD / 'cards']:
            for f in cdir.glob('*/entries_*.csv'):
                dd = f.stem.split('_')[-1]; dd = f'{dd[:4]}-{dd[4:6]}-{dd[6:8]}'
                if d_from <= dd <= prevday and dd not in have_days and dd not in missing_days: missing_days.append(dd)
        if missing_days: log('【仮の値】結果が未取得の開催日', missing_days)""")
s=s.replace("""    added = []; zips = []""","""    added = []; zips = []; official_daily = []; zip_errors = []; missing_days = []""")
s=s.replace("""card_source=card_src, history_through=""","""card_source=card_src, official_daily=official_daily, zip_errors=zip_errors, provisional=bool(missing_days), missing_result_days=sorted(missing_days), history_through=""")
p.write_text(s); print('patched')
