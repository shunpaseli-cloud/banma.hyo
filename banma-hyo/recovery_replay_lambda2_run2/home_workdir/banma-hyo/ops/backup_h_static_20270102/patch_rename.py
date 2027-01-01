import pathlib
p=pathlib.Path('/home/workdir/banma-hyo/ops/h_daily/run_h_daily.py'); s=p.read_text()
old="    os.rename(tmp, out_dir)\n"
new="""    if out_dir.exists():   # ラムダ2の age4flat_scores.csv が先に置かれている場合: 自分のファイルだけ移す（既存は上書きしない）
        for f in tmp.iterdir():
            if (out_dir / f.name).exists(): raise SystemExit(f'exists {out_dir / f.name}')
            os.rename(f, out_dir / f.name)
        tmp.rmdir()
    else: os.rename(tmp, out_dir)
"""
assert old in s; p.write_text(s.replace(old,new)); print('ok')
