from pathlib import Path
p = Path("/workspace/comment_brief/build_material_pack.py")
s = p.read_text()
def rep(old, new, count=1):
    global s
    assert old in s, "MISSING: " + old[:90]
    s = s.replace(old, new, count)

rep('"graded_replacement": sm.get("graded_replacement"),\n',
    '"graded_replacement": sm.get("graded_replacement"),\n                "race_name": r.get("race_name"), "post_time": (r.get("scheduled_start_at") or "")[11:16] or None,\n')
rep('"publish_note": note}',
    '"publish_note": note,\n                                 "race_name": r.get("race_name"), "post_time": (r.get("scheduled_start_at") or "")[11:16] or None}')
rep('''            return out
    # fallback''', '''            for dd2 in [Path(p).parent for p in glob.glob(str(ROOT / f"shadow_records/*/prod/{target8}/races.csv"))]:
                for q in csv.DictReader(open(dd2 / "races.csv", encoding="utf-8-sig")):
                    if q["race_id"] in out:
                        out[q["race_id"]]["layer"] = q.get("layer")
            return out
    # fallback''')
rep('''        if out:
            return out
    return out''', '''        if out:
            if (dd / "races.csv").exists():
                for q in csv.DictReader(open(dd / "races.csv", encoding="utf-8-sig")):
                    if q["race_id"] in out:
                        out[q["race_id"]]["layer"] = q.get("layer")
            return out
    return out''')
start = s.index("def class_of(race):")
end = s.index("def days_between")
s = s[:start] + '''def class_of(name, race):
    if race.get("class"):
        return nfkc(race["class"])
    nm = nfkc(name or "")
    m = re.search(r"([23]歳)?\\s*([A-D]\\d?(?:-\\d+)?)", nm)
    if m:
        return ((m.group(1) or "") + m.group(2)).strip()
    if "オープン" in nm:
        return "オープン"
    return None

''' + s[end:]
rep('''        entries = race["entries"]''', '''        rname = pr.get("race_name") or race.get("name") or race.get("race_name")
        entries = race["entries"]''')
rep('"race_name": race.get("name") or race.get("race_name"),', '"race_name": nfkc(rname or ""),')
rep('"class": class_of(race), "post_time": race.get("post_time"),', '"class": class_of(rname, race), "post_time": pr.get("post_time") or race.get("post_time"),')
rep('"layer": None,', '"layer": pr.get("layer"),')
rep('s["class"] = m.get("class")', 's["class"] = re.sub(r"\\s+", "", nfkc(m.get("class"))) if m.get("class") else None')
rep('''{p['finish'] if p['finish'] is not None else (p['status'] or '?')}着 {p['time'] or ''}''', '''{(str(p['finish']) + '着') if p['finish'] is not None else STATUS_JP.get(p['status'], p['status'] or '?')} {p['time'] or ''}''')
rep('def yn(v):', 'STATUS_JP = {"dnf": "競走中止", "withdrawn": "出走取消", "excluded": "競走除外", "disqualified": "失格", "unknown": "不明"}\n\ndef yn(v):')
rep("クラス: {r['class']}　頭数", "クラス: {r['class']}　層: {r['layer']}　頭数")
p.write_text(s)
print("patched")
