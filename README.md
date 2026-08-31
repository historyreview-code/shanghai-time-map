# 上海时间地图 · Shanghai Time Map

一个「城市时空穿越」原型：把 1855–1973 五张已配准的上海历史地图与 2025 年 OSM
现状统一到同一坐标范围（Web Mercator），用单页应用实现**时间滑杆淡入淡出、卷帘对比、
名称变迁 POI** 三种穿越体验。

**线上版：<https://historyreview-code.github.io/shanghai-time-map/>**（GitHub Pages，
导览直达：加 `#tour=1`）

![六个时代的上海市区（1855–1973 为本项目重投影成果，2025 为 OSM 现状）](docs/eras.jpg)

## 快速开始

```bash
cd shanghai-time-map
python3 -m http.server 8765
# 浏览器打开 http://localhost:8765

npm install && npm test   # jsdom 回归测试(年代门控/批注/路名/配音/换代/落点)
```

> 必须走 http.server（或任意静态服务器），直接双击 index.html 会因 `file://`
> 协议无法 fetch `maps/meta.json` 而看不到图层。整站资源（Leaflet/OSM 瓦片/字体/音频）
> 均已同源自托管，运行与 QA 均不需要外网。

## 操作

| 操作 | 效果 |
|---|---|
| 打开页面 | 首访落在 **1855**（本地瓦片即显，零外网等待）；时间轴/键盘 ←→ 单选某个时代，换代为「瓦片就绪后再交叉淡化」——缓存命中近乎无缝，慢网也不空屏 |
| URL hash | 当前时代/视野/缩进写入地址栏，刷新或分享链接可恢复；`#y=1942` 等非锚点年份**就近吸附**最近年代 |
| 滚轮缩放 | 半级步进 + 灵敏度减半（`wheelPxPerZoomLevel: 120`），手感更可控 |
| 右上图层面板 | 勾选即**叠加**多层；每层拖动条独立调透明度；层序固定（越近代越靠上）；🎨 **年代调色**统一五图的黄度与对比（含纸纹颗粒+晕影，可关闭回原片）；📜 **老路名**（zoom≥15 浮现霞飞路/静安寺路等新旧名对照）与 ✏️ 历史区域批注（县城/租界示意范围，手绘滤镜+显影动画）均可开关 |
| 🔍 放大镜 | 鼠标处出现圆形镜片，内容放大两级细看路名文字（2025 焦点下放大 OSM；缩放/平移后自动同步；Esc 或再点按钮关闭；触屏设备自动隐藏） |
| ⇄ 卷帘对比 | 历史图层（左，含叠加层）与 2025 现状（右）可拖动分屏对比；切到 2025 时自动退出 |
| ▶ 穿越播放 | 自动从 1855 逐代播放到 2025 |
| 🎬 时间之旅 | 12 站自动导览：1855→2025 每站飞到地标、弹出解说卡并**自动配音**（云健语音，卡片下方金色细线为配音进度；🔊 可静音，偏好记忆；被浏览器拦截时静默降级），关键站自动开 POI 弹窗/卷帘、高亮相关批注——第 9 站（1945）会临时唤出已交还的租界作"百年送别"；支持上一步/下一步/Esc 退出；分享时在 URL 加 `#tour=1` 可直达。音频由 `scripts/make_tour_audio.py` 从文案生成（edge-tts），替换人声后重跑即可 |
| 点击金色 POI | 22 处地标（外滩、四行仓库、提篮桥犹太难民区、大上海计划江湾等）名称变迁时间线，标注随所选时代自动切换 |

窄屏（<860px）自动切换紧凑布局。

## 目录结构

```
shanghai-time-map/
├── index.html              # 单页应用（Leaflet，无构建步骤）
├── assets/
│   ├── vendor/             # 自托管 Leaflet 1.9.4（js+css，摆脱 unpkg 可用性依赖）
│   ├── longcang-subset.*   # 龙藏体子集（93字，批注与老路名用手写体；子集扩充后 url 加 ?v=N）
│   ├── audio/              # 导览配音 mp3 ×12 + manifest.json 时长表（ver=内容哈希换代）
│   └── og.jpg              # 分享卡片图（og:image）
├── maps/                   # 统一范围的 EPSG:3857 PNG + meta.json
│   └── tiles/{year}/{z}/{x}/{y}.webp   # 瓦片金字塔 z12-16，WebP
│   └── tiles/osm/…                     # OSM 底图自托管镜像 z11-16（bbox 内，同 TILE_VER）
├── scripts/
│   ├── fetch_maps.py       # (重)下载 + 重投影管线（已配准 GeoTIFF）
│   ├── warp_custom.py      # 自定义扫描图配准管线（GCP → Delaunay 分段线性纠正）
│   ├── make_tiles.py       # PNG → 瓦片金字塔 + tiles.json（可按年增量）
│   ├── png2webp.py         # PNG 瓦片批量转 WebP（--clean 删源 PNG；webp 比 PNG 旧会拦下并要求 --force）
│   ├── fetch_osm_tiles.py  # OSM 底图自托管镜像生成（一次性礼貌抓取 bbox z11-16）
│   ├── make_tour_audio.py  # 导览配音生成：文案 → edge-tts → 三关QA → manifest
│   └── make_qa_offline.py  # 零外网 QA 试验台（OSM 自托管后整站离线可用，此台留作存档）
├── tests/                  # jsdom 回归测试：npm test（年代门控/批注/路名/配音/换代/落点）
└── README.md
```

## 数据来源

| 年代 | 图名 | 来源 (Stanford druid) |
|---|---|---|
| 1855 | Ground Plan of the Foreign Settlement | [cp231qk1515](https://purl.stanford.edu/cp231qk1515) |
| 1914 | The New Map of Shanghai City | [gh720pr2699](https://purl.stanford.edu/gh720pr2699) |
| 1928 | Map of Shanghai | [nh811hh4637](https://purl.stanford.edu/nh811hh4637) |
| 1945 | New Map of Shanghai, July 1945 | [cg169bt4299](https://purl.stanford.edu/cg169bt4299) |
| 1973 | Шанхай / Shanghai（俄文版） | [zj386tq6375](https://purl.stanford.edu/zj386tq6375) |
| 2025 | OpenStreetMap 瓦片（**自托管镜像**，`scripts/fetch_osm_tiles.py` 一次性抓取 bbox 内 z11-16 并转 WebP） | [OSM](https://www.openstreetmap.org/copyright) |

© OpenStreetMap contributors 署名在页面缩放控件旁常驻（含卷帘两半），自托管不改变 ODbL 署名义务。

历史地图版权归 [Virtual Shanghai](https://virtualshanghai.net) 项目，配准版经
Stanford Digital Repository 发布，**公有领域（CC Public Domain Mark）**，可自由使用。

POI 名称变迁（霞飞路→淮海中路、跑马厅→人民广场等）为依据上海地方志通行说法
人工整理的**示意数据**，个别年份在史学界有出入，仅供参考。

## 管线（scripts/fetch_maps.py）

1. （一次性）从 Stanford stacks 下载各图配准后的 master GeoTIFF；
2. `rasterio.warp.reproject` 把每张图重采样到统一 bbox
   `121.42–121.525°E, 31.165–31.295°N`（WGS84）的 EPSG:3857 网格；
3. 用 alpha 掩膜 + 2 次腐蚀去除重投影毛边，输出 RGBA PNG；
4. 生成 `maps/meta.json`（供 index.html fetch）。

新增一个年代只需：找一张已配准的 GeoTIFF → 在 `MAPS` 列表加一行 → 重跑脚本。

## 管线二：自定义扫描图配准（scripts/warp_custom.py）

手里只有**未配准的扫描图/照片**时，用控制点（GCP）自己配准：

```bash
python3 scripts/warp_custom.py --img 扫描图.jpg --year 1937 \
  --title "孤岛时期的上海" --title-short "1937" \
  --gcp 102,455,121.4901,31.2396 \   # 像素x,像素y,经度,纬度（至少 3 个，建议 6+ 且四角+中心分布）
  --gcp 3120,380,121.4945,31.2431 \
  --gcp 98,2890,121.4862,31.2235 \
  --gcp 3050,2955,121.4918,31.2199
python3 scripts/make_tiles.py 1937     # 只切这一年（增量）
python3 scripts/png2webp.py --clean    # 转 WebP 并删 PNG 瓦片
```

数学：GCP 经 mercator 投影后做 **Delaunay 三角剖分 + 分段线性（重心坐标）反算**，
在 GCP 处精确、边缘不外推卷曲（曾在相同数据上对比 TPS/Rbf：mercator 大数值下病态，
内部误差可达 50%+，故弃用）；输出统一 BBOX 的 RGBA PNG 并自动追加 meta.json。
已在浏览器端到端验证：自定义年代出现在时间轴、瓦片正常加载。
在线点选 GCP 工作流的设计见 `docs/georef-plan.md`。

## 已知限制 / 下一步

- 老图的配准精度有限（1855 图整体有几度旋转属正常），高倍放大时与 OSM 有百米级偏差；
- 卷帘模式目前固定「历史 vs 2025」，可扩展为任选两个时代互卷；
- 在线配准（浏览器里点 GCP，见 `docs/georef-plan.md`）、
  矢量化解译道路网做真正的跨时代 conflation 属更远路线。
- 部署提示：静态服务器若不发缓存头，页面已对 meta/tiles.json 用 `no-cache`
  重验证规避滞后；瓦片建议配置长期缓存 + 内容变更时改目录名。

## 部署（GitHub Pages）

仓库 `historyreview-code/shanghai-time-map`，Pages 从 `main` 分支根目录发布，
`git push origin main` 后 1-2 分钟自动更新。部署内容 = 仓库本身：
瓦片（`maps/tiles/**.webp`，约 28M）已入库，大体积原图（~225M）不入库、
由 `scripts/fetch_maps.py` 重建。
