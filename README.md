# 上海时间地图 · Shanghai Time Map

一个「城市时空穿越」原型：把 1855–1973 五张已配准的上海历史地图与 2025 年 OSM
现状统一到同一坐标范围（Web Mercator），用单页应用实现**时间滑杆淡入淡出、卷帘对比、
名称变迁 POI** 三种穿越体验。

![六个时代的上海市区（1855–1973 为本项目重投影成果，2025 为 OSM 现状）](docs/eras.jpg)

## 快速开始

```bash
cd shanghai-time-map
python3 -m http.server 8765
# 浏览器打开 http://localhost:8765
```

> 必须走 http.server（或任意静态服务器），直接双击 index.html 会因 `file://`
> 协议无法 fetch `maps/meta.json` 而看不到图层。

## 操作

| 操作 | 效果 |
|---|---|
| 拖动底部时间轴 / 点击年份 / 键盘 ←→ | 单选某个时代（其余层淡出，交叉过渡 0.65s） |
| 右上图层面板 | 勾选即**叠加**多层；每层拖动条独立调透明度；层序固定（越近代越靠上） |
| 🔍 放大镜 | 鼠标处出现圆形镜片，内容放大两级细看路名文字（2025 焦点下放大 OSM；缩放/平移后自动同步；Esc 或再点按钮关闭） |
| ⇄ 卷帘对比 | 历史图层（左，含叠加层）与 2025 现状（右）可拖动分屏对比；切到 2025 时自动退出 |
| ▶ 穿越播放 | 自动从 1855 逐代播放到 2025 |
| 点击金色 POI | 名称变迁时间线，标注随所选时代自动切换 |
| URL hash | 当前时代/视野/缩进写入地址栏，刷新或分享链接可恢复 |

## 目录结构

```
shanghai-time-map/
├── index.html              # 单页应用（Leaflet，无构建步骤）
├── maps/                   # 统一范围的 EPSG:3857 PNG + meta.json
│   └── tiles/{year}/{z}/{x}/{y}.png   # 瓦片金字塔 z12-16（make_tiles.py 生成）
├── scripts/
│   ├── fetch_maps.py       # (重)下载 + 重投影管线
│   └── make_tiles.py       # PNG → 瓦片金字塔 + tiles.json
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
| 2025 | OpenStreetMap 瓦片 | [OSM](https://www.openstreetmap.org/copyright) |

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

## 已知限制 / 下一步

- 老图的配准精度有限（1855 图整体有几度旋转属正常），高倍放大时与 OSM 有百米级偏差；
- 名称变迁目前是 10 个手工 POI，下一步可以做成 GeoJSON 数据层并批量扩充；
- 卷帘模式目前固定「历史 vs 2025」，可扩展为任选两个时代互卷；
- 更远的路线（见讨论）：矢量化解译道路网做真正的跨时代 conflation、
  接入用户收藏扫描图的在线配准（GDAL gcps2wld / QGIS）工作流。
