from common import *
D = pickle.load(open('stage1_candidates.pkl','rb'))
C = D['C']
pinB = params_from_csv('B_smooth', 'inner_fit_2023_2024'); pfinB = params_from_csv('B_smooth', 'final_fit_2023_2025')
def pure(P): return [dict(p, mode='base', w=0.0) for p in P]
def wonly(P): return [dict(p, mult=ONE.copy()) for p in P]

# original B multiplier vector (median over active bins) per stage
def orig_vec(P):
    act=[p['mult'] for p in P if np.abs(p['mult']-1).max()>1e-9]
    return np.median(np.array(act),axis=0)
vi, vf = orig_vec(pinB), orig_vec(pfinB)
rows=[]
for j in FREE:
    rows.append(dict(feature=FEATN[j], inner_mult=round(vi[j],4), final_mult=round(vf[j],4), abs_dev_final=round(abs(vf[j]-1),4)))
FT = pd.DataFrame(rows).sort_values('abs_dev_final', ascending=False)
print(FT.to_string(index=False))

def apply_mask_all(P, vec_unused=None):
    pass
def const_all(P, mult, keep_mode=True):
    return [dict(p, mult=mult.copy()) if np.abs(p['mult']-1).max()>1e-9 or True else p for p in P]

EV = dict(D['EV'])
def add(nm, pi, pf):
    EV[nm] = eval_wf_params(pi, pf); log(nm, quick(EV[nm]))

# original B multipliers applied to ALL bins (remove active-bin mask), pure and with original w
add('diag_origmult_allbins_pure', [dict(mode='base', w=0.0, mult=vi.copy()) for _ in range(NB)], [dict(mode='base', w=0.0, mult=vf.copy()) for _ in range(NB)])
add('diag_origmult_allbins_with_origw', [dict(p, mult=vi.copy()) for p in pinB], [dict(p, mult=vf.copy()) for p in pfinB])

# leave-one-out: reset feature j to 1.0 in original B
for j in FREE:
    def loo(P):
        out=[]
        for p in P:
            m=p['mult'].copy(); m[j]=1.0; out.append(dict(p, mult=m))
        return out
    add(f'LOO_mixed__{FEATN[j]}', loo(pinB), loo(pfinB))
    add(f'LOO_pure__{FEATN[j]}', pure(loo(pinB)), pure(loo(pfinB)))
# single feature: only feature j keeps original multiplier
for j in FREE:
    def solo(P):
        out=[]
        for p in P:
            if np.abs(p['mult']-1).max()<=1e-9: out.append(dict(p, mode='base', w=0.0)); continue
            m=ONE.copy(); m[j]=p['mult'][j]; out.append(dict(p, mode='base', w=0.0, mult=m))
        return out
    add(f'SOLO_pure__{FEATN[j]}', solo(pinB), solo(pfinB))
# groups: body-weight related (body_weight, moist_x_body, body_x_sled) reset
BWG=[2,13,15]
def grp(P, js, keep):
    out=[]
    for p in P:
        m=p['mult'].copy()
        for j in js: m[j]=1.0
        out.append(dict(p, mult=m))
    return out
add('LOO_mixed__group_bodyweight3', grp(pinB,BWG,None), grp(pfinB,BWG,None))
add('LOO_pure__group_bodyweight3', pure(grp(pinB,BWG,None)), pure(grp(pfinB,BWG,None)))
# only bodyweight3 kept
def only(P, js):
    out=[]
    for p in P:
        m=ONE.copy()
        if np.abs(p['mult']-1).max()>1e-9:
            for j in js: m[j]=p['mult'][j]
        out.append(dict(p, mode='base', w=0.0, mult=m))
    return out
add('SOLO_pure__group_bodyweight3', only(pinB,BWG), only(pfinB,BWG))
# top movers excluding body weight: last5_fin_mean, same_jockey_fin_mean, last5_fin_std
pickle.dump(dict(EV=EV, FT=FT, vi=vi, vf=vf), open('stage2_features.pkl','wb'))
FT.to_csv('origB_feature_multipliers.csv', index=False, encoding='utf-8-sig')
log('stage2 saved')
