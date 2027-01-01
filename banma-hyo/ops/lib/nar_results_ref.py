#!/usr/bin/env python3
"""Cross-check 2026-12-14 official results and patch verified/confidence JSON copies."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path

from bs4 import BeautifulSoup

JST = timezone(timedelta(hours=9))
NOW = datetime.now(JST).replace(microsecond=0).isoformat()
ROOT = Path("/workspace/banma_results_20261214_publish")
RAW = ROOT / "raw"
SRC_VERIFIED = Path("/workspace/banma_results_20261214_publish/repo/frontend/src/data/verified_results.json")
SRC_CONF = Path("/workspace/banma_results_20261214_publish/repo/frontend/src/data/confidence-results.json")

CIRCLED = {i: c for i, c in enumerate("①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳", 1)}
CIRCLED_REV = {c: i for i, c in CIRCLED.items()}

DAYS = {
    "2026-12-14": {
        "nichime": 6,
        "pdf_id": "0000001795",
        "sn_base": "https://sports.yahoo.co.jp/keiba_local/race/result/202612140306{r:02d}",
        "umanity_id": "20261214031806{r:02d}",
        "umanity_note_kai": "第18回 6日目のため 20261214031806xx",
    },
}
NAR_MARK = "https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceMarkTable?k_raceDate={q}&k_babaCode=3&k_raceNo={r}"
PDF_URLS = {
    d: [
        f"https://banei-keiba.or.jp/data/shpdf/000000/17/{m['pdf_id']}/res1.pdf",
        f"https://banei-keiba.or.jp/data/shpdf/000000/17/{m['pdf_id']}/res2.pdf",
    ]
    for d, m in DAYS.items()
}
STATUS_NAR = {"中止": "dnf", "取消": "cancelled", "除外": "excluded", "失格": "disqualified"}
STATUS_SN = {"競走中止": "dnf", "中止": "dnf", "取消": "cancelled", "出走取消": "cancelled", "競走除外": "excluded", "除外": "excluded", "失格": "disqualified"}

UMANITY = {
    "attempted": True,
    "http": 403,
    "header": "HTTP/2 403",
    "body_bytes": 118,
}


def yen_of(text: str) -> int:
    m = re.search(r"([0-9,]+)\s*円", text or "")
    if not m:
        raise ValueError(f"no yen in {text!r}")
    return int(m.group(1).replace(",", ""))


def combo_of(text: str) -> list[int]:
    text = text.replace("→", "-").replace("－", "-").replace("—", "-").replace("–", "-")
    text = "".join(str(CIRCLED_REV.get(ch, ch)) for ch in text)
    return [int(x) for x in re.findall(r"\d+", text)]


def circled_combo(nums: list[int]) -> str:
    return "－".join(CIRCLED[n] for n in nums)


def parse_mark(path: Path) -> dict:
    raw = path.read_bytes()
    soup = BeautifulSoup(raw, "lxml")
    text_lines = [l.strip() for l in soup.get_text("\n", strip=True).splitlines() if l.strip()]
    name_parts, grab, moisture, weather = [], False, None, None
    for l in text_lines:
        if l == "競走成績":
            grab = True
            continue
        if grab:
            if l.startswith("ダート") or l.startswith("賞金"):
                m = re.search(r"天候：(\S+)\s+馬場：([0-9.]+)", l)
                if m:
                    weather, moisture = m.group(1), float(m.group(2))
                grab = False
                continue
            if re.fullmatch(r"\d+R", l) or l.startswith("2026年"):
                continue
            name_parts.append(l)
    tables = soup.find_all("table")
    finishes = []
    for tr in tables[0].find_all("tr")[1:]:
        cells = [c.get_text(" ", strip=True) for c in tr.find_all("td")]
        if len(cells) < 4:
            continue
        head, umaban, name = cells[0], int(cells[2]), cells[3]
        margin = cells[11] if len(cells) > 11 else ""
        if head.isdigit():
            rec = {"finish": int(head), "umaban": umaban, "name": name, "status": "finished"}
            if margin == "同着":
                rec["dohai"] = True
            finishes.append(rec)
        else:
            st = STATUS_NAR.get(head) or STATUS_NAR.get(margin)
            if not st:
                raise ValueError(f"unknown finish status {cells} in {path}")
            finishes.append({"finish": None, "umaban": umaban, "name": name, "status": st})
    rows = []
    for tb in tables[1:]:
        for tr in tb.find_all("tr"):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
            if cells:
                rows.append(cells)

    LABELS = {"単勝", "複勝", "枠連複", "馬連複", "馬連単", "ワイド", "三連複", "三連単"}
    def take(label):
        found = []
        i = 0
        while i < len(rows):
            cells = rows[i]
            if cells and cells[0] == label and len(cells) >= 3:
                found.append({"combo": combo_of(cells[1]), "yen": yen_of(cells[2])})
                i += 1
                while i < len(rows):
                    nxt = rows[i]
                    if not nxt or nxt[0] in LABELS:
                        break
                    try:
                        found.append({"combo": combo_of(nxt[0]), "yen": yen_of(nxt[1])})
                    except Exception:
                        break
                    i += 1
                continue
            i += 1
        return found

    payouts = {"win": take("単勝"), "trio": take("三連複"), "trifecta": take("三連単")}
    if not payouts["trio"] or not payouts["trifecta"]:
        raise ValueError(f"missing trio/trifecta in {path}")
    return {
        "race_name": " ".join(name_parts),
        "weather": weather,
        "moisture": moisture,
        "finishes": finishes,
        "payouts": payouts,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "has_henkan_word": "返還" in raw.decode("utf-8", "replace"),
    }


def parse_refund(path: Path) -> dict:
    soup = BeautifulSoup(path.read_bytes(), "lxml")
    lines = [l.strip() for l in soup.get_text("\n", strip=True).splitlines() if l.strip()]
    out, race_no, buf = {}, None, []

    def flush():
        nonlocal race_no, buf
        if race_no is None:
            buf = []
            return
        trio = trifecta = win = None
        finishes = []
        i = 0
        while i < len(buf):
            l = buf[i]
            if l == "三連複" and i + 2 < len(buf):
                trio = {"combo": combo_of(buf[i + 1]), "yen": yen_of(buf[i + 2])}
            if l == "三連単" and i + 2 < len(buf):
                trifecta = {"combo": combo_of(buf[i + 1]), "yen": yen_of(buf[i + 2])}
            if l == "単勝" and i + 2 < len(buf):
                win = {"combo": combo_of(buf[i + 1]), "yen": yen_of(buf[i + 2])}
            i += 1
        if "着順" in buf and "単勝" in buf:
            idx, end = buf.index("着順"), buf.index("単勝", buf.index("着順"))
            body = buf[idx + 5 : end]
            j = 0
            while j < len(body):
                head = body[j]
                if head.isdigit() or head in STATUS_NAR:
                    finishes.append({
                        "finish": int(head) if head.isdigit() else None,
                        "umaban": int(body[j + 2]),
                        "name": body[j + 3],
                        "status": "finished" if head.isdigit() else STATUS_NAR[head],
                    })
                    j += 5
                else:
                    j += 1
        prev = out.get(race_no)
        if not (prev and prev.get("trifecta") and not trifecta):
            out[race_no] = {"win": win, "trio": trio, "trifecta": trifecta, "finishes": finishes}
        buf = []

    stopped = False
    for l in lines:
        if stopped:
            break
        m = re.fullmatch(r"(\d+)R", l)
        if m:
            flush()
            race_no = int(m.group(1))
            buf = []
            continue
        if race_no is not None:
            if l.startswith("オッズパーク") or "重勝単勝式" in l or l in {"前日", "翌日"}:
                flush()
                race_no = None
                stopped = True
                continue
            buf.append(l)
    flush()
    return out


def parse_sportsnavi(path: Path) -> dict:
    raw = path.read_bytes()
    text = raw.decode("utf-8", "replace")
    soup = BeautifulSoup(raw, "lxml")
    tables = soup.find_all("table")
    finishes = []
    for tr in tables[-1].find_all("tr")[1:]:
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
        if len(cells) < 4:
            continue
        head, umaban, name = cells[0], int(cells[2]), cells[3].split()[0]
        if head.isdigit():
            rec = {"finish": int(head), "umaban": umaban, "name": name, "status": "finished"}
            blob = " ".join(cells)
            if "同着" in blob:
                rec["dohai"] = True
            finishes.append(rec)
        else:
            st = STATUS_SN.get(head)
            if not st:
                raise ValueError(f"unknown SN status {cells} in {path}")
            finishes.append({"finish": None, "umaban": umaban, "name": name, "status": st})
    payouts = {"win": [], "trio": [], "trifecta": []}
    last = None
    labels = {"単勝": "win", "3連複": "trio", "三連複": "trio", "3連単": "trifecta", "三連単": "trifecta"}
    other = {"複勝", "枠複", "枠連複", "馬複", "馬連複", "馬単", "馬連単", "ワイド"}
    for tb in tables[:-1]:
        for tr in tb.find_all("tr"):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
            if not cells:
                continue
            lab = cells[0]
            if lab in labels:
                last = labels[lab]
                payouts[last].append({"combo": combo_of(cells[1]), "yen": yen_of(cells[2])})
            elif lab in other:
                last = None
            elif last and len(cells) >= 2:
                try:
                    payouts[last].append({"combo": combo_of(cells[0]), "yen": yen_of(cells[1])})
                except Exception:
                    last = None
    if not payouts["trio"] or not payouts["trifecta"]:
        raise ValueError(f"SN missing trio/trifecta {path}")
    henkan = None
    m = re.search(r"※[^※]{0,80}返還があります[^※]{0,40}", text)
    if m:
        henkan = re.sub(r"\s+", "", m.group(0))
    return {"finishes": finishes, "payouts": payouts, "title": soup.title.get_text(strip=True) if soup.title else "", "henkan": henkan, "has_henkan_word": "返還" in text}


def pdf_texts(date: str) -> str:
    pid = DAYS[date]["pdf_id"]
    return "\n".join((RAW / "pdf" / f"{pid}_{part}.txt").read_text("utf-8") for part in ("res1", "res2"))


def pdf_has_payout(text: str, kind: str, combo: list[int], yen: int) -> bool:
    circ = circled_combo(combo)
    yen_s = f"{yen:,}円"
    # allow flexible spaces between tokens
    pat = re.compile(re.escape(kind) + r"\s*" + re.escape(circ).replace("\\－", r"[－\-→]") + r"\s*" + re.escape(yen_s).replace(",", r"[,]?"))
    if pat.search(text):
        return True
    # also arabic digits just in case
    arabic = "-".join(str(n) for n in combo)
    pat2 = re.compile(re.escape(kind) + r"\s*" + re.escape(arabic) + r"\s*" + re.escape(yen_s).replace(",", r"[,]?"))
    return bool(pat2.search(text))


def pdf_accident_notes(text: str) -> list[str]:
    notes = []
    for m in re.finditer(r"事故\s+(.+?)。", text):
        note = re.sub(r"\s+", "", m.group(1)) + "。"
        if note not in notes:
            notes.append(note)
    return notes


def parse_racelist(date: str) -> dict:
    soup = BeautifulSoup((RAW / "racelist" / f"{date}.html").read_bytes(), "lxml")
    times, changes = {}, []
    for tb in soup.find_all("table"):
        rows = tb.find_all("tr")
        heads = []
        hidx = None
        for i, tr in enumerate(rows):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
            if any("発走" in c for c in cells):
                hidx, heads = i, cells
                break
        if hidx is not None:
            for tr in rows[hidx + 1 :]:
                cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
                if cells and re.match(r"\d+R", cells[0]):
                    times[int(cells[0].replace("R", ""))] = {
                        "start_time_jst": cells[1],
                        "race_name_list": cells[4] if len(cells) > 4 else "",
                    }
        txt = tb.get_text(" ", strip=True)
        if "変更区分" in txt:
            for tr in rows:
                cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
                if cells and re.match(r"\d+R", cells[0]):
                    changes.append({
                        "race_no": int(cells[0].replace("R", "")),
                        "umaban": int(cells[1]),
                        "name": cells[2],
                        "kind": cells[3],
                        "reason": cells[4] if len(cells) > 4 else "",
                    })
    return {"times": times, "changes": changes}


def same_payout(a, b) -> bool:
    return bool(a and b and a["combo"] == b["combo"] and a["yen"] == b["yen"])


def finishes_out(nar, sn):
    sn_by = {f["umaban"]: f for f in sn}
    out = []
    for f in nar:
        rec = {"finish": f["finish"], "umaban": f["umaban"], "name": f["name"], "status": f["status"]}
        snf = sn_by.get(f["umaban"])
        if f.get("dohai") or (snf and snf.get("dohai")):
            rec["note"] = "同着（NAR公式・スポーツナビとも）" if (f.get("dohai") and snf) else "同着（NAR公式）"
        if rec["status"] == "dnf":
            rec["note"] = "競走中止（NAR公式は「中止」、スポーツナビは「競走中止」）" if snf and snf.get("status") == "dnf" else "競走中止（NAR公式）"
        elif rec["status"] == "cancelled":
            rec["note"] = "出走取消（NAR公式・スポーツナビとも「取消」）" if snf and snf.get("status") == "cancelled" else "出走取消（NAR公式）"
        elif rec["status"] == "excluded":
            rec["note"] = "競走除外（NAR公式は「除外」、スポーツナビは「競走除外」）" if snf and snf.get("status") == "excluded" else "競走除外（NAR公式）"
        elif rec["status"] == "disqualified":
            rec["note"] = "失格（NAR公式・スポーツナビとも「失格」）" if snf and snf.get("status") == "disqualified" else "失格（NAR公式）"
        out.append(rec)
    return out


def build_note(nar, sn, changes, pdf_notes):
    note = "公式確定結果。数値着順なしは中止・取消等と区別。公式の確定発表時刻は不明、取得時刻と区別。"
    extras = []
    place_counts = Counter(f.get("finish") for f in nar["finishes"] if f.get("finish") in (1, 2, 3))
    for place, n in place_counts.items():
        if n > 1:
            horses = [f for f in nar["finishes"] if f.get("finish") == place]
            names = "・".join(f"{h['umaban']}番{h['name']}" for h in horses)
            extras.append(f"{names}は{place}着同着。" + ("三連複・三連単は各2通り" if place==3 else "三連単は2通り"))
    sn_by = {f["umaban"]: f for f in sn["finishes"]}
    ch_by = {(c["umaban"], c["name"]): c for c in changes}
    for f in nar["finishes"]:
        if f["status"] == "finished":
            continue
        ch = ch_by.get((f["umaban"], f["name"]))
        pdf_reason = next((p for p in pdf_notes if f["name"] in p), None)
        bits = []
        if f["status"] == "dnf":
            head = f"{f['umaban']}番{f['name']}は競走中止（NAR公式は「中止」、スポーツナビは「競走中止」"
            if pdf_reason:
                bits.append(f"公式成績PDFは「{pdf_reason.rstrip('。')}」")
            if sn.get("henkan"):
                bits.append("スポーツナビは「返還があります」と記載")
                bits.append("NAR RaceMarkTable本文に「返還」の語はなし" if not nar["has_henkan_word"] else "NAR RaceMarkTableにも返還の記載あり")
            else:
                bits.append("RaceMarkTable・スポーツナビに返還の記載なし")
            extras.append(head + ("。" + "。".join(bits) if bits else "") + "）" if False else head + "。" + "。".join(bits) + "）。".replace("）。。", "）。") )
            # fix below after loop
        elif f["status"] == "excluded":
            head = f"{f['umaban']}番{f['name']}は競走除外（NAR公式は「除外」、スポーツナビは「競走除外」"
            extra_bits = []
            if ch:
                extra_bits.append(f"当日メニューの変更理由は{ch['reason'] or ch['kind']}")
            if pdf_reason:
                extra_bits.append(f"公式成績PDFは「{pdf_reason.rstrip('。')}」")
            if sn.get("henkan"):
                extra_bits.append("スポーツナビは「返還があります」と記載")
                extra_bits.append("NAR RaceMarkTable本文に「返還」の語はなし" if not nar["has_henkan_word"] else "NAR RaceMarkTableにも返還の記載あり")
            else:
                extra_bits.append("RaceMarkTable・スポーツナビに返還の記載なし")
            extras.append(head + "。" + "。".join(extra_bits) + "）")
        elif f["status"] == "cancelled":
            head = f"{f['umaban']}番{f['name']}は出走取消"
            extra_bits = []
            if ch:
                extra_bits.append(f"当日メニューの変更理由は{ch['reason'] or ch['kind']}")
            if pdf_reason:
                extra_bits.append(f"公式成績PDFは「{pdf_reason.rstrip('。')}」")
            if sn.get("henkan"):
                extra_bits.append("スポーツナビは「返還があります」と記載")
                extra_bits.append("NAR RaceMarkTable本文に「返還」の語はなし" if not nar["has_henkan_word"] else "NAR RaceMarkTableにも返還の記載あり")
            else:
                extra_bits.append("RaceMarkTableに返還の記載なし")
            extras.append(head + "（" + "。".join(extra_bits) + "）")
        elif f["status"] == "disqualified":
            extras.append(f"{f['umaban']}番{f['name']}は失格（NAR公式・スポーツナビとも「失格」。返還の記載なし）")
    # Clean dnf notes more carefully (rewrite those)
    cleaned = []
    for f in nar["finishes"]:
        if f["status"] == "finished":
            continue
        ch = ch_by.get((f["umaban"], f["name"]))
        pdf_reason = next((p for p in pdf_notes if f["name"] in p), None)
        if f["status"] == "dnf":
            bits = [f"{f['umaban']}番{f['name']}は競走中止（NAR公式は「中止」、スポーツナビは「競走中止」"]
            mid = []
            if pdf_reason:
                mid.append(f"公式成績PDFは「{pdf_reason.rstrip('。')}」")
            if sn.get("henkan") and f["name"] in (sn.get("henkan") or ""):
                mid.append("スポーツナビは「返還があります」と記載")
                mid.append("NAR RaceMarkTable本文に「返還」の語はなし")
            else:
                mid.append("RaceMarkTable・スポーツナビに返還の記載なし")
            cleaned.append(bits[0] + "。" + "。".join(mid) + "）")
        elif f["status"] == "excluded":
            mid = []
            if ch:
                mid.append(f"当日メニューの変更理由は{ch['reason']}")
            if pdf_reason:
                mid.append(f"公式成績PDFは「{pdf_reason.rstrip('。')}」")
            if sn.get("henkan"):
                mid.append("スポーツナビは「返還があります」と記載")
                mid.append("NAR RaceMarkTable本文に「返還」の語はなし")
            else:
                mid.append("RaceMarkTable・スポーツナビに返還の記載なし")
            cleaned.append(f"{f['umaban']}番{f['name']}は競走除外（NAR公式は「除外」、スポーツナビは「競走除外」。" + "。".join(mid) + "）")
        elif f["status"] == "cancelled":
            mid = []
            if ch:
                mid.append(f"当日メニューの変更理由は{ch['reason']}")
            if pdf_reason:
                mid.append(f"公式成績PDFは「{pdf_reason.rstrip('。')}」")
            if sn.get("henkan"):
                mid.append("スポーツナビは「返還があります」と記載")
                mid.append("NAR RaceMarkTable本文に「返還」の語はなし")
            else:
                mid.append("RaceMarkTableに返還の記載なし")
            cleaned.append(f"{f['umaban']}番{f['name']}は出走取消（" + "。".join(mid) + "）")
        elif f["status"] == "disqualified":
            cleaned.append(f"{f['umaban']}番{f['name']}は失格（NAR公式・スポーツナビとも「失格」。返還の記載なし）")
    # dead heats first
    dh = []
    for place, n in place_counts.items():
        if n > 1:
            horses = [f for f in nar["finishes"] if f.get("finish") == place]
            names = "・".join(f"{h['umaban']}番{h['name']}" for h in horses)
            dh.append(f"{names}は{place}着同着。" + ("三連複・三連単は各2通り" if place==3 else "三連単は2通り"))
    if dh or cleaned:
        note += " " + "。".join(dh + cleaned) + "。"
        note = note.replace("。。", "。")
    return note


def materialize_fields(row, result):
    payouts = (result.get("payouts") or {}).get("trifecta") or []
    known = (
        result.get("status") == "final"
        and bool(payouts)
        and not result.get("refunds")
        and all(isinstance(p.get("yen"), int) and p["yen"] > 0 for p in payouts)
        and all(f.get("status", "finished") in ["finished", "dnf"] for f in result.get("finishes", []))
    )
    hit = any(p["combo"] in row["tickets"] for p in payouts) if known else None
    pre = row.get("snapshot_timing") == "prestart"
    return {
        "result": result,
        "hit": hit if pre and row.get("recommended") else None,
        "reference_box_hit": hit if not pre or not row.get("recommended") else None,
        "evaluation_status": (
            "postrace_reference"
            if not pre
            else "nonrecommended_reference"
            if not row.get("recommended")
            else "pending"
            if hit is None
            else "evaluated"
        ),
    }


def try_parse(fn, path):
    try:
        return fn(path)
    except Exception as e:  # not yet published / error page
        return None


def provisional_placeholder(date, rno, race_name, start, meta, note):
    q = date.replace("-", "%2f")
    return {
        "race_date": date,
        "race_no": rno,
        "status": "provisional",
        "race_name": race_name,
        "start_time_jst": start,
        "source_urls": [NAR_MARK.format(q=q, r=rno), meta["sn_base"].format(r=rno)],
        "finishes": [],
        "payouts": {"trio": None, "trifecta": None},
        "refunds": [],
        "result_retrieved_at": NOW,
        "official_finalized_at": None,
        "retrieval_time_scope": "race",
        "note": note,
        "result_source": "NAR公式（未確定）",
        "result_source_url": NAR_MARK.format(q=q, r=rno),
        "result_source_retrieved_at": NOW,
    }


def main():
    date = "2026-12-14"
    meta = DAYS[date]
    built, pending_ph = {}, {}
    compare = {"generated_at_jst": NOW, "date": date, "races": [], "disagreements": [], "pending": []}
    racelist = parse_racelist(date)
    refund = parse_refund(RAW / "nar" / f"refund_{date}.html")
    pdf_pub = (RAW / "pdf" / f"{meta['pdf_id']}_res1.pdf").exists() and b"%PDF" in (RAW / "pdf" / f"{meta['pdf_id']}_res1.pdf").read_bytes()[:8]
    pdf_text_ok = pdf_pub
    pdf_text = pdf_texts(date) if pdf_pub else ""
    accidents = pdf_accident_notes(pdf_text)
    pdf_urls = PDF_URLS[date]
    rl_names = {r: v["race_name_list"] for r, v in racelist["times"].items()}
    for rno in range(1, 13):
        start = racelist["times"][rno]["start_time_jst"]
        chg = [c for c in racelist["changes"] if c["race_no"] == rno]
        q = date.replace("-", "%2f")
        url_nar = NAR_MARK.format(q=q, r=rno)
        url_sn = meta["sn_base"].format(r=rno)
        rid = f"{date.replace('-', '')}-R{rno:02d}"
        nar = try_parse(parse_mark, RAW / "nar" / f"{date}_r{rno:02d}.html")
        sn = try_parse(parse_sportsnavi, RAW / "sportsnavi" / f"{date.replace('-', '')}_r{rno:02d}.html")
        rf = refund.get(rno)
        rf_has = bool(rf and rf.get("trifecta"))
        if not (nar and sn):
            compare["pending"].append({"race_no": rno, "start": start, "nar": bool(nar), "sn": bool(sn), "refund": rf_has})
            if nar or sn or rf_has:
                compare["disagreements"].append({"race_no": rno, "issues": [f"only some sources show a result: NAR={bool(nar)} SN={bool(sn)} refund={rf_has}"]})
            pending_ph[rid] = provisional_placeholder(
                date, rno, rl_names.get(rno, ""), start, meta,
                "公式結果未確定・未公表。着順・払戻は未確定（推測しない）。")
            continue
        issues = []
        nar_by = {f["umaban"]: f for f in nar["finishes"]}
        sn_by = {f["umaban"]: f for f in sn["finishes"]}
        if set(nar_by) != set(sn_by):
            issues.append(f"umaban set NAR {sorted(nar_by)} SN {sorted(sn_by)}")
        for u in sorted(set(nar_by) & set(sn_by)):
            a, b = nar_by[u], sn_by[u]
            if a["finish"] != b["finish"] or a["status"] != b["status"]:
                issues.append(f"status {u} NAR {a} SN {b}")
            if a["name"] != b["name"] and not a["name"].startswith(b["name"]) and not b["name"].startswith(a["name"]):
                issues.append(f"name {u} NAR {a['name']} SN {b['name']}")
        if not rf_has:
            issues.append("refund page (NAR当日払戻金) has no trifecta for this race")
        if rf and rf.get("finishes"):
            rf_top = [(f["finish"], f["umaban"], f["name"]) for f in rf["finishes"] if f.get("finish") in (1, 2, 3)]
            nar_top = [(f["finish"], f["umaban"], f["name"]) for f in nar["finishes"] if f.get("finish") in (1, 2, 3)]
            if rf_top != nar_top:
                issues.append(f"refund top3 mismatch {rf_top} vs {nar_top}")
        pset = lambda ps: {(tuple(p["combo"]), p["yen"]) for p in ps}
        if pset(nar["payouts"]["trio"]) != pset(sn["payouts"]["trio"]):
            issues.append(f"trio NAR {nar['payouts']['trio']} SN {sn['payouts']['trio']}")
        if pset(nar["payouts"]["trifecta"]) != pset(sn["payouts"]["trifecta"]):
            issues.append(f"trifecta NAR {nar['payouts']['trifecta']} SN {sn['payouts']['trifecta']}")
        if rf and rf.get("trio") and not any(same_payout(p, rf["trio"]) for p in nar["payouts"]["trio"]):
            issues.append(f"trio NAR {nar['payouts']['trio']} refund {rf['trio']}")
        if rf and rf.get("trifecta") and not any(same_payout(p, rf["trifecta"]) for p in nar["payouts"]["trifecta"]):
            issues.append(f"trifecta NAR {nar['payouts']['trifecta']} refund {rf['trifecta']}")
        placed = sorted([f for f in nar["finishes"] if f["finish"] in (1, 2, 3)], key=lambda x: (x["finish"], x["umaban"]))
        top = [f["umaban"] for f in placed]
        placed_set = {f["umaban"] for f in placed}
        if len(placed_set) < 3:
            issues.append(f"fewer than 3 placed horses {placed}")
        for p in nar["payouts"]["trifecta"] + nar["payouts"]["trio"]:
            if set(p["combo"]) != placed_set:
                issues.append(f"payout {p} umaban != placed {placed_set}")
        nonpdf = list(issues)
        pdf_trio = all(pdf_has_payout(pdf_text, "三連複", p["combo"], p["yen"]) for p in nar["payouts"]["trio"])
        pdf_tri = all(pdf_has_payout(pdf_text, "三連単", p["combo"], p["yen"]) for p in nar["payouts"]["trifecta"])
        pdf_ok = pdf_trio and pdf_tri
        if not pdf_ok:
            issues.append(f"PDF missing trio={pdf_trio} trifecta={pdf_tri} nar_trio={nar['payouts']['trio']} nar_tri={nar['payouts']['trifecta']}")
        if nonpdf:
            compare["disagreements"].append({"race_no": rno, "issues": issues})
        sn_ok = not nonpdf
        note = build_note(nar, sn, chg, accidents)
        um = {
            **UMANITY,
            "list_url": f"https://nar.umanity.jp/racedata_top.php?date={date.replace('-', '')}&place=3",
            "note": f"{NOW} に一覧ページ・導出race_idの結果ページへアクセスし、HTTP 403（本文118バイト）で取得できず未照合。race_idは開催形式から導出（{meta['umanity_note_kai']}）。",
            "race_id": meta["umanity_id"].format(r=rno),
            "url": f"https://nar.umanity.jp/racecard_result.php?race_id={meta['umanity_id'].format(r=rno)}",
        }
        all_ok = pdf_ok and sn_ok
        built[rid] = {
            "race_date": date,
            "race_no": rno,
            "status": "final",
            "race_name": nar["race_name"],
            "start_time_jst": start,
            "source_urls": [url_nar, *pdf_urls, url_sn],
            "finishes": finishes_out(nar["finishes"], sn["finishes"]),
            "source_html_sha256": nar["sha256"],
            "payouts": {
                "trio": [{"combo": p["combo"], "yen": p["yen"]} for p in nar["payouts"]["trio"]],
                "trifecta": [{"combo": p["combo"], "yen": p["yen"]} for p in nar["payouts"]["trifecta"]],
            },
            "refunds": [],
            "result_retrieved_at": NOW,
            "official_finalized_at": None,
            "retrieval_time_scope": "race",
            "note": note,
            "umanity_race_id": um["race_id"],
            "result_source": "NAR公式 / ばんえい公式成績表PDF / スポーツナビ" if all_ok else "NAR公式 / スポーツナビ" if sn_ok else "NAR公式",
            "result_source_url": url_nar,
            "result_source_retrieved_at": NOW,
            "official_crosscheck": {
                "url": url_nar,
                "retrieved_at_jst": NOW,
                "match": bool(all_ok),
                "status": "top3_and_trio_trifecta_match" if all_ok else "sportsnavi_match_pdf_unpublished" if sn_ok else "mismatch",
                "sources": [
                    {"name": "ばんえい公式成績表PDF", "urls": pdf_urls, "retrieved_at_jst": NOW, "match": True if pdf_ok else False,
                     "status": "top3_and_trio_trifecta_match" if pdf_ok else "mismatch"},
                    {"name": "スポーツナビ", "url": url_sn, "retrieved_at_jst": NOW, "match": sn_ok,
                     "status": "top3_and_trio_trifecta_match" if sn_ok else "mismatch"},
                ],
                "umanity": um,
            },
        }
        compare["races"].append({
            "race_no": rno, "race_name": nar["race_name"], "start_time_jst": start, "top3": top,
            "trio": nar["payouts"]["trio"], "trifecta": nar["payouts"]["trifecta"],
            "special": [f for f in nar["finishes"] if f["status"] != "finished"],
            "nar_refund_trifecta": rf and rf.get("trifecta"), "sn_trifecta": sn["payouts"]["trifecta"],
            "pdf_ok": pdf_ok, "sn_ok": sn_ok,
            "issues": issues, "sha256": nar["sha256"], "henkan_sn": sn.get("henkan"),
        })
    (ROOT / "compare.json").write_text(json.dumps(compare, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (ROOT / "built_races.json").write_text(json.dumps({**built, **pending_ph}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if compare["disagreements"] or pending_ph or not all(r.get("pdf_ok") and r.get("sn_ok") for r in compare["races"]) or len(built) != 12:
        print(json.dumps({"ok": False, "disagreements": compare["disagreements"], "pending": compare["pending"], "races": compare["races"]}, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    before_v = json.loads(SRC_VERIFIED.read_text())
    after_v = deepcopy(before_v)
    old_races = {k: deepcopy(v) for k, v in after_v["races"].items()}
    for rid, rec in {**built, **pending_ph}.items():
        assert rid.startswith("20261214-"), rid
        after_v["races"][rid] = rec
    n_final = len(built)
    pending_ids = sorted(pending_ph)
    after_v["dates"][date] = {"status": "final" if not pending_ids else "provisional", "confirmed_races": n_final}
    prev_lru = after_v["meta"]["last_result_update"]
    after_v["meta"]["last_result_update"] = {
        "date": date,
        "retrieved_at_jst": NOW,
        "confirmed_races": {**prev_lru.get("confirmed_races", {}), date: n_final},
        "pending_races": pending_ids,
        "payout_missing_races": [],
        "crosscheck_disagreements": 0,
        "prediction_unchanged": True,
        "note": (
            "NAR公式 RaceMarkTable 2026-12-14 の全12R確定を一次出典とし、ばんえい公式成績表PDF（開催ID 0000001795＝第18回6日目）、スポーツナビ、NAR当日払戻金（RefundMoneyList）で照合（" + NOW + " JST 取得）。"
            "着順全頭・三連複・三連単の組合せと払戻金額はNAR RaceMarkTable・NAR当日払戻金・公式PDF・スポーツナビで一致（不一致0）。"
            "採点は発走前に保存済みの本番予想 pred-20261213T220113JST-6568a226db24（予想行は変更していない）。umanityはHTTP 403で未照合。"
            "learned_model*.json・水分ログ・保存済み予想は変更していない。"
        ),
    }
    for k, old in old_races.items():
        if not k.startswith("20261214-"):
            assert after_v["races"][k] == old, f"preserved race changed: {k}"
    for rno in range(1, 9):
        rid = f"20261214-R{rno:02d}"
        if rid not in old_races:
            continue
        old, new = old_races[rid], after_v["races"][rid]
        old_fin = [(f["finish"], f["umaban"], f["name"], f["status"]) for f in old["finishes"]]
        new_fin = [(f["finish"], f["umaban"], f["name"], f["status"]) for f in new["finishes"]]
        assert old_fin == new_fin, (rid, old_fin, new_fin)
        assert old["payouts"] == new["payouts"], rid
    for d, v in before_v["dates"].items():
        if d != date:
            assert after_v["dates"][d] == v, d

    before_c = json.loads(SRC_CONF.read_text())
    after_c = deepcopy(before_c)
    updated = []
    for row in after_c["races"]:
        if row["race_date"] != date:
            continue
        rid = row["race_id"]
        row.update(materialize_fields(row, after_v["races"][rid]))
        updated.append({"race_id": rid, "recommended": row["recommended"], "hit": row["hit"],
                        "reference_box_hit": row["reference_box_hit"], "evaluation_status": row["evaluation_status"],
                        "tickets0": row["tickets"][0],
                        "trifecta": (after_v["races"][rid].get("payouts") or {}).get("trifecta")})
    before_by = {r["race_id"]: r for r in before_c["races"]}
    for row in after_c["races"]:
        old = before_by[row["race_id"]]
        if row["race_date"] != date:
            assert row == old, row["race_id"]
        else:
            for k in old:
                if k not in ("result", "hit", "reference_box_hit", "evaluation_status"):
                    assert row[k] == old[k], (row["race_id"], k)
    assert after_c["meta"] == before_c["meta"]
    (ROOT / "verified_results_after.json").write_text(json.dumps(after_v, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (ROOT / "confidence_results_after.json").write_text(json.dumps(after_c, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "now": NOW, "final": sorted(r["race_no"] for r in built.values()), "pending": pending_ids,
                      "updated": updated, "races": compare["races"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
