"""能力検査結果PDFの取得。一覧ページ race_program.php?c=at&aty=<年度> のリンクを使う。間隔2秒。既存ファイルは上書きしない。"""
import re, time, json, subprocess, os, datetime
from pathlib import Path
B = Path(__file__).parent
log = []
links = []
for y in range(2022, 2027):
    t = (B / "pages" / f"race_program_at_{y}.html").read_text(encoding="utf-8", errors="replace")
    i = t.find("能力検査実施概要（"); j = t.find("令和５年度能力調教検査追加", i)
    for row in re.findall(r"<tr.*?</tr>", t[i:j], flags=re.S):
        txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", row)).strip()
        m = re.match(r"第(\d+)回", txt)
        if not m: continue
        res = [h for h in re.findall(r'href="([^"]+)"', row) if h.endswith("result.pdf")]
        links.append({"fy": y, "kai": int(m.group(1)), "row": txt, "result": res[0] if res else None})
# 一覧に結果リンクがない回も、ID を推定して確認する
extra = [("03", 331, 2025, 2), ("03", 332, 2025, 3)]
for L in links:
    if L["result"]:
        url = "https://www.banei-keiba.or.jp/" + L["result"]
        pid = L["result"].split("/")[-2]
    else:
        url = None; pid = None
    L["url"] = url; L["pid"] = pid
for d, n, fy, kai in extra:
    links.append({"fy": fy, "kai": kai, "row": "一覧に結果リンクなし（ID推定で確認）", "result": None,
                  "url": f"https://www.banei-keiba.or.jp/data/at/000000/{d}/{n:010d}/result.pdf", "pid": f"{n:010d}", "probe": True})
for L in links:
    if not L["url"]:
        L["status"] = "no_link"; continue
    out = B / "pdf" / f"at_{int(L['pid'])}.pdf"
    if out.exists():
        L["status"] = "exists"; continue
    tmp = out.with_suffix(".part")
    code = subprocess.run(["curl", "-sL", "-A", "Mozilla/5.0", "-o", str(tmp), "-w", "%{http_code}", L["url"]], capture_output=True, text=True).stdout
    time.sleep(2.0)
    ok = tmp.exists() and tmp.read_bytes()[:4] == b"%PDF"
    L["http"] = code
    if code == "200" and ok:
        tmp.rename(out); L["status"] = "downloaded"; L["bytes"] = out.stat().st_size
    else:
        if tmp.exists(): tmp.unlink()
        L["status"] = "not_pdf_or_missing"
    L["fetched_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    print(L["fy"], L["kai"], L["pid"], L["status"], code, flush=True)
json.dump(links, open(B / "fetch_manifest.json", "w"), ensure_ascii=False, indent=1)
