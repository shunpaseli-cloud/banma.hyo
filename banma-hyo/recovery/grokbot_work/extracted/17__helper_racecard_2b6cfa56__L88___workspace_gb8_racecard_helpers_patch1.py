p='/workspace/gb8_racecard/fetch_racecard_kit.py'
s=open(p,encoding='utf-8').read()
old="""        horses.append({'gate': clean(gate[1]) if gate else '', 'umaban'"""
assert old in s; s=s.replace(old,"""        horses.append({'umaban'""")
old2="""    if sorted(nums) != list(range(1, len(nums) + 1)):
        raise Fail(4, f'horse numbers not 1..n R{race_no}: {nums}')
    return"""
new2="""    if sorted(nums) != list(range(1, len(nums) + 1)):
        raise Fail(4, f'horse numbers not 1..n R{race_no}: {nums}')
    # 枠番は本番 pdf_sources.racecard と同じ式で馬番と頭数から求める（ページの枠セルは複数頭で結合されるため読まない）
    n = len(horses); dd = max(0, n - 8)
    for x in horses:
        u = x['umaban']
        x['gate'] = u if u <= 8 - dd else 8 - dd + (u - (8 - dd) + 1) // 2
    horses.sort(key=lambda x: x['umaban'])
    return"""
assert old2 in s; s=s.replace(old2,new2)
import re
s=re.sub(r"        gate = re\.search\(.*\n", "", s)
s=s.replace("entries_<YYYYMMDD>.csv（馬ごと: 枠・馬番・馬名・性・齢・騎手・斤量）","entries_<YYYYMMDD>.csv（馬ごと: 枠・馬番・馬名・性・齢・騎手（NAR表記の短縮名）・斤量・変更情報）")
open(p,'w',encoding='utf-8').write(s)
print('gate line left:', 'gate = re.search' in s)
