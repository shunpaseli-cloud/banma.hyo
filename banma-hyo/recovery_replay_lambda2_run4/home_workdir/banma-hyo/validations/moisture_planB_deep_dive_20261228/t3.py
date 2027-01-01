from common import *
pin = params_from_csv('B_smooth', 'inner_fit_2023_2024'); pfin = params_from_csv('B_smooth', 'final_fit_2023_2025')
for nm,P in [('inner',pin),('final',pfin)]:
    act=[b for b in range(NB) if np.abs(P[b]['mult']-1).max()>1e-9]
    print(nm,'active', [BINS[b]/10 for b in act], 'inactive-but', [(BINS[b]/10,P[b]['n'],P[b]['mode']) for b in range(NB) if b not in act])
    print(' modes', [(BINS[b]/10,P[b]['mode'],round(P[b]['w'],2)) for b in act])
