/* 年代门控: 批注在六个锚点年份的显隐必须与 years 窗口一致（含边界年与日占拆分态） */
import { boot, annoVisibleStr as vis } from "./harness.mjs";

export async function run(ok) {
  const t = await boot();
  try {
    t.ev("setEra(0); 'ok'");                                   // 1855
    ok(vis(t, "city") !== "0", "1855 县城环可见");
    ok(vis(t, "city-ghost") === "0", "1855 城墙遗址不可见(1915 起)");
    ok(vis(t, "british") !== "0", "1855 英租界可见(1845-1899)");
    ok(vis(t, "is-s") === "0", "1855 公共租界不可见(1899 起)");
    ok(vis(t, "fr49") !== "0", "1855 法租界1849 可见");

    t.ev("setEra(1); 'ok'");                                   // 1914
    ok(vis(t, "city") !== "0", "1914 县城环仍可见(窗口含末端 1914)");
    ok(vis(t, "fr49") === "0", "1914 法租界1849 已收(止于 1913)");
    ok(vis(t, "fr14") !== "0", "1914 法租界扩界可见");

    t.ev("setEra(2); 'ok'");                                   // 1928
    ok(vis(t, "is-s") !== "0", "1928 公共租界可见");

    t.ev("setEra(3); 'ok'");                                   // 1945
    ok(vis(t, "is-s") === "0", "1945 公共租界常态不可见(1940 止)");
    ok(vis(t, "is-s-jp") === "0", "1945 日占态不可见(1941-43)");
    ok(vis(t, "ghetto") !== "0", "1945 犹太隔都可见(1943-45)");

    t.ev("setEra(4); 'ok'");                                   // 1973
    ok(vis(t, "city-ghost") !== "0", "1973 城墙遗址虚线可见");

    t.ev("setEra(5); 'ok'");                                   // 2025
    ok(vis(t, "city") === "0", "2025 县城环不可见");
    ok(vis(t, "city-ghost") !== "0", "2025 遗址虚线仍在(开放式窗口)");
  } finally { t.close(); }
}
