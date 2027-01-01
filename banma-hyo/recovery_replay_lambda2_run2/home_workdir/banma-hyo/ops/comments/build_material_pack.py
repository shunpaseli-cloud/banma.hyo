#!/usr/bin/env python3
"""ばん馬表 コラム用の材料パック作成。

使い方:
  python3 ops/comments/build_material_pack.py 20270102 [--pred PATH] [--out DIR]

出力（既存ファイルは上書きしない。出力先があれば *_r2, *_r3 ... を新しく作る）:
  ops/comments/packs/<YYYYMMDD>/material_pack.json
  ops/comments/packs/<YYYYMMDD>/material_pack.md

材料は発走前データだけ。オッズ・人気・当日の馬体重・対象日以降の結果は入れない。
"""
import argparse, csv, glob, json, os, re, sys, unicodedata
from datetime import date, datetime
from pathlib import Path

ROOT = Path("/home/workdir/banma-hyo")
REPO_DATA = ROOT / "validations/prod_publish_20270102/repo/frontend/src/data"
CLEAN = Path("/workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json")

def jload(p):
    with open(p, encoding="utf-8-sig") as f:
        return json.load(f)

def nfkc(s):
    return unicodedata.normalize("NFKC", s or "")

def iso(d8):
    d8 = d8.replace("-", "")
    return f"{d8[:4]}-{d8[4:6]}-{d8[6:8]}"

def md_date(iso_d):
    y, m, d = iso_d.split("-")
    return f"{int(m)}月{int(d)}日"

def parse_time(t):
    """'2.24.7' / '2:24.7' / '2247' -> 秒"""
    if t is None:
        return None
    t = str(t).strip()
    if not t:
        return None
    m = re.match(r"^(\d+)[.:](\d\d)[.:](\d)$", t)
    if m:
        return int(m[1]) * 60 + int(m[2]) + int(m[3]) / 10
    if re.match(r"^\d{3,4}$", t):
        t = t.zfill(4)
        return int(t[:-3]) * 60 + int(t[-3:-1]) + int(t[-1]) / 10
    return None

def fmt_time(sec):
    if sec is None:
        return None
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m}分{s:04.1f}秒"

# ---------------------------------------------------------------- history
def build_history(target_iso):
    """horse name -> list of past starts (date < target), newest first."""
    starts = {}   # (race_id, name) -> dict
    race_meta = {}  # race_id -> dict

    def put(rid, name, **kw):
        key = (rid, name)
        cur = starts.setdefault(key, {"race_id": rid, "name": name})
        for k, v in kw.items():
            if v is None:
                continue
            if k == "jockey" and cur.get("jockey") and len(str(cur["jockey"])) >= len(str(v)):
                continue
            if cur.get(k) is None or k not in cur:
                cur[k] = v
            elif k == "jockey":
                cur[k] = v

    # 1) official clean results (through 2026-11-08): finish, time, sled, jockey(3 chars)
    if CLEAN.exists():
        d = jload(CLEAN)
        for r in d["races"]:
            if r["date"] >= target_iso:
                continue
            rid = f"{r['date'].replace('-', '')}-R{int(r['race_no']):02d}"
            md = r.get("metadata", {})
            race_meta.setdefault(rid, {})
            race_meta[rid].setdefault("class", md.get("race_class_raw"))
            race_meta[rid].setdefault("race_name", md.get("race_name_official"))
            race_meta[rid].setdefault("moisture_actual", md.get("actual_moisture_pct"))
            race_meta[rid]["date"] = r["date"]
            for h in r.get("horses", []):
                raw = h.get("pdf_raw_row") or ""
                put(rid, h["name"], date=r["date"], umaban=h.get("horse_no"),
                    finish=h.get("finish") if h.get("status") == "finished" else None,
                    status=h.get("status"), sled=h.get("sled_weight_kg"),
                    jockey=h.get("jockey"), time_sec=parse_time(h.get("finish_time_raw")),
                    sex=h.get("sex"), age=h.get("age"))

    # 2) racecards (jockey full name, sled, reduction mark, class)
    card_files = []
    card_files += sorted(glob.glob(str(REPO_DATA / "past/races_*.json")))
    card_files += sorted(glob.glob(str(REPO_DATA / "racecards/racecard_*.json")))
    card_files += sorted(glob.glob(str(ROOT / "ops/cache/pdf/racecard_*.json")))
    for p in card_files:
        try:
            d = jload(p)
        except Exception:
            continue
        rs = d if isinstance(d, list) else d.get("races", [])
        if isinstance(rs, dict):
            rs = list(rs.values())
        for r in rs:
            rd = r.get("race_date")
            if not rd or rd >= target_iso:
                continue
            rid = r["race_id"]
            race_meta.setdefault(rid, {})
            race_meta[rid]["date"] = rd
            cls = r.get("class")
            nm = r.get("name") or r.get("race_name") or ""
            if not cls:
                m = re.search(r"([A-D][0-9]?(?:-[0-9]+)?|オープン|２歳|３歳)\s*$", nfkc(nm))
                cls = m.group(1) if m else None
            if cls:
                race_meta[rid]["class"] = cls
            race_meta[rid].setdefault("race_name", nm)
            for e in r.get("entries", []):
                put(rid, e["name"], date=rd, umaban=e.get("umaban"), sled=e.get("sled_weight"),
                    jockey=e.get("jockey"), reduction=e.get("weight_reduction"),
                    sex=e.get("sex"), age=e.get("age"))
                if e.get("weight_reduction"):
                    starts[(rid, e["name"])]["reduction"] = e.get("weight_reduction")

    # 3) results (finish, time)
    res_files = [str(REPO_DATA / "results_from_pdf.json")] + sorted(glob.glob(str(ROOT / "ops/cache/pdf/results_*.json")))
    for p in res_files:
        if not os.path.exists(p):
            continue
        d = jload(p)
        rs = d["races"] if isinstance(d, dict) and "races" in d else d
        for rid, rows in rs.items():
            rd = iso(rid[:8])
            if rd >= target_iso:
                continue
            race_meta.setdefault(rid, {})["date"] = rd
            for h in rows:
                fin = h.get("finish")
                put(rid, h["name"], date=rd, umaban=h.get("umaban"),
                    finish=fin if isinstance(fin, int) else None,
                    time_sec=h.get("time_sec") or parse_time(h.get("time")),
                    sled=h.get("sled_weight"))
    # verified results (finish only; covers dates missing elsewhere)
    vp = REPO_DATA / "verified_results.json"
    if vp.exists():
        d = jload(vp)
        for rid, r in d["races"].items():
            rd = r.get("race_date") or iso(rid[:8])
            if rd >= target_iso or r.get("status") != "final":
                continue
            race_meta.setdefault(rid, {})["date"] = rd
            if r.get("race_name"):
                race_meta[rid].setdefault("class", nfkc(r["race_name"]))
            for h in r.get("finishes", []):
                put(rid, h["name"], date=rd, umaban=h.get("umaban"),
                    finish=h.get("finish") if h.get("status") == "finished" else None,
                    status=h.get("status"))

    by_horse = {}
    for (rid, name), s in starts.items():
        s.setdefault("date", race_meta.get(rid, {}).get("date"))
        if not s.get("date") or s["date"] >= target_iso:
            continue
        m = race_meta.get(rid, {})
        s["class"] = re.sub(r"\s+", "", nfkc(m.get("class"))) if m.get("class") else None
        s["race_no"] = int(rid.split("-R")[1]) if "-R" in rid else None
        by_horse.setdefault(name, []).append(s)
    for name in by_horse:
        by_horse[name].sort(key=lambda s: (s["date"], s.get("race_no") or 0), reverse=True)
    # field size per race
    field = {}
    for (rid, name), s in starts.items():
        field[rid] = field.get(rid, 0) + 1
    return by_horse, field

# ---------------------------------------------------------------- target card
def load_card(target8):
    cands = [ROOT / f"ops/cache/pdf/racecard_{target8}.json",
             REPO_DATA / f"racecards/racecard_{iso(target8)}.json"]
    for p in cands:
        if p.exists():
            d = jload(p)
            rs = d if isinstance(d, list) else d.get("races", [])
            return p, rs
    raise SystemExit(f"出走表キャッシュが見つかりません: {target8}")

def load_pred(target8, pred_arg):
    """returns race_id -> dict(box_order, recommended, confidence, moisture, layer, ranks{umaban:(rank,score)}, source)"""
    out = {}
    snap = REPO_DATA / "prediction_snapshot.json"
    if pred_arg is None and snap.exists():
        d = jload(snap)
        rows = [r for r in d["races"] if isinstance(r, dict) and str(r.get("race_id", "")).startswith(target8)]
        if rows:
            for r in rows:
                sm = r.get("selection_meta", {})
                order = [int(re.match(r"(\d+)番", s).group(1)) for s in sm.get("box_horses", [])] or (r.get("tickets") or [[]])[0]
                ranks = {}
                for p in r.get("predictions", []):
                    u = int(p["horse_id"][-2:])
                    ranks[u] = (p.get("pred_rank"), p.get("score"))
                moist = r.get("moisture") or {}
                out[r["race_id"]] = {
                    "box_order": order, "recommended": r.get("recommended"), "confidence": r.get("confidence"),
                    "moisture_pct": moist.get("model_selection_pct", sm.get("track_moisture")),
                    "moisture_stage": (moist.get("v2") or {}).get("stage"),
                    "is_grade": sm.get("is_grade"), "ranks": ranks,
                    "graded_replacement": sm.get("graded_replacement"),
                "race_name": r.get("race_name"), "post_time": (r.get("scheduled_start_at") or "")[11:16] or None,
                    "source": str(snap),
                }
            for dd2 in [Path(p).parent for p in glob.glob(str(ROOT / f"shadow_records/*/prod/{target8}/races.csv"))]:
                for q in csv.DictReader(open(dd2 / "races.csv", encoding="utf-8-sig")):
                    if q["race_id"] in out:
                        out[q["race_id"]]["layer"] = q.get("layer")
            return out
    # fallback: shadow/prod dir with rows.json + horses.csv (+ graded_p4_boxes_publish.csv)
    dirs = [Path(pred_arg)] if pred_arg else []
    dirs += [Path(p).parent for p in glob.glob(str(ROOT / f"shadow_records/*/prod/{target8}/rows.json"))]
    dirs += [Path(p).parent for p in glob.glob(str(ROOT / f"ops/runs/prod/{target8}/rows.json"))]
    for dd in dirs:
        if not (dd / "rows.json").exists():
            continue
        d = jload(dd / "rows.json")
        pub = {}
        if (dd / "graded_p4_boxes_publish.csv").exists():
            for q in csv.DictReader(open(dd / "graded_p4_boxes_publish.csv", encoding="utf-8-sig")):
                pub[q["race_id"]] = q
        for r in d["rows"]:
            if not r["race_id"].startswith(target8):
                continue
            sm = r.get("selection_meta", {})
            order = [int(re.match(r"(\d+)番", s).group(1)) for s in sm.get("box_horses", [])]
            ranks = {int(p["horse_id"][-2:]): (p.get("pred_rank"), p.get("score")) for p in r.get("predictions", [])}
            moist = r.get("moisture") or {}
            note = None
            if r["race_id"] in pub:
                q = pub[r["race_id"]]
                note = f"公開BOX(番号順) {q['box']} / 本番元 {q['prod_orig_box']} / {q['box_source']} / {q['reason']}。並び順は公開スナップショットで確認すること"
            out[r["race_id"]] = {"box_order": order, "recommended": r.get("recommended"), "confidence": r.get("confidence"),
                                 "moisture_pct": moist.get("model_selection_pct", sm.get("track_moisture")),
                                 "moisture_stage": (moist.get("v2") or {}).get("stage"),
                                 "is_grade": sm.get("is_grade"), "ranks": ranks, "source": str(dd), "publish_note": note,
                                 "race_name": r.get("race_name"), "post_time": (r.get("scheduled_start_at") or "")[11:16] or None}
        if out:
            if (dd / "races.csv").exists():
                for q in csv.DictReader(open(dd / "races.csv", encoding="utf-8-sig")):
                    if q["race_id"] in out:
                        out[q["race_id"]]["layer"] = q.get("layer")
            return out
    return out

def class_of(name, race):
    if race.get("class"):
        return nfkc(race["class"])
    nm = nfkc(name or "")
    m = re.search(r"([23]歳)?\s*(?<![A-Za-z])([A-D]\d?(?:-\d+)?)(?![A-Za-z])", nm)
    if m:
        return ((m.group(1) or "") + m.group(2)).strip()
    if "オープン" in nm:
        return "オープン"
    return None

def days_between(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date", help="YYYYMMDD または YYYY-MM-DD")
    ap.add_argument("--pred", default=None, help="予想出力ディレクトリ（rows.json のある場所）")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    t8 = a.date.replace("-", "")
    tiso = iso(t8)

    card_path, races = load_card(t8)
    pred = load_pred(t8, a.pred)
    hist, field = build_history(tiso)

    pack = {"date": tiso, "built_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "sources": {"racecard": str(card_path),
                        "prediction": sorted(set(v["source"] for v in pred.values())),
                        "history": ["official clean_results_2023_onward (<=2026-11-08)", "repo past/ racecards", "repo racecards/", "ops/cache/pdf/racecard_*", "results_from_pdf", "ops/cache/pdf/results_*", "verified_results"]},
            "excluded": ["オッズ", "人気", "当日の馬体重", "対象日以降の結果・払戻"],
            "races": []}

    for race in sorted(races, key=lambda r: r["race_no"]):
        rid = race["race_id"]
        pr = pred.get(rid, {})
        box = pr.get("box_order") or []
        rname = pr.get("race_name") or race.get("name") or race.get("race_name")
        entries = race["entries"]
        sleds = [e["sled_weight"] for e in entries if e.get("sled_weight") is not None]
        smin, smax = (min(sleds), max(sleds)) if sleds else (None, None)
        horses = []
        for e in sorted(entries, key=lambda e: e["umaban"]):
            hs = hist.get(e["name"], [])[:5]
            past = []
            for s in hs:
                past.append({
                    "date": s["date"], "date_jp": md_date(s["date"]), "race_no": s.get("race_no"),
                    "class": s.get("class"), "field": field.get(s["race_id"]),
                    "finish": s.get("finish"), "status": s.get("status") if s.get("finish") is None else "finished",
                    "time": fmt_time(s.get("time_sec")), "time_sec": s.get("time_sec"),
                    "sled": int(s["sled"]) if s.get("sled") is not None else None,
                    "jockey": s.get("jockey"), "reduction": s.get("reduction"),
                    "race_id": s["race_id"],
                })
            prev = past[0] if past else None
            sw = e.get("sled_weight")
            flags = {}
            flags["最軽量"] = sw == smin and sleds.count(smin) == 1
            flags["最軽量タイ"] = sw == smin and sleds.count(smin) > 1
            flags["トップハンデ"] = sw == smax and sleds.count(smax) == 1
            flags["トップハンデタイ"] = sw == smax and sleds.count(smax) > 1
            flags["最軽量との差kg"] = (sw - smin) if sw is not None and smin is not None else None
            flags["トップハンデとの差kg"] = (smax - sw) if sw is not None and smax is not None else None
            if prev and prev["sled"] is not None and sw is not None:
                flags["前走からの斤量差kg"] = sw - prev["sled"]
            else:
                flags["前走からの斤量差kg"] = None
            if prev and prev.get("jockey"):
                pj, cj = prev["jockey"], e.get("jockey") or ""
                if pj == cj:
                    flags["乗り替わり"] = False
                elif len(pj) < len(cj) and cj.startswith(pj):
                    flags["乗り替わり"] = False  # 公式CSVの3文字表記
                    flags["乗り替わり判定メモ"] = f"前走騎手表記 {pj} は短縮表記"
                else:
                    flags["乗り替わり"] = True
                flags["前走騎手"] = pj
            else:
                flags["乗り替わり"] = None
            if prev:
                dd = days_between(prev["date"], tiso)
                flags["前走からの日数"] = dd
                flags["間隔表記"] = f"中{dd-1}日" if dd <= 15 else f"{dd}日ぶり"
            fins = [p["finish"] for p in past]
            flags["近5走着順"] = fins
            flags["近5走の勝ち数"] = sum(1 for f in fins if f == 1)
            flags["近5走の3着内数"] = sum(1 for f in fins if f is not None and f <= 3)
            flags["近5走で掲示板なし"] = bool(fins) and all(f is None or f > 5 for f in fins)
            # 連勝
            streak = 0
            for f in fins:
                if f == 1:
                    streak += 1
                else:
                    break
            flags["連勝中"] = streak
            rk = pr.get("ranks", {}).get(e["umaban"]) or pr.get("ranks", {}).get(str(e["umaban"]))
            horses.append({
                "umaban": e["umaban"], "gate": e.get("gate"), "name": e["name"],
                "sex": e.get("sex"), "age": e.get("age"),
                "sled_weight": sw, "jockey": e.get("jockey"), "reduction": e.get("weight_reduction"),
                "in_box": e["umaban"] in box,
                "box_position": (box.index(e["umaban"]) + 1) if e["umaban"] in box else None,
                "model_rank": rk[0] if rk else None,
                "model_score": round(rk[1], 4) if rk and rk[1] is not None else None,
                "flags": flags, "past5": past,
            })
        # race-level facts
        by_prev = {}
        for h in horses:
            if h["past5"]:
                by_prev.setdefault(h["past5"][0]["race_id"], []).append(h)
        rematch = []
        for prid, hs in by_prev.items():
            if len(hs) >= 2:
                rematch.append({"prev_race_id": prid, "date_jp": md_date(prid[:4] + "-" + prid[4:6] + "-" + prid[6:8]),
                                "horses": [{"umaban": h["umaban"], "name": h["name"], "finish": h["past5"][0]["finish"],
                                            "time": h["past5"][0]["time"]} for h in sorted(hs, key=lambda h: h["umaban"])]})
        outside_prev_win = [h["umaban"] for h in horses if not h["in_box"] and h["past5"] and h["past5"][0]["finish"] == 1]
        model_top = min((h for h in horses if h["model_rank"] is not None), key=lambda h: h["model_rank"], default=None)
        rf = {
            "BOX外の前走勝ち馬": outside_prev_win,
            "モデル1位": model_top["umaban"] if model_top else None,
            "モデル1位がBOX外": (model_top["umaban"] not in box) if model_top and box else None,
            "モデル上位3": [h["umaban"] for h in sorted((h for h in horses if h["model_rank"] is not None), key=lambda h: h["model_rank"])[:3]],
            "前走同レースの再戦": rematch,
            "斤量の最小": smin, "斤量の最大": smax,
            "最軽量の馬": [h["umaban"] for h in horses if h["sled_weight"] == smin],
            "トップハンデの馬": [h["umaban"] for h in horses if h["sled_weight"] == smax],
        }
        pack["races"].append({
            "race_id": rid, "race_no": race["race_no"], "race_name": nfkc(rname or ""),
            "class": class_of(rname, race), "post_time": pr.get("post_time") or race.get("post_time"), "field_size": len(entries),
            "layer": pr.get("layer"), "is_grade_prod": pr.get("is_grade"),
            "box_order": box, "box_display": "-".join(map(str, box)),
            "recommended": pr.get("recommended"), "confidence": pr.get("confidence"),
            "moisture_pred_pct": pr.get("moisture_pct"), "moisture_stage": pr.get("moisture_stage"),
            "publish_note": pr.get("publish_note"), "graded_replacement": pr.get("graded_replacement"),
            "race_flags": rf, "horses": horses,
        })

    out = Path(a.out) if a.out else ROOT / f"ops/comments/packs/{t8}"
    if out.exists() and any(out.iterdir()):
        i = 2
        while (out.parent / f"{out.name}_r{i}").exists():
            i += 1
        out = out.parent / f"{out.name}_r{i}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "material_pack.json").write_text(json.dumps(pack, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "material_pack.md").write_text(render_md(pack), encoding="utf-8")
    print(out)

STATUS_JP = {"dnf": "競走中止", "withdrawn": "出走取消", "excluded": "競走除外", "disqualified": "失格", "unknown": "不明"}

def yn(v):
    return "○" if v is True else ("×" if v is False else "—")

def render_md(pack):
    L = [f"# 材料パック {md_date(pack['date'])}（{pack['date']}）", "",
         f"作成: {pack['built_at']}　出走表: {pack['sources']['racecard']}",
         f"予想: {', '.join(pack['sources']['prediction']) or 'なし'}", "",
         "使わないもの: " + "、".join(pack["excluded"]), "",
         "凡例: ☆=減量騎手。近5走は新しい順。「斤量差」は今回−前走。モデル順位・スコアは照合用で、本文には数値を書かない。", ""]
    for r in pack["races"]:
        rec = "推奨" if r["recommended"] else "見送り（参考BOX）"
        L.append(f"## {r['race_no']}R {nfkc(r['race_name'] or '')}")
        L.append("")
        L.append(f"- race_id: {r['race_id']}　クラス: {r['class']}　層: {r['layer']}　頭数: {r['field_size']}　発走: {r['post_time']}")
        L.append(f"- BOX（表示順）: {r['box_display']}　判定: {rec}　自信度: {r['confidence']}　水分予測: {r['moisture_pred_pct']}%（{r['moisture_stage']}）　本番の重賞判定: {r['is_grade_prod']}")
        if r.get("publish_note"):
            L.append(f"- 注意: {r['publish_note']}")
        if r.get("graded_replacement"):
            g = r["graded_replacement"]
            L.append(f"- 重賞差し替え: 本番元 {g.get('prod_orig_top3')} → 公開 {g.get('new_top3')}")
        rf = r["race_flags"]
        L.append(f"- 斤量: 最小 {rf['斤量の最小']}（{'・'.join(map(str, rf['最軽量の馬']))}番） / 最大 {rf['斤量の最大']}（{'・'.join(map(str, rf['トップハンデの馬']))}番）")
        L.append(f"- モデル順位: 1位 {rf['モデル1位']}番（BOX外: {yn(rf['モデル1位がBOX外'])}）　上位3 {rf['モデル上位3']}")
        L.append(f"- BOX外の前走勝ち馬: {rf['BOX外の前走勝ち馬'] or 'なし'}")
        for rm in rf["前走同レースの再戦"]:
            L.append(f"- 前走同レース（{rm['date_jp']} {rm['prev_race_id'][-3:]}）の再戦: " + "、".join(f"{h['umaban']}番{h['name']}({h['finish']}着 {h['time'] or ''})" for h in rm["horses"]))
        L.append("")
        L.append("| 馬番 | 馬名 | 性齢 | 斤量 | 騎手 | BOX | モデル順 | 最軽量 | トップ | 斤量差 | 乗り替わり(前走騎手) | 間隔 | 近5走（新しい順: 日付 R クラス 着 タイム 斤量 騎手） |")
        L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for h in r["horses"]:
            f = h["flags"]
            light = "最軽量" if f["最軽量"] else ("最軽量タイ" if f["最軽量タイ"] else "")
            top = "トップ" if f["トップハンデ"] else ("トップタイ" if f["トップハンデタイ"] else "")
            box = f"{h['box_position']}番手" if h["in_box"] else ""
            jk = (h["jockey"] or "") + ("☆" if h["reduction"] else "")
            ch = f"{yn(f['乗り替わり'])}({f.get('前走騎手') or '—'})"
            past = " / ".join(
                f"{p['date_jp']} {p['race_no']}R {p['class'] or ''} {(str(p['finish']) + '着') if p['finish'] is not None else STATUS_JP.get(p['status'], p['status'] or '?')} {p['time'] or ''} {p['sled'] or ''}kg {p['jockey'] or ''}{'☆' if p['reduction'] else ''}"
                for p in h["past5"]) or "記録なし"
            dd = f["前走からの斤量差kg"]
            L.append(f"| {h['umaban']} | {h['name']} | {h['sex'] or '?'}{h['age'] or '?'} | {h['sled_weight']} | {jk} | {box} | {h['model_rank'] or ''} | {light} | {top} | {'' if dd is None else ('+' if dd > 0 else '') + str(dd)} | {ch} | {f.get('間隔表記', '')} | {past} |")
        L.append("")
    return "\n".join(L) + "\n"

if __name__ == "__main__":
    main()
