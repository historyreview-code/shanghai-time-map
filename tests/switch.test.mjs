/* 换代淡入新逻辑: 就绪门控/400ms 兜底/旧层退场/面板同步/卷帘边界/预载助手 */
import { boot } from "./harness.mjs";

const layerOpacity = (t, year) =>
  t.ev(`(function(){ const e = ERAS.find(x => x.year === ${year});
    if (!e.layer) return "no-layer";
    const c = e.layer.getContainer ? e.layer.getContainer() : e.layer.getElement();
    return c ? String(c.style.opacity ?? (e.layer.options.opacity ?? "")) : "no-el"; })()`);

export async function run(ok) {
  const t = await boot();
  try {
    // 启动后只有进场代建层(不再全代 addTo 抢带宽)
    ok(t.ev("ERAS.filter(e => !e.isTile && e.layer).length") <= 1, "启动只建进场代一层, 不再全代抢跑");

    // 未就绪层: setEra 后立即仍是 0(等待期), 400ms 兜底后淡入
    t.ev("setEra(0); 'ok'");   // 1855
    ok(layerOpacity(t, 1855) === "0", "未就绪进场层等待期保持透明");
    await t.wait(600);
    ok(t.ev("ERAS[0].opacity") === 1, "400ms 兜底后进场层 opacity=1");
    ok(layerOpacity(t, 1855) === "1", "容器淡入完成");

    // 旧层退场 + 面板同步
    t.ev("setEra(2); 'ok'");   // 1928
    await t.wait(600);
    ok(t.ev("ERAS[0].opacity") === 0, "切走后旧层退场 opacity=0");
    ok(t.ev("String(document.querySelectorAll('#layer-list input[type=checkbox]')[3+2].checked)") === "true",
       "面板勾选对齐焦点层(前三行为调色/路名/批注)");
    ok(t.ev("String(ERAS[0]._cb.checked)") === "false", "非焦点层勾选已摘");

    // 已就绪层再切回: 立即淡入(不等 400ms)
    t.ev("ERAS[0]._ready = true; setEra(0); 'ok'");
    ok(t.ev("ERAS[0].opacity") === 1, "就绪层切回立即到位(_ready 直通)");

    // 卷帘边界: 开卷帘后焦点切 2025 → 卷帘直接收起且焦点留在 2025
    t.ev("toggleCompare(); 'ok'");
    ok(t.ev("compareMode") === true, "卷帘已开启");
    t.ev("setEra(5); 'ok'");
    ok(t.ev("compareMode") === false, "焦点切 2025 自动收卷帘");
    ok(t.ev("currentEra") === 5, "焦点保持 2025(不再退回历史层)");

    // 预载助手: 计算瓦片坐标不越界、不抛错(jsdom Image 不实际加载)
    t.ev("prefetchTiles(1914, [31.228, 121.475], 14, 1); 'ok'");
    t.ev("prefetchTiles(null, [31.228, 121.475], 14, 1); 'ok'");   // year=null 安全跳过
    t.ev("prefetchNeighbors(2); 'ok'");
    ok(true, "prefetchTiles/prefetchNeighbors 无异常");
  } finally { t.close(); }
}
