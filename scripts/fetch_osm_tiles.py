#!/usr/bin/env python3
"""OSM 底图自托管: 下载项目 bbox 内 z11-16 官方瓦片 → 转 WebP → maps/tiles/osm/。

为什么自托管: tile.openstreetmap.org 大陆直连不稳(首屏黑等/卷帘右半空白),
本站全部同源后首屏/换代/卷帘/放大镜走同一条连接, QA 也确定性。
约 823 张一次性拉取, 频率礼貌(0.12s 间隔+指数退避), 符合 OSM 瓦片使用政策。
署名义务: 前端 attribution 已带 (c) OpenStreetMap contributors, 自托管不可去除。

用法: python3 scripts/fetch_osm_tiles.py [--force]   # 已存在的 webp 默认跳过
"""
import argparse
import io
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "maps" / "tiles" / "osm"
BBOX = (121.42, 31.165, 121.525, 31.295)   # 与 meta.json 一致
ZMIN, ZMAX = 11, 16
UA = "shanghai-time-map/1.0 (github.com/historyreview-code/shanghai-time-map; one-time static mirror)"
TILEHOSTS = [
    "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    "https://a.tile.openstreetmap.org/{z}/{x}/{y}.png",
    "https://b.tile.openstreetmap.org/{z}/{x}/{y}.png",
]


def latlng2tile(lat, lng, z):
    n = 2 ** z
    x = (lng + 180.0) / 360.0 * n
    y = (1.0 - math_log_tan(lat)) / 2.0 * n
    return x, y


def math_log_tan(lat):
    import math
    return math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi


def tile_range(z):
    w, s, e, n = BBOX
    x0, y0 = latlng2tile(n, w, z)
    x1, y1 = latlng2tile(s, e, z)
    return range(int(x0), int(x1) + 1), range(int(y0), int(y1) + 1)


def fetch(url, tries=4):
    delay = 2
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read()
        except Exception as exc:
            if i == tries - 1:
                raise
            print(f"  重试 {i+1}/{tries-1} ({exc}); {delay}s 后换源再试", flush=True)
            time.sleep(delay)
            delay *= 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="已存在的 webp 也重下重转")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    jobs = []
    for z in range(ZMIN, ZMAX + 1):
        xs, ys = tile_range(z)
        for x in xs:
            for y in ys:
                jobs.append((z, x, y))
    print(f"bbox {BBOX} z{ZMIN}-{ZMAX} 共 {len(jobs)} 张")

    done = skip = fail = 0
    t0 = time.time()
    for i, (z, x, y) in enumerate(jobs):
        dst = OUT / str(z) / str(x) / f"{y}.webp"
        if dst.exists() and not args.force:
            skip += 1
            continue
        png = None
        for host in TILEHOSTS:
            try:
                png = fetch(host.format(z=z, x=x, y=y))
                break
            except Exception:
                continue
        if png is None:
            print(f"  FAIL z{z}/{x}/{y}", flush=True)
            fail += 1
            continue
        img = Image.open(io.BytesIO(png)).convert("RGB")
        dst.parent.mkdir(parents=True, exist_ok=True)
        img.save(dst, "WEBP", quality=80, method=6)
        done += 1
        time.sleep(0.12)   # 对官方瓦片服务礼貌一点
        if done % 50 == 0:
            print(f"  {done} 张完成 ({i+1}/{len(jobs)}), {time.time()-t0:.0f}s", flush=True)

    total = sum(1 for _ in OUT.rglob("*.webp"))
    size = sum(f.stat().st_size for f in OUT.rglob("*.webp")) / 1e6
    print(f"完成: 新转 {done}, 跳过 {skip}, 失败 {fail}; 库内共 {total} 张 {size:.1f}MB")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
