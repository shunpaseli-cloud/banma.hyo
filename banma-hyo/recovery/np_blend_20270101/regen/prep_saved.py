
s=open('saved_gen_candidate_3.mjs').read()
j=s.find('// Read-only dump'); s=s[j:]
e=s.find('await server.close() }'); s=s[:e+len('await server.close() }')]
B='/workspace/banma_results_20261228_publish/repo/frontend'
s=s.replace("const FE = '/home/workdir/banma-hyo/validations/pred_20261228_draft/work/frontend'", "const FE = '%s'" % B)
s=s.replace("const SNAP = '/home/workdir/banma-hyo/validations/pred_20261228_draft/prod_snapshot/frontend'", "const SNAP = '%s'" % B)
s=s.replace("const OUT = '/home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227/saved_box_scores_20261108_1221.json'", "const OUT = '/workspace/banma-hyo/recovery/np_blend_20270101/regen/saved_box/saved_box_scores_20261108_1221.json'")
s=s.replace("fs: { allow: ['/home/workdir'] }", "fs: { allow: ['/workspace'] }")
open('saved_box/dump_saved_box_scores.mjs','w').write(s+'\n')
