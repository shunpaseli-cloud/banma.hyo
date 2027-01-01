"""能力検査結果PDF（pdf/at_*.pdf）を解析し、1行=1頭1回の受検の CSV を作る。
座標（pdftotext -bbox）で2段組を左右に分け、行を組み立てる。取消（発走せず）も行として残し status で区別する。
出力ファイルが既にあれば別名で保存する。"""
import re, subprocess, unicodedata, html
from pathlib import Path
import pandas as pd

B = Path(__file__).parent
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')
TITLE = re.compile(r"令和\s*(\d+)\s*年度第\s*(\d+)\s*回能力検査")
DATE = re.compile(r"(\d{1,2})月(\d{1,2})日")
SPLIT_X = 295.0

rows, audit = [], []
for f in sorted((B / "pdf").glob("at_*.pdf"), key=lambda p: int(p.stem[3:])):
    xml = subprocess.run(["pdftotext", "-bbox", str(f), "-"], capture_output=True, text=True).stdout
    pages = xml.split("<page ")[1:]
    full = unicodedata.normalize("NFKC", " ".join(html.unescape(w[4]) for w in WORD.findall(xml)))
    m = TITLE.search(full.replace(" ", ""))
    reiwa, kai = int(m.group(1)), int(m.group(2))
    fy = 2018 + reiwa
    dm = DATE.search(full)
    mon, day = int(dm.group(1)), int(dm.group(2))
    date = f"{fy if mon >= 4 else fy + 1}-{mon:02d}-{day:02d}"
    n0 = len(rows); unmatched = []
    for pg in pages:
        ws = [(float(a), float(b), float(c), unicodedata.normalize("NFKC", html.unescape(t))) for a, b, c, d, t in WORD.findall(pg)]
        for side in (0, 1):
            sw = [w for w in ws if (w[0] < SPLIT_X) == (side == 0)]
            # 行にまとめる（yMin が近いもの）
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
                    mi = next(i for i, t in enumerate(toks) if t.startswith("水分"))
                    mt = toks[mi][2:] if len(toks[mi]) > 2 else (toks[mi + 1] if mi + 1 < len(toks) else "")
                    if mt == "": print("HDR?", f.name, side, toks)
                    try:
                        moist = float(mt.rstrip("%"))
                    except Exception:
                        print("HDR?", f.name, side, toks); moist = None
                    cls = "".join(toks[i + 1: toks.index("頭数")]) if "頭数" in toks else ""
                    cur = {"race": race, "moist": moist, "cls": cls}
                    continue
                if "合否" in toks or "能力検査" in s:
                    continue
                passed = 0
                if toks and toks[0] == "○":
                    passed = 1; toks = toks[1:]
                if len(toks) < 4 or not re.fullmatch(r"\d{1,2}|中止|除外|取消|失格", toks[0]) or not toks[1].isdigit():
                    if any(re.fullmatch(r"\d{3}", t) for t in toks) and len(toks) >= 4:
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
    audit.append((f.name, fy, kai, date, len(rows) - n0, unmatched))

df = pd.DataFrame(rows)
out = B / "ability_test_results.csv"
k = 2
while out.exists():
    out = B / f"ability_test_results_v{k}.csv"; k += 1
df.to_csv(out, index=False)
print(out, len(df))
for a in audit:
    print(*a[:5], "unmatched:", a[5][:6])
print(df.status.value_counts().to_dict(), "passed", int(df.passed.sum()), "moist_na", int(df.test_moist.isna().sum()), "race_na", int(df.test_race.isna().sum()))
print(df.note.value_counts().head(10).to_dict())
