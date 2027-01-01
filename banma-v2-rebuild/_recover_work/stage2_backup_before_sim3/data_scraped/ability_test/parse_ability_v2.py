"""能力検査結果PDF（pdf/at_*.pdf）を解析する第2版。
座標（pdftotext -bbox）で、各ページの「合否」見出しの x 位置から段（1〜4段組）を判定して行を組み立てる。
取消（発走せず）も行として残し status で区別する。出力ファイルが既にあれば別名で保存する。"""
import re, subprocess, unicodedata, html
from pathlib import Path
import pandas as pd

B = Path(__file__).parent
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')
PAGE = re.compile(r'<page width="([\d.]+)"')
TITLE = re.compile(r"令和(\d+)年度第(\d+)回能力検査")
DATE = re.compile(r"(\d{1,2})月(\d{1,2})日")

rows, audit = [], []
for f in sorted((B / "pdf").glob("at_*.pdf"), key=lambda p: int(p.stem[3:])):
    xml = subprocess.run(["pdftotext", "-bbox", str(f), "-"], capture_output=True, text=True).stdout
    pages = xml.split("<page ")[1:]
    allt = "".join(unicodedata.normalize("NFKC", html.unescape(w[4])) for w in WORD.findall(xml))
    m = TITLE.search(allt)
    fy, kai = 2018 + int(m.group(1)), int(m.group(2))
    lay = unicodedata.normalize("NFKC", subprocess.run(["pdftotext", "-layout", str(f), "-"], capture_output=True, text=True).stdout)
    dm = DATE.search(lay[:600])
    mon, day = int(dm.group(1)), int(dm.group(2))
    date = f"{fy if mon >= 4 else fy + 1}-{mon:02d}-{day:02d}"
    n0 = len(rows); unmatched = []; declared = {}
    for pg in pages:
        width = float(PAGE.search("<page " + pg[:80]).group(1))
        sc = 595.32 / width  # 大きい用紙サイズのページを A4 幅に正規化
        ws = [(float(a) * sc, float(b) * sc, float(c) * sc, unicodedata.normalize("NFKC", html.unescape(t))) for a, b, c, d, t in WORD.findall(pg)]
        starts = sorted(w[0] for w in ws if w[3] == "合否")
        cols = []
        for s in starts:
            if not cols or s - cols[-1] > 30:
                cols.append(s)
        if not cols:
            continue
        bounds = [c - 12 for c in cols] + [1e9]
        for ci in range(len(cols)):
            sw = [w for w in ws if bounds[ci] <= w[0] < bounds[ci + 1]]
            sw.sort(key=lambda w: (w[1], w[0]))
            lines = []
            for w in sw:
                if lines and abs(lines[-1][0] - w[1]) < 3.5:
                    lines[-1][1].append(w)
                else:
                    lines.append([w[1], [w]])
            cur = None
            for _, lw in lines:
                lw.sort(key=lambda w: w[0])
                toks = [w[3] for w in lw]
                s = " ".join(toks)
                if "競走" in toks and any(t.startswith("水分") for t in toks):
                    i = toks.index("競走")
                    race = int(toks[i - 1])
                    mi = next(k for k, t in enumerate(toks) if t.startswith("水分"))
                    mt = toks[mi][2:] if len(toks[mi]) > 2 else (toks[mi + 1] if mi + 1 < len(toks) else "")
                    try:
                        moist = float(mt.rstrip("%"))
                    except ValueError:
                        moist = None
                    nn = None
                    if "頭数" in toks:
                        hi = toks.index("頭数")
                        if hi + 1 < len(toks) and toks[hi + 1].isdigit():
                            nn = int(toks[hi + 1])
                    cls = "".join(toks[i + 1: toks.index("頭数")]) if "頭数" in toks else ""
                    cur = {"race": race, "moist": moist, "cls": cls}
                    declared[(race)] = nn
                    continue
                if "合否" in toks or "能力検査" in s:
                    continue
                passed = 0
                if toks and toks[0] == "○":
                    passed = 1; toks = toks[1:]
                if len(toks) < 4 or not re.fullmatch(r"\d{1,2}|中止|除外|取消|失格", toks[0]) or not toks[1].isdigit():
                    if any(re.fullmatch(r"\d{3}", t) for t in toks) and len(toks) >= 3:
                        unmatched.append(s)
                    continue
                pos = toks[0]; umaban = int(toks[1]); name = toks[2]
                rest = toks[3:]
                t = next((x for x in rest if re.fullmatch(r"\d:\d{2}\.\d", x)), None)
                nums = [x for x in rest if re.fullmatch(r"\d+", x)]
                if len(nums) < 2:
                    unmatched.append(s); continue
                sled, train = int(nums[0]), int(nums[1])
                note = " ".join(x for x in rest if x != t and not re.fullmatch(r"\d+", x))
                sec = int(t[0]) * 60 + float(t[2:]) if t else None
                rows.append({"file": f.name, "fy": fy, "kai": kai, "date": date,
                             "test_race": cur["race"] if cur else None, "test_moist": cur["moist"] if cur else None,
                             "test_class": cur["cls"] if cur else None, "passed": passed,
                             "status": pos if not pos.isdigit() else "完走", "pos": int(pos) if pos.isdigit() else None,
                             "umaban": umaban, "name": name, "time_sec": sec, "sled": sled, "train_no": train,
                             "recheck": int("再検" in note), "note": note})
    got = pd.DataFrame(rows[n0:])
    chk = []
    if len(got):
        cnt = got.groupby("test_race").size()
        for r_, n_ in declared.items():
            c_ = int(cnt.get(r_, 0))
            if n_ is not None and c_ != n_:
                chk.append((r_, n_, c_))
            if n_ is None and c_:
                chk.append((r_, n_, c_))
    audit.append((f.name, fy, kai, date, len(rows) - n0, sum(v for v in declared.values() if v), unmatched, chk))

df = pd.DataFrame(rows)
out = B / "ability_test_results.csv"
k = 2
while out.exists():
    out = B / f"ability_test_results_v{k}.csv"; k += 1
df.to_csv(out, index=False)
print(out, len(df))
for a in audit:
    print(*a[:6], "unmatched:", a[6][:4], "count_mismatch:", a[7])
print(df.status.value_counts().to_dict(), "passed", int(df.passed.sum()), "moist_na", int(df.test_moist.isna().sum()), "race_na", int(df.test_race.isna().sum()))
print(df.note.value_counts().head(12).to_dict())
print(df.groupby("fy").agg(n=("name", "size"), sessions=("kai", "nunique"), passed=("passed", "sum")).to_string())
