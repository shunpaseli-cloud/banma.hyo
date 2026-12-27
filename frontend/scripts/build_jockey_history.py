#!/usr/bin/env python3
"""騎手履歴 jockey_history.json を作る（本番 learnScore.js が静的 import する）。

- 2022-01-02〜2026-11-08: races_unified（公式確定結果、騎手は略記）
- 2026-11-14〜2026-12-21: verified_results.json の確定着順 ＋ 出馬表（past/*.json, racecards, races_from_pdf.json）の騎手
- 騎手名は出馬表表記（フルネーム）に正規化。人気・オッズは保存しない。
- 収録するのは実際に出走した馬（finished / did_not_finish / disqualified）。取消・除外は数えない。
- 参照側（learnScore.js）は「レース日より前の開催日」だけを使う（同日先行レースは使わない＝学習時と同じ日単位）。

使い方: python3 scripts/build_jockey_history.py [--unified PATH] [--out PATH]
"""
import argparse, glob, json, pathlib

HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE.parent / "src" / "data"
DEFAULT_UNI = "/workspace/banma_card_horse_score_experiment/races_unified.json"

# 略記 → 出馬表表記（jockey_weekly_2023_2026/horse_rides_dataset.csv の jockey_raw→jockey 対応から作成）
ALIAS = {
    "中山直": "中山直樹", "中村太": "中村太陽", "今井千": "今井千尋", "吉田理": "吉田理人", "大友一": "大友一馬",
    "松本秀": "松本秀克", "渡来心": "渡来心路", "竹ケ茉": "竹ケ原茉耶", "臼杵龍": "臼杵龍美", "船山蔵": "船山蔵人",
    "菅原響": "菅原響希", "菊池一": "菊池一樹", "赤塚健": "赤塚健仁", "金田利": "金田利貴", "鈴木恵": "鈴木恵介",
    "長澤幸": "長澤幸太", "阿部優": "阿部優哉", "阿部武": "阿部武臣",
}
FULL = set(ALIAS.values()) | {"中原蓮", "大橋優貴", "小畑盛也", "小野隆", "尾ケ瀬雄士", "島津新", "村上章", "林康文",
                              "藤本匠", "藤野俊", "西将太", "西謙一"}


def norm_jockey(j):
    if not j:
        return None
    j = str(j).replace(" ", "").replace("\u3000", "")
    return ALIAS.get(j, j)


def card_jockeys():
    jk = {}
    files = sorted(glob.glob(str(DATA / "past" / "*.json")))
    for f in files:
        d = json.load(open(f))
        for r in (d["races"] if isinstance(d, dict) and "races" in d else d):
            for e in r.get("entries") or []:
                jk[(r["race_id"], e["name"])] = e.get("jockey")
    for f in sorted(glob.glob(str(DATA / "racecards" / "racecard_*.json"))):
        for r in json.load(open(f))["races"]:
            for e in r.get("entries") or []:
                jk.setdefault((r["race_id"], e["name"]), e.get("jockey"))
    for r in json.load(open(DATA / "races_from_pdf.json")):
        for e in r.get("entries") or []:
            jk.setdefault((r["race_id"], e["name"]), e.get("jockey"))
    return jk


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unified", default=DEFAULT_UNI)
    ap.add_argument("--out", default=str(DATA / "jockey_history.json"))
    a = ap.parse_args()

    rides = []  # [rid, horse, jockey, finish|null, field]
    unknown = set()
    uni = json.load(open(a.unified))
    last_uni = max(r["rid"] for r in uni)
    for r in uni:
        starters = [h for h in r["horses"] if h.get("starter")]
        field = len(starters)
        for h in starters:
            jk = norm_jockey(h.get("jockey"))
            if jk and jk not in FULL:
                unknown.add(jk)
            fin = h.get("finish") if h.get("status") == "finished" and isinstance(h.get("finish"), int) else None
            rides.append([r["rid"], h["key"].split("|")[0], jk, fin, field])

    jkmap = card_jockeys()
    ver = json.load(open(DATA / "verified_results.json"))["races"]
    rp = json.load(open(DATA / "results_from_pdf.json"))["races"]
    later = sorted(k for k in ver if k > last_uni)
    missing_jockey = []
    for rid in later:
        v = ver[rid]
        if v.get("status") not in (None, "final"):
            continue
        fins = [f for f in v["finishes"] if f.get("status") not in ("cancelled", "withdrawn", "excluded", "canceled")]
        field = len(rp[rid]) if rid in rp else len(fins)
        for f in fins:
            jk = norm_jockey(jkmap.get((rid, f["name"])))
            if not jk:
                missing_jockey.append((rid, f["name"]))
            elif jk not in FULL:
                unknown.add(jk)
            fin = f.get("finish") if f.get("status") == "finished" and isinstance(f.get("finish"), int) else None
            rides.append([rid, f["name"], jk, fin, field])

    rides.sort(key=lambda x: (x[0], x[1]))
    # 辞書圧縮形式: horses/jockeys の索引で保存（finish 0 = 完走せず）
    horses, jockeys, races = {}, {}, {}
    for rid, horse, jk, fin, field in rides:
        hi = horses.setdefault(horse, len(horses))
        ji = jockeys.setdefault(jk, len(jockeys)) if jk else -1
        races.setdefault(rid, [field, []])[1].append([hi, ji, fin or 0])
    out = {
        "schema": "banma-jockey-history-v1",
        "through": max(x[0] for x in rides)[:8],
        "same_day_policy": "use only rides on calendar days strictly before the race date (training semantics)",
        "sources": ["races_unified (official confirmed results, 2022-01-02..2026-11-08)",
                    "verified_results.json + racecard jockeys (2026-11-14..2026-12-21)"],
        "format": "races[race_id] = [field, [[horse_index, jockey_index(-1=unknown), finish(0=not finished)], ...]]",
        "n_rides": len(rides),
        "horses": list(horses),
        "jockeys": list(jockeys),
        "races": races,
    }
    pathlib.Path(a.out).write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(json.dumps({"rides": len(rides), "first": rides[0][0], "last": rides[-1][0], "later_races": len(later),
                      "missing_jockey": missing_jockey[:10], "n_missing_jockey": len(missing_jockey),
                      "unknown_jockey_names": sorted(unknown)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
