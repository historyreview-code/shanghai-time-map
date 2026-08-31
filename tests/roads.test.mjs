/* 老路名标注: 年份窗口 + zoom≥15 门控 + setEra 同频刷新（不依赖 moveend） */
import { boot } from "./harness.mjs";

const roadVis = (t, oldName) =>
  t.ev(`(function(){ const r = ROAD_LABELS.find(x => x.old === ${JSON.stringify(oldName)});
    const el = r && r._mk && r._mk.getElement();
    return el ? String(el.style.opacity) : "missing"; })()`);

export async function run(ok) {
  const t = await boot();
  try {
    ok(roadVis(t, "霞飞路") === "0", "z14 路名不浮现(zoom 门控)");

    t.ev("map.setZoom(15); 'ok'");                  // zoomend → updateRoadLabels(2025, 15)
    ok(roadVis(t, "霞飞路") === "0", "z15+2025 仍隐藏(窗口止于改元)");

    t.ev("setEra(2); 'ok'");                        // 1928, 无地图移动 —— 回归: setEra 必须同频刷路名
    ok(roadVis(t, "霞飞路") !== "0", "setEra(1928) 后霞飞路浮现(无 moveend)");
    ok(roadVis(t, "马思南路") !== "0", "1928 马思南路(竖排)浮现");

    t.ev("setEra(0); 'ok'");                        // 1855
    ok(roadVis(t, "霞飞路") === "0", "1855 路名全隐(1915 才有)");
    ok(roadVis(t, "静安寺路") === "0", "1855 静安寺路未筑");

    t.ev("setEra(5); 'ok'");                        // 2025
    ok(roadVis(t, "南京路") === "0", "2025 南京路旧名隐藏(止于 1949)");

    t.ev("setEra(2); map.setZoom(14); 'ok'");       // 1928 + 缩小
    ok(roadVis(t, "霞飞路") === "0", "z14 即使年代匹配也隐藏");

    t.ev("roadsVisible = false; map.setZoom(15); 'ok'");
    ok(roadVis(t, "霞飞路") === "0", "面板关闭路名层后强制隐藏");
    t.ev("roadsVisible = true; updateRoadLabels(focusYear(), map.getZoom()); 'ok'");
    ok(roadVis(t, "霞飞路") !== "0", "重新勾选后恢复");
  } finally { t.close(); }
}
