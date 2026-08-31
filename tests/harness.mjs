/* jsdom 测试台：加载 index.html + Leaflet + 应用脚本到同一页面环境。
 * 用 DOM 注入 <script> 而非 vm.createContext：真实 jsdom Window 上
 * 'addEventListener' in window 成立，Leaflet 不会走 IE 分支；应用脚本的
 * 顶层 let/const 在全局词法环境里，后续 window.eval 可直接读写。 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join, resolve } from "node:path";
import { JSDOM, VirtualConsole } from "jsdom";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

function leafletSrc() {
  const vendored = join(ROOT, "assets/vendor/leaflet.js");   // 自托管后优先用线上同款
  try { return readFileSync(vendored, "utf8"); } catch {}
  return readFileSync(join(ROOT, "node_modules/leaflet/dist/leaflet.js"), "utf8");
}

function repoJson(rel) {
  return JSON.parse(readFileSync(join(ROOT, rel), "utf8"));
}

const EXTERNAL = '<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>';

export function loadApp({ url = "http://localhost:8765/index.html", narrOff = false } = {}) {
  let html = readFileSync(join(ROOT, "index.html"), "utf8");
  const m = html.match(/<script>\n(\/\* [\s\S]*)<\/script>/);   // 应用脚本=唯一裸 <script> 块
  if (!m) throw new Error("index.html 里没找到应用脚本块");
  const appSrc = m[1];
  html = html.replace(EXTERNAL, "").replace(m[0], "");

  const errors = [];
  const vc = new VirtualConsole();
  vc.on("jsdomError", e => errors.push("jsdomError: " + (e.detail?.stack || e.message)));
  vc.sendTo(console, { omitJSDOMErrors: true });
  const dom = new JSDOM(html, {
    url,
    runScripts: "dangerously",
    pretendToBeVisual: true,
    virtualConsole: vc,
    beforeParse(win) {
      // 布局桩: Leaflet 需要容器有尺寸
      for (const [prop, val] of [["clientWidth", 1280], ["clientHeight", 800]]) {
        Object.defineProperty(win.Element.prototype, prop, { get: () => val, configurable: true });
      }
      win.matchMedia = (q) => ({ matches: false, media: q, addListener() {}, removeListener() {},
        addEventListener() {}, removeEventListener() {}, dispatchEvent: () => false });
      // fetch 桩: 只喂仓库里的三份配置, 其余按空对象
      win.fetch = async (u) => {
        let path = String(u).replace(win.location.origin, "").split("?")[0];
        if (!path.startsWith("/")) path = "/" + path;
        const table = {
          "/maps/meta.json": repoJson("maps/meta.json"),
          "/maps/tiles.json": repoJson("maps/tiles.json"),
          "/assets/audio/manifest.json": repoJson("assets/audio/manifest.json"),
        };
        const body = table[path] ?? {};
        return { ok: true, status: 200, json: async () => body };
      };
      // Audio 探针桩: 记录 play/pause/src/_everPaused
      const reg = { instances: [], plays: [], pauses: [], rejectNext: false };
      win.__audio = reg;
      class AudioStub {
        constructor(src) {
          this._src = src || ""; this.preload = "auto";
          this._paused = true; this._everPaused = false; this._played = false; this._loaded = false;
          this._h = {}; reg.instances.push(this);
        }
        get src() { return this._src; }
        set src(v) { this._src = v; }
        play() {
          this._played = true; this._paused = false; reg.plays.push(this);
          return reg.rejectNext ? Promise.reject(new Error("NotAllowedError")) : Promise.resolve();
        }
        pause() { if (!this._paused) this._everPaused = true; this._paused = true; reg.pauses.push(this); }
        load() { this._loaded = true; }
        addEventListener(t, f) { (this._h[t] = this._h[t] || []).push(f); }
        removeEventListener() {}
        dispatchEvent() { return true; }
      }
      win.Audio = AudioStub;
      win.addEventListener("error", e => errors.push(String(e.error || e.message)));
    },
  });
  const win = dom.window;
  const inject = (src) => {
    const s = win.document.createElement("script");
    s.textContent = src;
    win.document.body.appendChild(s);
  };

  const api = {
    win, dom, errors,
    ev: (expr) => win.eval(expr),
    doc: win.document,
    audio: null,   // boot 后 = win.__audio
    wait: (ms) => new Promise(r => setTimeout(r, ms)),
    async waitFor(fn, timeout = 3000, step = 40) {
      const t0 = Date.now();
      while (Date.now() - t0 < timeout) {
        try { if (fn()) return true; } catch {}
        await new Promise(r => setTimeout(r, step));
      }
      return false;
    },
    close: () => win.close(),   // 清掉 jsdom 里的 dwell/narr 定时器, 免得拖住 node 退出
    injectLeaflet: () => inject(leafletSrc()),
    injectApp: () => inject(appSrc),
  };
  return api;
}

/* 等应用启动完成(ERAS 就绪), 并打上快飞补丁让 moveend 同步触发 */
export async function boot(opts = {}) {
  const t = loadApp(opts);
  t.injectLeaflet();
  // jsdom 的 SVGSVGElement 没有 createSVGRect → Leaflet 探测 Browser.svg=false →
  // getRenderer 拿到 null 渲染器直接崩; 真浏览器无此问题, 测试台里强制打开
  t.win.eval("L.Browser.svg = true; 'ok'");
  if (opts.narrOff) t.win.localStorage.setItem("stm-narr", "0");
  t.injectApp();
  const ok = await t.waitFor(() => t.ev("Array.isArray(ERAS) && ERAS.length === 6"));
  if (!ok) throw new Error("应用启动失败: ERAS 未就绪. typeof L/map/ERAS=" +
    [t.ev("typeof L"), t.ev("typeof map"), t.ev("typeof ERAS")].join("/") +
    " | 页面错误: " + t.errors.join(" ;; "));
  if (t.errors.length) throw new Error("页面运行报错: " + t.errors.join("; "));
  // flyTo 补丁: 延迟到下一个 tick 再瞬时 setView —— 真实 flyTo 的 moveend 在动画(2.2s)后
  // 才到, tourGo 是先 flyTo 再 map.once("moveend") 注册回调; 同步版会抢在注册前触发
  t.ev(`map.flyTo = function(c, z){ const self = this;
    setTimeout(function(){ self.setView(c, z, { animate: false }); }, 0); }; 'patched'`);
  return t;
}

/* 批注可见性: updateAnno 把隐藏元素 opacity 置 0, 显示为 "" */
export const annoVisibleStr = (t, id, kind = "_pg") =>
  t.ev(`(function(){ const a = ANNO.find(x => x.id === ${JSON.stringify(id)});
    const el = a[${JSON.stringify(kind)}] && a[${JSON.stringify(kind)}].getElement();
    return el ? String(el.style.opacity) : "missing"; })()`);

export const annoHasClass = (t, id, cls, kind = "_pg") =>
  t.ev(`(function(){ const a = ANNO.find(x => x.id === ${JSON.stringify(id)});
    const el = a[${JSON.stringify(kind)}] && a[${JSON.stringify(kind)}].getElement();
    return !!(el && el.classList.contains(${JSON.stringify(cls)})); })()`);
