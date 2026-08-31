#!/usr/bin/env python3
"""瓦片瘦身: maps/tiles/**/*.png → 同名 .webp (q75)
用法: python3 scripts/png2webp.py [--clean] [--force]
  --clean  转换并校验成功后删除 .png 原件
  --force  已存在的 .webp 若比 PNG 旧也强制重转
make_tiles.py 以后重切瓦片, 跑一遍本脚本即可再瘦身。
"""
import sys, os, time
from multiprocessing import Pool
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "maps", "tiles")
Q = 75          # 质量档: 视觉几乎无损, 体积约为 PNG 的 1/4~1/3
METHOD = 4      # webp 压缩力度 0-6, 4 是速度/压缩比平衡点

FORCE = False   # initializer 下发到 Pool 子进程(spawn 下 sys.argv 不继承, 不能在子进程读)

def convert(p):
    webp = p[:-4] + ".webp"
    if os.path.exists(webp) and not FORCE:
        # 防呆(88a1c8c 事故): 重切 PNG 后残留旧 webp 会被 skip 跳过, 坏瓦片永远不更新。
        # PNG 比 webp 新 = 陈旧, 报 stale 由 main 拦截, 须 --force 或先删 webp。
        return (p, "stale" if os.path.getmtime(p) > os.path.getmtime(webp) else "skip")
    try:
        img = Image.open(p)
        # 必须保留 alpha: 曾为省体积把透明垫成纯黑再存 RGB,
        # 结果每张历史地图带一圈不透明黑色方块、多层叠加也无法透出下层。
        # WebP 原生支持 alpha, 浏览器/Leaflet 渲染无碍。
        if img.mode != "RGBA":
            img = img.convert("RGBA")
        img.save(webp, "WEBP", quality=Q, method=METHOD)
        return (p, "ok")
    except Exception as e:
        return (p, f"ERR {e}")

def _init(force):
    global FORCE
    FORCE = force

def main():
    force = "--force" in sys.argv
    pngs = []
    for dirpath, _, files in os.walk(ROOT):
        for f in files:
            if f.endswith(".png"): pngs.append(os.path.join(dirpath, f))
    if not pngs:
        print("没有待转换的 PNG 瓦片"); return
    t0 = time.time()
    with Pool(8, initializer=_init, initargs=(force,)) as pool:
        results = pool.map(convert, pngs, chunksize=64)
    errs = [r for r in results if r[1].startswith("ERR")]
    print(f"转换 {len(results)} 张, 失败 {len(errs)}, 耗时 {time.time()-t0:.0f}s")
    for p, e in errs[:5]: print("  ", e, p)

    stale = [r for r in results if r[1] == "stale"]
    if stale and "--force" not in sys.argv:
        print(f"\n发现 {len(stale)} 张 .webp 比 PNG 旧 —— 重切过 PNG 但旧 webp 残留,")
        print("直接发布会上陈年旧瓦片。先删对应 webp 或加 --force 重转。前 5 张:")
        for p, _ in stale[:5]: print("  ", p)
        sys.exit(2)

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
