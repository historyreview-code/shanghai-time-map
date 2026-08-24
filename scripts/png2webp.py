#!/usr/bin/env python3
"""瓦片瘦身: maps/tiles/**/*.png → 同名 .webp (q75)
用法: python3 scripts/png2webp.py [--clean]
  --clean  转换并校验成功后删除 .png 原件
make_tiles.py 以后重切瓦片, 跑一遍本脚本即可再瘦身。
"""
import sys, os, time
from multiprocessing import Pool
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "maps", "tiles")
Q = 75          # 质量档: 视觉几乎无损, 体积约为 PNG 的 1/4~1/3
METHOD = 4      # webp 压缩力度 0-6, 4 是速度/压缩比平衡点

def convert(p):
    webp = p[:-4] + ".webp"
    if os.path.exists(webp):
        return (p, "skip")
    try:
        img = Image.open(p)
        if img.mode in ("RGBA", "P"):
            bg = Image.new("RGB", img.size, (0, 0, 0))
            rgba = img.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[3])
            img = bg
        img.save(webp, "WEBP", quality=Q, method=METHOD)
        return (p, "ok")
    except Exception as e:
        return (p, f"ERR {e}")

def main():
    pngs = []
    for dirpath, _, files in os.walk(ROOT):
        for f in files:
            if f.endswith(".png"): pngs.append(os.path.join(dirpath, f))
    if not pngs:
        print("没有待转换的 PNG 瓦片"); return
    t0 = time.time()
    with Pool(8) as pool:
        results = pool.map(convert, pngs, chunksize=64)
    errs = [r for r in results if r[1].startswith("ERR")]
    print(f"转换 {len(results)} 张, 失败 {len(errs)}, 耗时 {time.time()-t0:.0f}s")
    for p, e in errs[:5]: print("  ", e, p)

    # 校验: 每张 webp 可解码且尺寸与 png 一致
    bad = 0
    for p, st in results:
        if st == "skip": continue
        w = p[:-4] + ".webp"
        try:
            a, b = Image.open(p), Image.open(w)
            if a.size != b.size: bad += 1
        except Exception:
            bad += 1
    print(f"校验不通过: {bad}")
    if errs or bad: sys.exit(1)

    if "--clean" in sys.argv:
        removed = 0
        for p, st in results:
            if os.path.exists(p[:-4] + ".webp"):   # 只要 webp 在(含此前已转的)就删 png
                os.remove(p); removed += 1
        print(f"已删除 {removed} 个 .png 原件")

if __name__ == "__main__":
    main()
