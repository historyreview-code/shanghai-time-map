#!/usr/bin/env python3
"""生成零外网 QA 试验台: maps/osmstub 灰砖替代在线 OSM + _qa_offline.html 改写瓦片模板。
用途: 无头 Chrome 截图/dump-dom 验证导览全流程不再受外网抖动影响。
用法: python3 scripts/make_qa_offline.py   (产物已被 .gitignore, 可随时重建)"""
import math, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def build_stubs(zooms=(13, 14, 15, 16)):
    from PIL import Image
    LON0, LAT0, LON1, LAT1 = 121.42, 31.165, 121.525, 31.295   # 与 meta.json bbox 一致
    n = 0
    for z in zooms:
        def xy(lon, lat):
            xt = (lon + 180) / 360 * (1 << z)
            yt = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * (1 << z)
            return int(xt), int(yt)
        x0, y0 = xy(LON0, LAT1); x1, y1 = xy(LON1, LAT0)
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                p = ROOT / "maps" / "osmstub" / str(z) / str(x) / f"{y}.png"
                if not p.exists():
                    p.parent.mkdir(parents=True, exist_ok=True)
                    Image.new("RGB", (256, 256), (118, 124, 138)).save(p)
                    n += 1
    print(f"osmstub 新建 {n} 张")

def build_harness():
    s = (ROOT / "index.html").read_text(encoding="utf-8")
    s2 = s.replace("https://tile.openstreetmap.org/{z}/{x}/{y}.png", "maps/osmstub/{z}/{x}/{y}.png")
    assert s2 != s, "未找到 OSM 模板, index.html 可能已变更"
    (ROOT / "_qa_offline.html").write_text(s2, encoding="utf-8")
    print("_qa_offline.html OK")

if __name__ == "__main__":
    build_stubs()
    build_harness()
