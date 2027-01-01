"use strict";
(async () => {
    const { shell } = globalThis.__stub;
    const r = await shell({ command: `cd /workspace; grep -n '"y"\\|y = \\|y=\\|hs\\b\\|"hs"\\|Xex\\|EX7\\|WARM\\|2022' banma_age_models/scripts/01_build_dataset.py | head -40; wc -l banma_age_models/scripts/*.py; echo; grep -rln "card_score_age4" --include=*.py --include=*.js --include=*.md /workspace /home/workdir/banma-hyo/validations 2>/dev/null | grep -v node_modules | head -20; echo; grep -rln "O_H50" --include=*.py /workspace 2>/dev/null | head` });
    console.log(r.stdout.slice(0, 10000));
})().catch(e => { console.error("CELLERR", e && e.message); });
