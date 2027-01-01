"use strict";
(async () => {
    const { webSearch } = globalThis.__stub;
    const qs = ["気象庁 天気予報 検証 過去の予報 データ ダウンロード 地域別 日別", "気象庁 過去の天気予報 閲覧 アーカイブ 前日 予報 公開", "気象庁 予報精度検証 降水確率 日別データ 帯広 十勝地方", "Open-Meteo historical forecast API start date 2021 2022"];
    const rs = await Promise.all(qs.map(q => webSearch({ search_term: q })));
    rs.forEach((r, i) => { console.log("## " + qs[i]); r.results.slice(0, 6).forEach(x => console.log(x.title, "|", x.url, "|", x.content.slice(0, 200).replace(/\s+/g, " "))); });
})().catch(e => { console.error("CELLERR", e && e.message); });
