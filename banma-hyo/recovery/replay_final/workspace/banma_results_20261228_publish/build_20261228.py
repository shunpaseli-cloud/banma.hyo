#!/usr/bin/env python3
"""2026-12-28 official results (partial) -> verified/confidence JSON, following 12/21 partial procedure (NAR RaceMarkTable + RefundMoneyList)."""
from __future__ import annotations
import hashlib, json, sys, importlib.util
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path

spec = importlib.util.spec_from_file_location("b", "/workspace/banma_results_20261228_publish/build_20261214_ref.py")
b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)

JST = timezone(timedelta(hours=9))
ROOT = Path("/workspace/banma_results_20261228_publish")
RAW = ROOT / "raw"
REPO = ROOT / "repo/frontend"
DATE = "2026-12-28"
NOW = datetime.fromtimestamp((RAW / "nar" / f"refund_{DATE}.html").stat().st_mtime, JST).replace(microsecond=0).isoformat()
NAR_MARK = b.NAR_MARK
REFUND_URL = "https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RefundMoneyList?k_raceDate=2026%2f12%2f28&k_babaCode=3"
STARTS = {1: "13:50", 2: "14:20", 3: "14:50", 4: "15:20", 5: "15:55", 6: "16:30", 7: "17:00", 8: "17:35", 9: "18:10", 10: "18:45", 11: "19:20", 12: "19:55"}
LIST_NAMES = {9: "ヴィクトリア 仙台 ２周年Ｂ３－３", 10: "三浦圭太＆裕美 結婚式記念Ｂ２－５混合", 11: "特別 地吹雪賞３歳以上選抜定量", 12: "Ｂ１－４"}

refund = b.parse_refund(RAW / "nar" / f"refund_{DATE}.html")
built, pending = {}, {}
compare = {"generated_at_jst": NOW, "races": [], "disagreements": [], "pending": []}
q = DATE.replace("-", "%2f")
for rno in range(1, 13):
    rid = f"20261228-R{rno:02d}"
    url = NAR_MARK.format(q=q, r=rno)
    nar = b.try_parse(b.parse_mark, RAW / "nar" / f"{DATE}_r{rno:02d}.html")
    rf = refund.get(rno)
    rf_has = bool(rf and rf.get("trifecta"))
    if not nar:
        if rf_has:
            compare["disagreements"].append({"race_no": rno, "issue": "refund has trifecta but RaceMarkTable missing"})
        compare["pending"].append(rno)
        pending[rid] = {
            "race_date": DATE, "race_no": rno, "status": "provisional", "race_name": LIST_NAMES[rno],
            "start_time_jst": STARTS[rno], "source_urls": [url], "finishes": [],
            "payouts": {"trio": None, "trifecta": None}, "refunds": [], "result_retrieved_at": NOW,
            "official_finalized_at": None, "retrieval_time_scope": "race",
            "note": f"公式結果未確定・未公表（発走 {STARTS[rno]} JST）。",
        }
        continue
    issues = []
    if not rf_has:
        issues.append("refund page has no trifecta")
    if rf and rf.get("finishes"):
        rf_top = [(f["finish"], f["umaban"], f["name"]) for f in rf["finishes"] if f.get("finish") in (1, 2, 3)]
        nar_top = [(f["finish"], f["umaban"], f["name"]) for f in nar["finishes"] if f.get("finish") in (1, 2, 3)]
        if rf_top != nar_top:
            issues.append(f"refund top3 mismatch {rf_top} vs {nar_top}")
    if rf and rf.get("trio") and not any(b.same_payout(p, rf["trio"]) for p in nar["payouts"]["trio"]):
        issues.append("trio mismatch refund")
    if rf and rf.get("trifecta") and not any(b.same_payout(p, rf["trifecta"]) for p in nar["payouts"]["trifecta"]):
        issues.append("trifecta mismatch refund")
    placed = sorted([f for f in nar["finishes"] if f["finish"] in (1, 2, 3)], key=lambda x: (x["finish"], x["umaban"]))
    placed_set = {f["umaban"] for f in placed}
    if len(placed_set) < 3:
        issues.append("fewer than 3 placed")
    for p in nar["payouts"]["trifecta"] + nar["payouts"]["trio"]:
        if set(p["combo"]) != placed_set:
            issues.append(f"payout {p} != placed {placed_set}")
    special = [f for f in nar["finishes"] if f["status"] != "finished" or f.get("dohai")]
    if special:
        issues.append(f"special statuses present, review note: {special}")
    if issues:
        compare["disagreements"].append({"race_no": rno, "issues": issues})
    built[rid] = {
        "race_date": DATE, "race_no": rno, "status": "final", "race_name": nar["race_name"],
        "start_time_jst": STARTS[rno], "source_urls": [url, REFUND_URL],
        "finishes": [dict(f) for f in nar["finishes"]],
        "source_html_sha256": nar["sha256"],
        "payouts": {
            "trio": [{"combo": p["combo"], "yen": p["yen"]} for p in nar["payouts"]["trio"]],
            "trifecta": [{"combo": p["combo"], "yen": p["yen"]} for p in nar["payouts"]["trifecta"]],
        },
        "refunds": [], "result_retrieved_at": NOW, "official_finalized_at": None, "retrieval_time_scope": "race",
        "note": "公式確定結果。数値着順なしは中止・取消等と区別。公式の確定発表時刻は不明、取得時刻と区別。",
        "result_source": "NAR公式 RaceMarkTable / NAR RefundMoneyList",
        "result_source_url": url, "result_source_retrieved_at": NOW,
        "official_track_moisture_pct": nar["moisture"],
        "official_crosscheck": {
            "url": url, "retrieved_at_jst": NOW, "match": not issues, "status": "top3_and_trio_trifecta_match",
            "sources": [{"name": "NAR 払戻金一覧 RefundMoneyList", "url": REFUND_URL, "retrieved_at_jst": NOW, "match": not issues, "status": "trio_trifecta_match"}],
            "unavailable_sources": ["スポーツナビ・ばんえい公式成績表PDF（今回未照合）"],
        },
    }
    compare["races"].append({"race_no": rno, "top3": [(f["finish"], f["umaban"], f["name"]) for f in placed],
                             "trifecta": nar["payouts"]["trifecta"], "trio": nar["payouts"]["trio"], "moisture": nar["moisture"], "issues": issues})

(ROOT / "compare.json").write_text(json.dumps(compare, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
if compare["disagreements"]:
    print(json.dumps(compare, ensure_ascii=False, indent=1)); sys.exit(1)

n_final = len(built)
pending_ids = sorted(pending)
before_v = json.loads((REPO / "src/data/verified_results.json").read_text(encoding="utf-8"))
after_v = deepcopy(before_v)
for rid, rec in {**built, **pending}.items():
    assert rid not in after_v["races"], rid
    after_v["races"][rid] = rec
after_v["dates"][DATE] = {"status": "final" if not pending_ids else "provisional", "confirmed_races": n_final, **({} if not pending_ids else {"note": f"{n_final}/12R確定（残りは未確定）"})}
prev = after_v["meta"]["last_result_update"]
pend_txt = ", ".join(f"{int(x[-2:])}R" for x in pending_ids) or "なし"
after_v["meta"]["last_result_update"] = {
    "date": DATE, "retrieved_at_jst": NOW,
    "confirmed_races": {**prev.get("confirmed_races", {}), DATE: n_final},
    "pending_races": pending_ids, "payout_missing_races": [], "crosscheck_disagreements": 0, "prediction_unchanged": True,
    "note": f"NAR公式 RaceMarkTable 2026-12-28 の確定{n_final}Rを一次出典とし、NAR RefundMoneyList で三連複・三連単を照合（不一致0）。スポーツナビ・ばんえい公式成績表PDFは今回未照合。未確定: {pend_txt}。",
}
for k, old in before_v["races"].items():
    assert after_v["races"][k] == old, k

before_c = json.loads((REPO / "src/data/confidence-results.json").read_text(encoding="utf-8"))
after_c = deepcopy(before_c)
updated = []
for row in after_c["races"]:
    if row["race_date"] != DATE:
        continue
    row.update(b.materialize_fields(row, after_v["races"][row["race_id"]]))
    res = row["result"]
    updated.append({"race_id": row["race_id"], "recommended": row["recommended"], "box": row["tickets"][0],
                    "hit": row["hit"], "reference_box_hit": row["reference_box_hit"], "evaluation_status": row["evaluation_status"],
                    "status": res["status"],
                    "top3": [(f["finish"], f["umaban"], f["name"]) for f in res["finishes"] if f.get("finish") in (1, 2, 3)],
                    "trifecta": (res.get("payouts") or {}).get("trifecta"),
                    "moisture": row["moisture"].get("measured_pct")})
bb = {r["race_id"]: r for r in before_c["races"]}
for row in after_c["races"]:
    old = bb[row["race_id"]]
    if row["race_date"] != DATE:
        assert row == old
    else:
        for k in old:
            if k not in ("result", "hit", "reference_box_hit", "evaluation_status"):
                assert row[k] == old[k], (row["race_id"], k)
assert after_c["meta"] == before_c["meta"]
assert len(updated) == 12

vt = json.dumps(after_v, ensure_ascii=False, indent=2) + "\n"
ct = json.dumps(after_c, ensure_ascii=False, indent=1) + "\n"
for base in ("src/data", "public"):
    (REPO / base / ("verified_results.json" if base == "src/data" else "verified-results.json")).write_text(vt, encoding="utf-8")
    (REPO / base / ("confidence-results.json")).write_text(ct, encoding="utf-8")
(ROOT / "build_out.json").write_text(json.dumps({"now": NOW, "final": n_final, "pending": pending_ids, "updated": updated, "compare": compare}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"now": NOW, "final": n_final, "pending": pending_ids, "updated": updated}, ensure_ascii=False, indent=1))
