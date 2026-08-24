# 在线配准工作流设计（roadmap ④ 第二阶段）

> 目标：让用户在浏览器里上传一张自己收藏的上海老地图扫描件，点几组控制点，
> 就能像内置六个年代一样出现在时间轴上。核心纠算算法已落地并验证
> （`scripts/warp_custom.py`），本文设计的是它的浏览器化/服务化包装。

## 已完成的基础（CLI 管线）

```
扫描图 + ≥3 个 GCP(px,py → lng,lat)
  → warp_custom.py：GCP 转 Web Mercator → Delaunay 三角剖分
    → 逐输出像素分段线性反算(重心坐标) → 统一 BBOX RGBA PNG → 追加 meta.json
  → make_tiles.py {year}（增量切 z12-16 瓦片）
  → png2webp.py --clean（WebP 化）
  → 浏览器刷新即见新年代（页面用 no-cache 重验证 meta/tiles.json）
```

验证记录（2026-08-25）：合成 2030 年测试图，4 个 GCP，GCP 与边中点几何误差
0.00px；浏览器端瓦片正常加载、与 OSM 底图对齐，随后清理。

**关键算法决策**：不用 TPS/Rbf——Web Mercator 坐标数值 ~1.3e7，薄板样条在此
量级病态（实测内部误差 50%+，中心化也救不回来）；Delaunay 分段线性在 GCP 处
精确、只在三角面内插值、凸包外不外推，是少 GCP 场景的稳健标准选择。代价是
GCP 之间是线性过渡，弯曲变形大的图需要更密的 GCP（8-15 个）。

## 在线版本设计

### 交互流（单页，无后端账号）

1. **上传**：拖入图片（jpeg/png，≤20MB）。前端直接 `<img>` 预览，不先传服务器。
2. **粗定位**：地图侧飞到上海，用户在**底图（OSM/某个历史年代）上点 1 个锚点**，
   图像侧按 EXIF/用户选择初始对齐（默认把图像中心对到锚点、等比缩放铺满 BBOX）。
3. **点 GCP**：双栏视图——左侧扫描图、右侧地图，交替点选：
   图上点一个路口 → 地图上点同一个路口，连成一条编号引线。≥3 个即可预览，
   界面提示「建议 6+，四角 + 中心分布」。支持拖动微调、删除。
4. **实时预览**：GCP ≥3 后，前端用与 warp_custom 相同的 Delaunay 逻辑做
   **低分辨率快速试算**（图像降采样到 ~512px，输出网格 256px，Canvas 绘制），
   叠在底图上以 60% 透明度实时显示，GCP 处画十字标记。
   增删改 GCP 200ms 防抖后重算——用户能立刻看到「这块歪了，再加一个点」。
5. **残差面板**：每个 GCP 显示 leave-one-out 误差（px 与 米），>50m 的标红，
   帮用户定位点错的对照。
6. **提交出图**：满意后点「生成年代」→ POST 到本地小服务
   （`python3 scripts/server.py`，FastAPI，复用 warp_custom.py + make_tiles.py），
   服务端全分辨率纠算 + 切瓦片 + 写 meta.json → 前端刷新图层即出现。

### 前端技术要点

- 双栏用两个 Leaflet 实例（右）+ 一个 `L.CRS.Simple` 实例（左，图像坐标），
  交互同步（缩放/平移 mirroring，比例不同步只同步中心）。
- 前端试算：JS 移植 `fit_inverse`（Delaunay 用 d3-delaunay，~10KB，无依赖），
  输出 256×~180 网格做仿射纹理映射（`ctx.transform` 逐三角形贴图，
  即 Canvas 版 warp）。
- 上传出图走 `FormData`，服务返回进度（warp 是 CPU 密集，~4k 宽图 8 核约 15-30s）。

### 服务端（可选云化路径）

`scripts/server.py`（FastAPI + uvicorn，本地跑）：

```
POST /api/georef  {image, year, title, gcps[]}
  → 校验年份不冲突 → 存 maps/uploads/{year}.jpg
  → 调 warp_custom.warp() → maps/{year}.png → make_tiles.retile()
  → png2webp 单年 → 返回 {ok, year, tile_count}
DELETE /api/era/{year}  → 移除 meta 条目 + tiles 目录
```

部署形态三选一：
1. **纯本地**（默认）：全部在用户机器，数据不出门，适合个人收藏场景；
2. **小 VPS**：加 basic auth + 上传限额，好友共享年代库；
3. **无后端 PWA**：warp 搬到 Web Worker（Delaunay + 双线性采样纯 JS，全分辨率
   ~4k 图预计 <10s），瓦片在浏览器用 canvas 生成、存 IndexedDB——完全静态托管。
   缺点是首次加载慢、换设备不同步。**推荐先做 1，接口按 2 设计。**

### 数据安全与出处

- 上传图默认只存本地；公开分享前弹一次「确认你有权分享此图」；
- meta.json 加 `source`/`uploaded_by` 字段，展示在图层面板 tooltip。

## 分期

| 期 | 内容 | 预估 |
|---|---|---|
| M1 | 双栏点 GCP + 前端低清预览（纯静态页 `tools/georef.html`） | 1 天 |
| M2 | FastAPI 出图 + 增量瓦片 + 年代管理（增/删） | 半天 |
| M3 | leave-one-out 残差面板、GCP 建议（自动找路口交叉点） | 1 天 |
| M4 | Web Worker 全浏览器版 / 云化部署 | 按需 |
