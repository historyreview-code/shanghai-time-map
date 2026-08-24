#!/usr/bin/env python3
"""把 maps/shanghai-*.png 切成 EPSG:3857 瓦片金字塔 (z12-16)。

输入是 fetch_maps.py 生成的统一范围 RGBA PNG（覆盖 BBOX_4326），
输出 maps/tiles/{year}/{z}/{x}/{y}.png + maps/tiles.json（哪些年份有瓦片）。
全透明瓦片跳过不落盘。
"""
import json
import math
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
MAPS = os.path.join(ROOT, "maps")
TILES = os.path.join(MAPS, "tiles")

BBOX_4326 = (121.42, 31.165, 121.525, 31.295)  # 与 fetch_maps.py 保持一致
Z_MIN, Z_MAX = 12, 16
TILE = 256
ORIGIN = 20037508.342789244  # Web Mercator 半幅 (米)


def mercator_bbox():
    import pyproj
    t = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    x0, y0 = t.transform(BBOX_4326[0], BBOX_4326[1])
    x1, y1 = t.transform(BBOX_4326[2], BBOX_4326[3])
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def retile(png_path, year):
    img = Image.open(png_path).convert("RGBA")
    mb = mercator_bbox()
    world = 2 * ORIGIN
    out_root = os.path.join(TILES, str(year))
    n_tiles = 0

    for z in range(Z_MIN, Z_MAX + 1):
        world_px = TILE << z
        # bbox 在该缩放级下的全局像素范围（round 后统一整数坐标系, y 向下）
        px0 = round((mb[0] + ORIGIN) / world * world_px)
        px1 = round((mb[2] + ORIGIN) / world * world_px)
        py0 = round((ORIGIN - mb[3]) / world * world_px)   # top
        py1 = round((ORIGIN - mb[1]) / world * world_px)   # bottom
        tw, th = px1 - px0, py1 - py0
        if tw <= 0 or th <= 0:
            continue
        resized = img if (tw, th) == img.size else img.resize((tw, th), Image.LANCZOS)

        tx0, tx1 = px0 // TILE, -(-px1 // TILE)   # ceil
        ty0, ty1 = py0 // TILE, -(-py1 // TILE)
        for tx in range(tx0, tx1):
            for ty in range(ty0, ty1):
                # 瓦片全局像素区间与图片区间的交集
                ix0, ix1 = max(tx * TILE, px0), min(tx * TILE + TILE, px1)
                iy0, iy1 = max(ty * TILE, py0), min(ty * TILE + TILE, py1)
                if ix1 <= ix0 or iy1 <= iy0:
                    continue
                canvas = Image.new("RGBA", (TILE, TILE), (0, 0, 0, 0))
                crop = resized.crop((ix0 - px0, iy0 - py0, ix1 - px0, iy1 - py0))
                canvas.paste(crop, (ix0 - tx * TILE, iy0 - ty * TILE))
                if canvas.getchannel("A").getextrema()[1] == 0:
                    continue  # 全透明, 不落盘
                out_dir = os.path.join(out_root, str(z), str(tx))
                os.makedirs(out_dir, exist_ok=True)
                canvas.save(os.path.join(out_dir, f"{ty}.png"), optimize=True)
                n_tiles += 1
        print(f"  [{year}] z{z}: {tw}x{th}px -> tiles {tx1-tx0}x{ty1-ty0}", file=sys.stderr)
    return n_tiles


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None   # 指定年份只切该年(增量)
    meta = json.load(open(os.path.join(MAPS, "meta.json")))
    tiles_path = os.path.join(MAPS, "tiles.json")
    done = json.load(open(tiles_path)) if (only and os.path.exists(tiles_path)) else {}
    for m in meta:
        if only and str(m["year"]) != only:
            continue
        png = os.path.join(MAPS, m["file"])
        if not os.path.exists(png):
            continue
        n = retile(png, m["year"])
        done[str(m["year"])] = True
        print(f"[ok] {m['year']}: {n} tiles")
    json.dump(done, open(tiles_path, "w"), indent=1)
    print("tiles.json:", sorted(done, key=int))


if __name__ == "__main__":
    main()
