import json, re
D = '/home/workdir/banma-hyo/validations/pred_20261228_draft'
pdf = json.load(open(D + '/raw/pdf_parsed_20261228.json'))
band = json.load(open(D + '/moisture/band_prevday_20261228_dryrun.json'))
band = {k: v for k, v in band.items() if k != 'moisture_log_sha256'}
# NAR racelist names / post times / head counts
t = open(D + '/raw/nar/racelist_20261228.txt').read()
lines = [l.strip() for l in t.splitlines()]
nar = {}
for i, l in enumerate(lines):
    m = re.fullmatch(r'(\d+)R', l)
    if m and i + 1 < len(lines) and re.fullmatch(r'\d\d:\d\d', lines[i+1]):
        no = int(m.group(1)); j = i + 2; names = []
        while lines[j] != '直200m':
            names.append(lines[j]); j += 1
        nar[no] = dict(post_time=lines[i+1], names=names, head=int(lines[j+1]))
# NAR sex/age per race in umaban order
nar_sa = {}
for no in range(1, 13):
    txt = open(D + f'/raw/nar/deba_20261228_r{no:02d}.txt').read()
    nar_sa[no] = re.findall(r'(牡|牝|セン)\s*(\d+)', txt)
fixes = []
out = []
cards = []
for y in sorted(pdf, key=lambda r: r['race_no']):
    no = y['race_no']; n = nar[no]
    assert len(y['entries']) == n['head'], (no, len(y['entries']), n['head'])
    assert len(nar_sa[no]) == n['head'], (no, nar_sa[no])
    rid = f'20261228-R{no:02d}'
    ents = []
    for e in sorted(y['entries'], key=lambda e: e['umaban']):
        sex, age = e['sex'], e['age']
        nsex, nage = nar_sa[no][e['umaban'] - 1]
        nsex = 'セ' if nsex == 'セン' else nsex
        if sex != nsex or age != int(nage):
            fixes.append(dict(race_no=no, umaban=e['umaban'], name=e['name'], pdf=[sex, age], nar=[nsex, int(nage)]))
            sex, age = nsex, int(nage)
        ents.append(dict(gate=e['gate'], umaban=e['umaban'], name=e['name'], sled_weight=e['sled_weight'], jockey=e['jockey'],
                         weight_reduction=e['weight_reduction'], sex=sex, age=age, body_weight=None, body_weight_diff=None,
                         trainer=None, status=None, race_id=rid, horse_id=f"{rid}-{e['umaban']:02d}", recent_form=0.3))
    name = f"帯広{no}R " + ''.join(n['names'])
    ages = [e['age'] for e in ents]
    out.append(dict(race_id=rid, race_date='2026-12-28', race_no=no, name=name, track_moisture=None, post_time=n['post_time'],
                    umanity_race_id=None, entries=ents, band_prevday=band))
    cards.append(dict(race_no=no, name=name, post_time=n['post_time'], head=n['head'], ages=ages))
json.dump(out, open(D + '/races_20261228_input.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(cards, ensure_ascii=False))
print('fixes', json.dumps(fixes, ensure_ascii=False))
