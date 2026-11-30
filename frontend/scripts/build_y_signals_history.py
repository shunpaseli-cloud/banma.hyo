#!/usr/bin/env python3
"""Build compact Y-signals history sidecar from races_unified (no popularity/odds)."""
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

UNI = Path(os.environ.get(
    "BANMA_RACES_UNIFIED",
    "/workspace/banma_card_horse_score_experiment/races_unified.json",
))
OUT = Path(os.environ.get(
    "BANMA_Y_SIGNALS_HISTORY_OUT",
    str(Path(__file__).resolve().parents[1] / "src/data/y_signals_history.json"),
))
THROUGH = os.environ.get("BANMA_Y_SIGNALS_HISTORY_THROUGH", "2026-11-07")


def main():
    uni = json.loads(UNI.read_text(encoding="utf-8"))
    races = {}
    starts = defaultdict(list)
    n_starts = n_dnf = 0
    names = defaultdict(set)
    for race in uni:
        if race["date"] > THROUGH:
            continue
        rid = race["rid"]
        races[rid] = [race.get("ctype"), race.get("cval")]
        starters = [h for h in race["horses"] if h.get("starter")]
        n = len(starters)
        for h in starters:
            key = h["key"]
            name = key.split("|")[0]
            names[name].add(key)
            dnf = h.get("status") in ("did_not_finish", "disqualified") or h.get("finish") is None
            fin = 0 if dnf else int(h["finish"])
            if dnf:
                n_dnf += 1
            starts[name].append([rid, fin, n])
            n_starts += 1
    collisions = {n: sorted(ks) for n, ks in names.items() if len(ks) > 1}
    if collisions:
        raise SystemExit(f"name collisions: {len(collisions)}")
    out = {
        "version": 1,
        "through": THROUGH,
        "same_day_policy": "history is updated after all races of a calendar day; extras use only prior days",
        "source": "races_unified starters only; popularity, odds, and birth keys stripped; name collisions in corpus=0",
        "n_races": len(races),
        "n_starts": n_starts,
        "n_dnf": n_dnf,
        "races": races,
        "starts": dict(starts),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("wrote", OUT, "bytes", OUT.stat().st_size, "races", len(races), "starts", n_starts)


if __name__ == "__main__":
    main()
