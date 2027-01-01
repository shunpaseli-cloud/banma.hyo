import json, re, sys
V2 = sys.argv[1]
pack = json.load(open("/home/workdir/banma-hyo/ops/comments/packs/20270102/material_pack.json"))
v2 = json.load(open(V2))
out = []
for r in pack["races"]:
    t = v2[r["race_id"]]
    hs = {h["umaban"]: h for h in r["horses"]}
    names = {h["name"]: h["umaban"] for h in r["horses"]}
    out.append(f"## {r['race_no']}R {r['race_id']} BOX={r['box_display']} ({len(t)}字)")
    # sentences
    for sent in re.split(r"(?<=。)", t):
        if not sent.strip():
            continue
        ments = [(m.start(), int(m.group(1))) for m in re.finditer(r"(\d+)番", sent)]
        flags = []
        for m in re.finditer(r"最軽量タイ|最軽量|トップハンデタイ|トップハンデ", sent):
            # nearest preceding horse mention
            prev = [u for pos, u in ments if pos < m.start()]
            u = prev[-1] if prev else None
            word = m.group(0)
            if u is None:
                flags.append(f"{word}: 対象不明")
                continue
            f = hs[u]["flags"]
            ok = bool(f.get(word))
            if word == "最軽量" and f.get("最軽量タイ"):
                ok = False
            flags.append(f"{word}→{u}番 フラグ[最軽量={f['最軽量']} タイ={f['最軽量タイ']} トップ={f['トップハンデ']} トップタイ={f['トップハンデタイ']}] {'OK' if ok else 'NG'}")
        for m in re.finditer(r"(\d+)キロ(増|減|軽い|重い)", sent):
            prev = [u for pos, u in ments if pos < m.start()]
            u = prev[-1] if prev else None
            d = hs[u]["flags"]["前走からの斤量差kg"] if u else None
            flags.append(f"斤量表現「{m.group(0)}」直前の馬={u}番 前走差={d} 斤量={hs[u]['sled_weight'] if u else None}")
        for m in re.finditer(r"乗り替わ|手が戻|手が替|替わって|替わり|コンビ|続けて乗|のまま|鞍上も変わらない|組み続け", sent):
            prev = [u for pos, u in ments if pos < m.start()]
            u = prev[-1] if prev else None
            if u:
                f = hs[u]["flags"]
                flags.append(f"鞍上表現「{m.group(0)}」直前の馬={u}番 今回={hs[u]['jockey']}{'☆' if hs[u]['reduction'] else ''} 乗り替わり={f['乗り替わり']} 前走騎手={f.get('前走騎手')} 近5走騎手={[p['jockey'] for p in hs[u]['past5']]}")
        for m in re.finditer(r"中(\d+)日|(\d+)日ぶり", sent):
            prev = [u for pos, u in ments if pos < m.start()]
            u = prev[-1] if prev else None
            flags.append(f"間隔「{m.group(0)}」直前の馬={u}番 フラグ={hs[u]['flags'].get('間隔表記') if u else None}")
        for m in re.finditer(r"モデル最上位|モデルの順位では(\d+)番手|モデルの順位は(\d+)番手|モデル(\d+)位|モデル2位", sent):
            prev = [u for pos, u in ments if pos < m.start()]
            nxt = [u for pos, u in ments if pos > m.start()]
            flags.append(f"モデル表現「{m.group(0)}」前後の馬={prev[-1] if prev else None}/{nxt[0] if nxt else None} モデル1位={r['race_flags']['モデル1位']} 上位3={r['race_flags']['モデル上位3']}")
        out.append("  文: " + sent.strip())
        for f in flags:
            out.append("     - " + f)
    # horse mentions not in race
    for m in re.finditer(r"(\d+)番([^\s、。 （）]+)", t):
        u = int(m.group(1))
        if u not in hs:
            out.append(f"  !! 存在しない馬番 {u}")
    out.append("")
print("\n".join(out))
