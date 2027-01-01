import re
p='/home/workdir/banma-hyo/validations/age4flat_h2m_minus_shadow_20270101/feats_a4.py'; s=open(p).read()
s=s.replace("""        for r in canon:
            if r['date']<'2023-01-01': continue
            ct,cv=parse_class(r.get('name','')); ents=r['entries']; n=len(ents); self.rname[r['race_id']]=r.get('name','')""",
"""        self.C=collections.defaultdict(list)   # name -> [(date, rid, race_name, sled, bw)]（canonical 全期間、前走の日付・斤量・馬体重・クラス用）
        for r in canon:
            for e in r['entries']:
                self.C[N(e['name'])].append((r['date'],r['race_id'],r.get('name',''),float(e['sled_weight']) if e.get('sled_weight') is not None else np.nan,
                    float(e['body_weight']) if e.get('body_weight') is not None else np.nan))
            if r['date']<'2023-01-01': continue
            ct,cv=parse_class(r.get('name','')); ents=r['entries']; n=len(ents); self.rname[r['race_id']]=r.get('name','')""")
s=s.replace("        for k in self.S: self.S[k].sort()","        for k in self.S: self.S[k].sort()\n        for k in self.C: self.C[k].sort()")
s=s.replace("""            pc=[q for q in past if q[8]=='c']
            p1=past[-1] if past else None
            c1=pc[-1] if pc else None; c2=pc[-2] if len(pc)>=2 else None""","""            pc=[q for q in self.C.get(k,[]) if q[0]<date]
            p1=past[-1] if past else None
            c1=pc[-1] if pc else None; c2=pc[-2] if len(pc)>=2 else None""")
s=s.replace("""            if p1 is not None and ct is not None and p1[2] is not None:
                if ct==p1[2] and cv is not None and p1[3] is not None:
                    cu=float(cv<p1[3]); cd=float(cv>p1[3])
                else:
                    cu=float(ct=='G' and p1[2]=='Y'); cd=0.0
                if""","""            # class_up/class_drop は穴馬 hole_features/build.py の定義（組番を無視した段、同じ系統のみ、前走は canonical の直前走）
            tc=atier(aclassify(race_name)); tp=atier(aclassify(c1[2])) if c1 else (None,None)
            cu=float(tp[1] is not None and tp[1]==tc[1] and tp[0]<tc[0]); cd=float(tp[1] is not None and tp[1]==tc[1] and tp[0]>tc[0])
            if p1 is not None and ct is not None and p1[2] is not None:
                if""")
s=s.replace("sled_diff=sled-c1[6] if c1","sled_diff=sled-c1[3] if c1").replace("prev_bw_change=(c1[7]-c2[7])","prev_bw_change=(c1[4]-c2[4])")
s=s.replace("fstd=-float(np.std(l5,ddof=1))","fstd=-float(np.std(l5,ddof=FSTD_DDOF))")
s=s.replace("def bandof(m):","""FSTD_DDOF=0
ACL=['A1','A2','B1','B2','B3','B4','C1','C2']
def aclassify(t):
    t=unicodedata.normalize('NFKC',t or '')
    if '歳' in t:
        z=re.search(r'[23]歳([ABCD])',t)
        if z: return 'young_'+z[1]
    z=re.search(r'([ABC][1-4])',t); return z[1] if z and z[1] in ACL else 'other'
ALAD={'A1':8,'A2':7,'B1':6,'B2':5,'B3':4,'B4':3,'C1':2,'C2':1}; AYL={'young_A':4,'young_B':3,'young_C':2,'young_D':1}
def atier(c): return (ALAD.get(c),'L') if c in ALAD else ((AYL.get(c),'Y') if c in AYL else (None,None))
def bandof(m):""",1)
open(p,'w').write(s)
