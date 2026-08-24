#!/usr/bin/env python3
"""
把 Stanford 下载的 Virtual Shanghai GeoTIFF 统一重投影到 EPSG:3857、
统一市区范围, 输出 RGBA PNG 供 Leaflet ImageOverlay 使用。

输入: /tmp/stanford_tif/ID_*.tif (curl 下载, 见 README)
输出: ../maps/shanghai-<year>.png + meta.json
"""
import json
import os

import numpy
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject, transform_bounds
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "maps"))

# 上海市市区统一范围 (WGS84)
BBOX_4326 = (121.42, 31.165, 121.525, 31.295)

MAPS = [
    dict(src="/tmp/stanford_tif/ID_190.tif", year=1855,
         title="Ground Plan of the Foreign Settlement (英租界平面图)",
         title_short="1855 · 英租界平面图",
         druid="cp231qk1515"),
    dict(src="/tmp/stanford_tif/ID_326.tif", year=1914,
         title="The New Map of Shanghai City (新上海地图)",
         title_short="1914 · 新上海地图",
         druid="gh720pr2699"),
    dict(src="/tmp/stanford_tif/ID_468.tif", year=1928,
         title="Map of Shanghai (上海地图)",
         title_short="1928 · 上海地图",
         druid="nh811hh4637"),
    dict(src="/tmp/stanford_tif/ID_255.tif", year=1945,
         title="New Map of Shanghai, July 1945 (新上海地图)",
         title_short="1945 · 新上海地图",
         druid="cg169bt4299"),
    dict(src="/tmp/stanford_tif/ID_225.tif", year=1973,
         title="Шанхай / Shanghai, 1973 (俄文版上海市街图)",
         title_short="1973 · 俄文上海城市图",
         druid="zj386tq6375"),
]

ATTR = ("地图: Virtual Shanghai 项目 (virtualshanghai.net), 经 Stanford Digital "
        "Repository 配准发布, 公有领域 (CC Public Domain Mark)")

MAX_WIDTH = 5200


def mercator_bounds():
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    x0, y0 = t.transform(BBOX_4326[0], BBOX_4326[1])
    x1, y1 = t.transform(BBOX_4326[2], BBOX_4326[3])
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def convert(spec):
    out_png = os.path.join(OUT, f"shanghai-{spec['year']}.png")
    if os.path.exists(out_png):
        print(f"[skip] {spec['year']}")
        return dict(file=os.path.basename(out_png), **{k: spec[k] for k in
                   ("year", "title", "title_short", "druid")})
    mb = mercator_bounds()
    width_m = mb[2] - mb[0]
    height_m = mb[3] - mb[1]

    with rasterio.open(spec["src"]) as src:
        print(f"[{spec['year']}] src: {src.width}x{src.height} crs={src.crs} "
              f"bounds={tuple(round(b, 4) for b in src.bounds)}")
        # 目标分辨率: 与源数据在市区范围内的原生分辨率相当, 但不超过 MAX_WIDTH
        src_bounds_3857 = transform_bounds(src.crs, "EPSG:3857", *src.bounds,
                                           densify_pts=21)
        overlap_w = max(0, min(src_bounds_3857[2], mb[2]) - max(src_bounds_3857[0], mb[0]))
        if overlap_w > 0 and src.res:
            # 源分辨率(度/米粗糙换算): 用 3857 下重叠宽度对应的源像素数
            from rasterio.warp import transform as warp_transform
            # 简化: 假定源接近等距投影, 用平均分辨率估算
            px_per_m = 1.0 / max(src.res)
            est_width = int(overlap_w * px_per_m * 0.9)
        else:
            est_width = MAX_WIDTH
        width = max(2400, min(MAX_WIDTH, est_width))
        height = max(1, int(round(width * height_m / width_m)))

        dst = numpy.zeros((src.count, height, width), dtype="uint8")
        from rasterio.warp import reproject as rp, Resampling as RS
        rp(
            source=rasterio.band(src, list(range(1, src.count + 1))),
            destination=dst,
            src_transform=src.transform, src_crs=src.crs,
            dst_transform=rasterio.transform.from_bounds(*mb, width=width, height=height),
            dst_crs="EPSG:3857",
            resampling=RS.bilinear,
            src_nodata=None, dst_nodata=0,
            init_dest_nodata=True,
        )
        # 有效范围掩膜: 目标网格里落进源数据 coverage 的部分
        mask = dst.max(axis=0) > 0

    if dst.shape[0] >= 3:
        rgb = dst[:3].transpose(1, 2, 0)
    else:
        g = dst[0]
        rgb = numpy.dstack([g, g, g])
    alpha = (mask * 255).astype("uint8")
    # 边缘轻微腐蚀, 去掉重投影毛边
    try:
        from scipy.ndimage import binary_erosion
        alpha = (binary_erosion(mask, iterations=2) * 255).astype("uint8")
    except Exception:
        pass
    rgba = numpy.dstack([rgb, alpha[:, :, None]])
    Image.fromarray(rgba, "RGBA").save(out_png, optimize=True)
    mb_size = os.path.getsize(out_png) / 1e6
    print(f"[ok] {os.path.basename(out_png)}: {width}x{height}, {mb_size:.1f} MB")
    return dict(file=os.path.basename(out_png), year=spec["year"],
                title=spec["title"], title_short=spec["title_short"],
                druid=spec["druid"])


if __name__ == "__main__":
    items = []
    for s in MAPS:
        if not os.path.exists(s["src"]):
            print(f"[miss] {s['year']} ({s['src']} 不存在)")
            continue
        try:
            items.append(convert(s))
        except Exception as exc:   # 半截文件/坏文件 → 跳过不中断
            print(f"[FAIL] {s['year']}: {exc}")
    meta = []
    for it in sorted(items, key=lambda x: x["year"]):
        it["bbox"] = list(BBOX_4326)
        it["attribution"] = ATTR
        it["source"] = f"https://purl.stanford.edu/{it['druid']}"
        meta.append(it)
    json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"),
              ensure_ascii=False, indent=2)
    print("meta.json:", [m["year"] for m in meta])
