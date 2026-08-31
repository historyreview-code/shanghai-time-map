/* 导览配音: manifest 加载/?v= 换代/到站播放/切站暂停/预取/开关持久化/拒绝降级 */
import { boot } from "./harness.mjs";

const lastPlayed = (t) => t.ev("__audio.plays.length ? __audio.plays[__audio.plays.length-1]._src : ''");
const anySrc = (t, file) => t.ev(`__audio.instances.some(a => a._src.indexOf(${JSON.stringify(file)}) >= 0)`);
const byFile = (t, file) =>
  t.ev(`(function(){ for (let i = __audio.instances.length - 1; i >= 0; i--) {
      if (__audio.instances[i]._src.indexOf(${JSON.stringify(file)}) >= 0) return i; } return -1; })()`);

export async function run(ok) {
  const t = await boot();
  try {
    // 1-2. manifest 懒加载 + 换代参数
    ok(await t.waitFor(() => t.ev("!!narr.manifest")), "配音 manifest 已懒加载");
    ok(t.ev("narr.manifest.stops.length") === 12, "manifest 覆盖 12 站");
    ok(t.ev("narr.verQ()").startsWith("?v=") && t.ev("narr.verQ()").length > 10, "verQ 生成 ?v= 换代参数");

    // 3. 默认开启
    ok(t.doc.getElementById("btn-narr").textContent.includes("🔊"), "配音默认开启(按钮 🔊)");

    // 4-5. 进导览到站开口 + 预取下一站
    t.ev("enterTour(); 'ok'");
    await t.wait(750);                              // narrPlay 有 400ms 迟开口定时器
    const first = byFile(t, "tour-01.mp3");
    ok(first >= 0 && t.win.__audio.instances[first]._played, "到站自动播放 tour-01");
    ok(t.win.__audio.instances[first]._src.includes(t.ev("narr.manifest.ver")), "音频 src 带 ?v=ver");
    const nxt = byFile(t, "tour-02.mp3");
    ok(nxt >= 0 && t.win.__audio.instances[nxt]._loaded, "已预取下一站音频");

    // 6. 切站: 旧段暂停, 新段开口
    t.ev("tourGo(1); 'ok'");
    await t.wait(750);
    ok(t.win.__audio.instances[first]._everPaused, "切站时上一段被暂停");
    ok(lastPlayed(t).includes("tour-02.mp3"), "新到站播放 tour-02");

    // 7. 退出导览收音
    t.ev("exitTour(); 'ok'");
    ok(t.ev("narr.wanted") === -1, "退出导览清 wanted");

    // 8-9. 开关切换 + localStorage 持久化
    t.doc.getElementById("btn-narr").click();
    ok(t.ev("narr.on") === false && t.win.localStorage.getItem("stm-narr") === "0", "关闭配音并记住");
    ok(t.doc.getElementById("btn-narr").textContent.includes("🔇"), "按钮变 🔇");
    t.doc.getElementById("btn-narr").click();
    ok(t.ev("narr.on") === true && t.win.localStorage.getItem("stm-narr") === "1", "重开配音并记住");

    // 10. play() 被拒 → 静默降级不打断导览
    t.win.__audio.rejectNext = true;
    t.ev("enterTour(); 'ok'");
    await t.wait(800);
    ok(t.ev("narr.on") === false, "play 被拒自动降级关闭");
    ok(t.doc.getElementById("btn-narr").textContent.includes("🔇"), "降级后按钮 🔇");
    t.win.__audio.rejectNext = false;

    // 11. 偏好记忆: 新会话 narrOff
  } finally { t.close(); }

  const t2 = await boot({ narrOff: true });
  try {
    ok(t2.ev("narr.on") === false, "localStorage 记忆: 新会话保持静音");
    ok(t2.doc.getElementById("btn-narr").textContent.includes("🔇"), "新会话按钮 🔇");
  } finally { t2.close(); }
}
