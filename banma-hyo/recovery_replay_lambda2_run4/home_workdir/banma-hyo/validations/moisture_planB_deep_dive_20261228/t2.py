from common import *
pin = params_from_csv('B_smooth', 'inner_fit_2023_2024'); pfin = params_from_csv('B_smooth', 'final_fit_2023_2025')
Ev = eval_wf_params(pin, pfin)
print(quick(Ev, 'B_orig'))
RB = pd.read_csv(f'{SRC}/race_boxes_by_candidate.csv')
print('match saved', (RB['box__B_smooth__wf'].values == Ev.box.values).all())
# pure: w fixed to baseline
pure = lambda P: [dict(p, mode='base', w=0.0) for p in P]
print(quick(eval_wf_params(pure(pin), pure(pfin)), 'B_orig_pure_wfix'))
# w only: mult = 1
wonly = lambda P: [dict(p, mult=ONE.copy()) for p in P]
print(quick(eval_wf_params(wonly(pin), wonly(pfin)), 'B_orig_w_only'))
