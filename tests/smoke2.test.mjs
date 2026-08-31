/* 批注显影/到站高亮/echo 唤出→收回/退出恢复（对应原 /tmp/annosmoke/smoke2.mjs） */
import { boot, annoVisibleStr as vis, annoHasClass as has } from "./harness.mjs";

export async function run(ok) {
  const t = await boot();
  try {
    t.ev("setEra(0); 'ok'");   // 1855

    // 结构: 手绘滤镜类 + 交替种子 + 标签
    ok(has(t, "city", "anno-elem"), "批注多边形挂 anno-elem 类");
    ok(has(t, "city-ghost", "alt"), "相邻批注交替 rough-a/rough-b 种子");
    ok(vis(t, "city", "_lb") !== "0", "批注标签随主体显示");

    // 显影动画: 隐→显边界触发 enter（选 1855 下本就显示的 city 强制重显）
    t.ev(`(function(){ const a = ANNO.find(x => x.id === "city"); a._shown = false; updateAnno(1855); })()`);
    ok(has(t, "city", "enter"), "隐→显触发 anno-ink 显影动画");

    // 到站高亮与清除
    t.ev("flashAnno(['city']); 'ok'");
    ok(has(t, "city", "flash"), "flashAnno 挂 flash 类");
    t.ev("clearAnnoFlash(); 'ok'");
    ok(!has(t, "city", "flash"), "clearAnnoFlash 摘除 flash");

    // echo: 1945 站越年代唤出日占态
    t.ev("setEra(3); 'ok'");   // 1945
    ok(vis(t, "is-s-jp") === "0", "1945 日占态默认隐藏");
    t.ev("flashAnno(['is-s-jp', 'is-n-jp', 'fr14'], true); 'ok'");
    ok(vis(t, "is-s-jp") !== "0", "echo=true 唤出年代外批注");
    ok(has(t, "is-s-jp", "flash"), "唤出即到站高亮");

    // 收回: setEra→updateAnno / 无 echo 不越年代
    t.ev("updateAnno(1945); 'ok'");
    ok(vis(t, "is-s-jp") === "0", "updateAnno 收回 echo 唤出");
    t.ev("flashAnno(['is-s-jp'], false); 'ok'");
    ok(vis(t, "is-s-jp") === "0", "无 echo 时越年代 flash 被拒");

    // 总开关
    t.ev("annoVisible = false; updateAnno(1945); 'ok'");
    ok(vis(t, "ghetto") === "0", "面板关闭批注后全部隐藏");

    // 完整导览进出: 到站高亮 → 退出恢复
    t.ev("annoVisible = true; setEra(0); 'ok'");
    t.ev("enterTour(); 'ok'");            // 停 0 站(1855, anno:['city']), moveend 下一 tick 到
    ok(await t.waitFor(() => has(t, "city", "flash"), 2000), "导览到站自动高亮本站批注");
    t.ev("exitTour(); 'ok'");
    ok(!has(t, "city", "flash"), "退出导览摘除高亮");
    ok(vis(t, "city") !== "0" && vis(t, "city", "_lb") !== "0", "退出导览后本代批注恢复正常显隐");
  } finally { t.close(); }
}
