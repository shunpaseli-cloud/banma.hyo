"""ばんえい十勝 公式サイトの能力検査結果PDF（https://www.banei-keiba.or.jp/data/at/000000/03/<id>/result.pdf）を解析
出力: nouryoku_kensa_results.csv（1行=1頭1回の受検）
"""
import re, subprocess, glob, unicodedata
import pandas as pd

ENT = re.compile(r"(○)?\s*(中止|除外|\d{1,2})\s+(\d{1,2})\s+([^\s\d○][^\s]*)\s+(?:(\d:\d{2}\.\d)\s+)?(\d{3})\s+(\d{1,3})(?:\s+(再検))?")
HDR = re.compile(r"第\s*(\d+)\s*競走\s*(\S+)\s*歳\s*頭数\s*(\d+)\s*水分\s*([\d.]+)%")
TITLE = re.compile(r"令和\s*(\S+?)\s*年度第\s*(\S+?)\s*回能力検査")
DATE = re.compile(r"(\d{1,2})月(\d{1,2})日")

def z2h(s):
    return unicodedata.normalize("NFKC", s)

rows = []
for f in sorted(glob.glob("at_*.pdf"), key=lambda x: int(x[3:-4])):
    txt = z2h(subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True, text=True).stdout)
    m = TITLE.search(txt)
    if not m:
        continue
    reiwa = int(m.group(1)); kai = int(m.group(2)); fy = 2018 + reiwa
    dm = DATE.search(txt[:400])
    mon, day = (int(dm.group(1)), int(dm.group(2))) if dm else (None, None)
    year = fy if (mon is None or mon >= 4) else fy + 1
    date = f"{year}-{mon:02d}-{day:02d}" if mon else None
    # ページ内は2段組。行ごとに見出し(左右)を追跡
    cur = [None, None]
    for line in txt.splitlines():
        hs = list(HDR.finditer(line))
        if hs:
            cur = [(int(h.group(1)), float(h.group(4))) for h in hs] + [None]
            cur = cur[:2] if len(hs) >= 2 else [cur[0], cur[0]]
            continue
        es = list(ENT.finditer(line))
        for k, e in enumerate(es):
            side = 0 if (len(es) == 2 and k == 0) or (len(es) == 1 and e.start() < len(line) / 2 - 10) else 1
            if len(es) == 1 and e.start() < 40:
                side = 0
            rc = cur[side] if cur[side] else (None, None)
            t = e.group(5)
            sec = int(t[0]) * 60 + float(t[2:]) if t else None
            rows.append({"file": f, "fy": fy, "kai": kai, "date": date, "test_race": rc[0], "test_moist": rc[1],
                         "passed": int(e.group(1) == "○"), "pos": e.group(2), "umaban": int(e.group(3)), "name": e.group(4),
                         "time_sec": sec, "sled": int(e.group(6)), "train_no": int(e.group(7)), "recheck": int(e.group(8) == "再検")})
df = pd.DataFrame(rows)
df.to_csv("nouryoku_kensa_results.csv", index=False)
print(len(df), df.date.isna().sum(), df.groupby("fy").agg(n=("name", "size"), tests=("kai", "nunique"), passed=("passed", "sum")).to_string())
print(df.test_moist.isna().mean(), df.time_sec.notna().mean())
print(df.sample(5, random_state=1).to_string())
