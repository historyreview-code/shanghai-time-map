/* 首屏落点/hash 吸附/自托管接线: 防回退到"外网依赖+落点2025"的旧行为 */
import { boot } from "./harness.mjs";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join, resolve } from "node:path";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

export async function run(ok) {
  // 静态源码断言: 页面不引外网资源(attribution <a> 链接除外)
  const src = readFileSync(join(ROOT, "index.html"), "utf8");
  ok(!src.includes("unpkg.com"), "Leaflet 已自托管(无 unpkg 引用)");
  ok(!src.includes("tile.openstreetmap.org"), "OSM 瓦片已自托管(无官方瓦片域名)");
  ok(src.includes('const TILE_VER = "4"'), "TILE_VER=4(重切/自托管后换代)");
  ok(src.includes("longcang-subset.woff2?v=1"), "字体带版本参数");

  const t = await boot();
  try {
    ok(t.ev("currentEra") === 0, "无 hash 首访落在 1855(不再落 2025 外网底图)");
    ok(t.doc.getElementById("era-label").textContent.includes("1855"), "年代标签显示 1855");
    ok(t.ev("OSM_URL.indexOf('maps/tiles/osm/') === 0"), "OSM_URL 指向本地镜像");
    ok(t.ev("typeof L !== 'undefined'"), "Leaflet 正常加载");
  } finally { t.close(); }

  // #y=1942 → 就近吸附 1945; #z=15 无 y → 落点 1855
  const t2 = await boot({ url: "http://localhost:8765/index.html#y=1942&z=14" });
  try {
    ok(t2.ev("currentEra") === 3, "#y=1942 吸附最近锚点 1945");
  } finally { t2.close(); }

  const t3 = await boot({ url: "http://localhost:8765/index.html#y=1914" });
  try {
    ok(t3.ev("currentEra") === 1, "#y=1914 精确命中锚点");
  } finally { t3.close(); }

  const t4 = await boot({ url: "http://localhost:8765/index.html#z=15" });
  try {
    ok(t4.ev("currentEra") === 0, "#z 无 y 时落到默认 1855");
  } finally { t4.close(); }

  // #tour=1 直达导览(600ms 后自启动; headless --timeout 模式 load 即拍验不了, jsdom 真定时器可验)
  const t5 = await boot({ url: "http://localhost:8765/index.html#tour=1" });
  try {
    ok(await t5.waitFor(() => t5.doc.getElementById("btn-tour").textContent.includes("结束导览"), 3000),
       "#tour=1 直达链接自动进入导览");
  } finally { t5.close(); }
}
