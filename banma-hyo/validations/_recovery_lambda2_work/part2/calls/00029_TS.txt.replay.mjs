"use strict";
(async () => {
    await writeFile({ path: O + "/report.md", contents: rep.replace("2023年1月2日〜12月21日（2026年）の6,979R", "2023年1月2日〜2026年12月21日の6,979R") });
})().catch(e => { console.error("CELLERR", e && e.message); });
