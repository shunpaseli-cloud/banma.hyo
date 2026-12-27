#!/usr/bin/env python3
"""当日朝の計量馬体重を NAR 公式出馬表（DebaTable, babaCode=3 帯広ば）から取得し、出馬表JSONの body_weight に書き込む。

- 取得元: https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/DebaTable?k_raceDate=YYYY%2FMM%2FDD&k_babaCode=3&k_raceNo=N
  各馬のブロック内で 2 番目の <td class="odds_weight"> が「馬体重 (増減)」。計量前は空欄。
- 書き込み先: races_from_pdf.json 形式（レースの配列）または {"races": [...]} 形式の各馬 body_weight。
  取得できた当日計量値だけを入れ、body_weight_source='day_official'、body_weight_diff（増減）も保存する。
  未公表・空欄・取得失敗の馬は body_weight=null のまま（body_weight_source='unpublished'）。前走値・前日値では一切代替しない。
- 既定では出馬表JSONを直接書き換えず --out に出力する。--in-place 指定時のみ入力ファイルを更新する。

使い方:
  python3 scripts/fetch_day_weights.py --date 2026-12-28 --races src/data/races_from_pdf.json --out /tmp/races_with_weights.json
  python3 scripts/fetch_day_weights.py --date 2026-12-21 --races repro/races_20261221.json --out out.json --html-dir saved_html/
  python3 scripts/fetch_day_weights.py --date 2026-12-21 --verify-results   # NAR RaceMarkTable の確定馬体重と照合
"""
import argparse
import datetime as dt
import html
import json
import pathlib
import re
import sys
import time
import urllib.request

BASE = "https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/"
UA = "Mozilla/5.0 (compatible; banma-hyo day-weight fetcher)"
BABA_CODE = 3  # 帯広ば


def norm_date(s):
    s = str(s).strip().replace("/", "-")
    if re.fullmatch(r"\d{8}", s):
        s = f"{s[:4]}-{s[4:6]}-{s[6:]}"
    dt.date.fromisoformat(s)
    return s


def fetch(url, retries=3, timeout=30):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"fetch failed: {url}: {last}")


def _text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def parse_deba(page):
    """DebaTable HTML -> [{umaban, name, body_weight|None, body_weight_diff|None, raw}]"""
    out = []
    for block in re.split(r'<tr class="tBorder">', page)[1:]:
        u = re.search(r'class="horseNum">\s*(\d+)', block)
        nm = re.search(r'class="horseName"[^>]*>([^<]+)<', block)
        if not u or not nm:
            continue
        cells = re.findall(r'<td[^>]*class="odds_weight"[^>]*>(.*?)</td>', block, re.S)
        raw = _text(cells[1]) if len(cells) >= 2 else ""
        bw, diff = None, None
        m = re.match(r"^(\d{3,4})\s*(?:[（(]\s*([+-]?\d+|前計不|初出走)?\s*[)）])?$", raw)
        if m and int(m.group(1)) > 0:
            bw = int(m.group(1))
            if m.group(2) and re.fullmatch(r"[+-]?\d+", m.group(2)):
                diff = int(m.group(2))
        out.append({"umaban": int(u.group(1)), "name": _text(nm.group(1)), "body_weight": bw,
                    "body_weight_diff": diff, "raw": raw})
    return out


def parse_mark(page):
    """RaceMarkTable（確定成績）HTML -> {umaban: (body_weight|None, name)}"""
    res = {}
    for row in re.findall(r'<tr class="tBorder">(.*?)</tr>', page, re.S):
        u = re.search(r'<td class="c">\s*(\d+)', row)
        w = re.search(r'<td class="j horseWeight">(.*?)</td>', row, re.S)
        nm = re.search(r'class="d horseName">(.*?)</a>', row, re.S)
        if not u:
            continue
        m = re.match(r"(\d+)", _text(w.group(1)) if w else "")
        res[int(u.group(1))] = (int(m.group(1)) if m else None,
                                re.sub(r"\s+", "", _text(nm.group(1))) if nm else None)
    return res


def deba_url(date, no):
    y, m, d = date.split("-")
    return f"{BASE}DebaTable?k_raceDate={y}%2F{m}%2F{d}&k_babaCode={BABA_CODE}&k_raceNo={no}"


def mark_url(date, no):
    y, m, d = date.split("-")
    return f"{BASE}RaceMarkTable?k_raceDate={y}%2F{m}%2F{d}&k_babaCode={BABA_CODE}&k_raceNo={no}"


def load_page(kind, date, no, html_dir, save_dir):
    tag = date.replace("-", "")
    if html_dir:
        for pat in (f"{kind}{tag[-2:]}_r{no:02d}.html", f"{kind}_{tag}_r{no:02d}.html", f"{kind}_{tag}_{no:02d}.html"):
            p = pathlib.Path(html_dir) / pat
            if p.exists():
                return p.read_text(encoding="utf-8"), str(p)
        raise FileNotFoundError(f"saved html not found for {kind} {date} R{no} in {html_dir}")
    url = deba_url(date, no) if kind == "d" else mark_url(date, no)
    page = fetch(url)
    if save_dir:
        pathlib.Path(save_dir).mkdir(parents=True, exist_ok=True)
        (pathlib.Path(save_dir) / f"{kind}_{tag}_r{no:02d}.html").write_text(page, encoding="utf-8")
    time.sleep(0.3)
    return page, url


def races_of(doc):
    if isinstance(doc, list):
        return doc
    if isinstance(doc, dict) and isinstance(doc.get("races"), list):
        return doc["races"]
    raise ValueError("unsupported races JSON format")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", required=True, help="開催日 YYYY-MM-DD / YYYYMMDD")
    ap.add_argument("--races", help="出馬表JSON（races_from_pdf.json 形式）")
    ap.add_argument("--out", help="出力先JSON")
    ap.add_argument("--in-place", action="store_true", help="--races を直接更新する")
    ap.add_argument("--race-nos", default="", help="対象レース番号（例 1 または 1,2,3）。省略時は当日の全レース")
    ap.add_argument("--max-race", type=int, default=12)
    ap.add_argument("--html-dir", help="保存済みHTMLから読む（オフライン検証用）")
    ap.add_argument("--save-html", help="取得HTMLの保存先")
    ap.add_argument("--weights-out", help="取得した馬体重一覧（JSON）の保存先")
    ap.add_argument("--verify-results", action="store_true", help="同日の RaceMarkTable 確定馬体重と照合する")
    ap.add_argument("--report", help="サマリーJSONの保存先")
    a = ap.parse_args()
    date = norm_date(a.date)
    ymd = date.replace("-", "")

    doc = None
    day_races = []
    if a.races:
        doc = json.loads(pathlib.Path(a.races).read_text(encoding="utf-8"))
        day_races = [r for r in races_of(doc) if str(r.get("race_id", "")).startswith(ymd)]
    if a.race_nos:
        nos = [int(x) for x in a.race_nos.split(",") if x.strip()]
    elif day_races:
        nos = sorted(int(r.get("race_no") or r["race_id"].split("-R")[1]) for r in day_races)
    else:
        nos = list(range(1, a.max_race + 1))

    fetched = {}
    pages = {}
    errors = {}
    for no in nos:
        try:
            page, src = load_page("d", date, no, a.html_dir, a.save_html)
            rows = parse_deba(page)
            if not rows:
                errors[no] = "no horse rows parsed (page layout changed or race not found)"
            pages[no] = src
            for r in rows:
                fetched[(no, r["umaban"])] = r
        except Exception as e:  # noqa: BLE001
            errors[no] = str(e)

    summary = {
        "date": date, "race_nos": nos, "pages": pages, "errors": errors,
        "fetched_horses": len(fetched),
        "published": sum(1 for r in fetched.values() if r["body_weight"] is not None),
        "unpublished": sum(1 for r in fetched.values() if r["body_weight"] is None),
        "retrieved_at_jst": dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="seconds"),
    }

    if doc is not None:
        st = {"entries": 0, "written_day_weight": 0, "set_null_unpublished": 0, "not_found_on_page": 0,
              "name_mismatch": [], "cleared_preexisting_value": 0}
        for race in day_races:
            no = int(race.get("race_no") or race["race_id"].split("-R")[1])
            if no not in nos:
                continue  # --race-nos で対象外にしたレースは書き換えない
            for e in race.get("entries") or []:
                st["entries"] += 1
                got = fetched.get((no, int(e["umaban"])))
                if got is None:
                    st["not_found_on_page"] += 1
                elif got["name"].replace(" ", "") != str(e.get("name", "")).replace(" ", ""):
                    st["name_mismatch"].append([race["race_id"], e["umaban"], e.get("name"), got["name"]])
                    got = None
                if got is not None and got["body_weight"] is not None:
                    e["body_weight"] = got["body_weight"]
                    e["body_weight_source"] = "day_official"
                    if got["body_weight_diff"] is not None:
                        e["body_weight_diff"] = got["body_weight_diff"]
                    st["written_day_weight"] += 1
                else:
                    if e.get("body_weight") not in (None, ""):
                        st["cleared_preexisting_value"] += 1
                    e["body_weight"] = None
                    e["body_weight_source"] = "unpublished"
                    st["set_null_unpublished"] += 1
        summary["write"] = st
        out = a.races if a.in_place else a.out
        if out:
            pathlib.Path(out).write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            summary["written_to"] = out

    if a.weights_out:
        pathlib.Path(a.weights_out).write_text(json.dumps(
            {"date": date, "rows": [dict(race_no=k[0], **v) for k, v in sorted(fetched.items())]},
            ensure_ascii=False, indent=1), encoding="utf-8")

    if a.verify_results:
        cmp = {"compared": 0, "exact": 0, "mismatch": [], "result_missing": 0, "deba_unpublished": 0}
        for no in nos:
            try:
                page, _ = load_page("m", date, no, a.html_dir, a.save_html)
            except Exception as e:  # noqa: BLE001
                cmp.setdefault("errors", {})[no] = str(e)
                continue
            res = parse_mark(page)
            for (n, u), r in sorted(fetched.items()):
                if n != no:
                    continue
                if r["body_weight"] is None:
                    cmp["deba_unpublished"] += 1
                    continue
                if u not in res or res[u][0] is None:
                    cmp["result_missing"] += 1
                    continue
                cmp["compared"] += 1
                if res[u][0] == r["body_weight"] and (res[u][1] or "") == r["name"].replace(" ", ""):
                    cmp["exact"] += 1
                else:
                    cmp["mismatch"].append({"race_no": no, "umaban": u, "deba": r["body_weight"], "result": res[u][0],
                                            "deba_name": r["name"], "result_name": res[u][1]})
        cmp["exact_rate"] = round(cmp["exact"] / cmp["compared"], 6) if cmp["compared"] else None
        summary["verify_vs_racemarktable"] = cmp

    txt = json.dumps(summary, ensure_ascii=False, indent=1)
    print(txt)
    if a.report:
        pathlib.Path(a.report).write_text(txt, encoding="utf-8")
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
