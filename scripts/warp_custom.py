#!/usr/bin/env python3
"""用户扫描图配准核心：控制点 → 重采样到统一 BBOX 的 EPSG:3857 RGBA PNG。

在线配准工作流(④)的服务端核心。CLI 先行，Web UI(在 OSM 底图上点控制点)按
docs/georef-plan.md 后续接入，二者共用本模块。

用法:
  python3 scripts/warp_custom.py --img scan.jpg --year 1988 \
      --title "1988年交通图" --title-short "1988 · 交通图" \
      --gcp 100,80,121.4600,31.2350  --gcp 800,120,121.4950,31.2380 \
      --gcp 140,900,121.4640,31.2100 --gcp 760,880,121.4920,31.2120

  --gcp 格式: 图片像素x,像素y,经度,纬度  (像素 y 向下, 左上为原点; ≥3 个)
  --width   输出 PNG 宽度像素 (默认 4096, 越大越清晰)
输出: maps/<year>.png + meta.json 追加条目; 之后跑
  python3 scripts/make_tiles.py <year> && python3 scripts/png2webp.py --clean
"""
import argparse, json, os, sys
import numpy as np
from PIL import Image
import pyproj

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
MAPS = os.path.join(ROOT, "maps")
BBOX_4326 = (121.42, 31.165, 121.525, 31.295)   # 与 make_tiles.py 一致

TR = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)


def mercator_bbox():
    x0, y0 = TR.transform(BBOX_4326[0], BBOX_4326[1])
    x1, y1 = TR.transform(BBOX_4326[2], BBOX_4326[3])
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def fit_inverse(gcps):
    """返回 (X, Y)mercator数组 → (sx, sy, valid) 源像素坐标 + 有效掩码。
    ≥3 点用 Delaunay 分片线性插值(gdalwarp 少点配准的标准行为):
    控制点上精确、三角形内线性、凸包外 invalid —— 无 TPS 的全局震荡,
    也不受 mercator 坐标 ~1.3e7 量级的数值条件问题影响。scipy 缺失时退化仿射。"""
    dst = np.array([list(TR.transform(g["lng"], g["lat"])) for g in gcps])
    src = np.array([[g["px"], g["py"]] for g in gcps], dtype=float)
    if len(gcps) >= 3:
        try:
            from scipy.spatial import Delaunay
            tri = Delaunay(dst)

            def piecewise(X, Y):
                q = np.stack([np.asarray(X).ravel(), np.asarray(Y).ravel()], axis=1)
                s = tri.find_simplex(q, tol=1e-6)   # 边界容差: 消GCP多边形边上的发丝透明缝
                valid = s >= 0
                sx = np.full(len(q), np.nan)
                sy = np.full(len(q), np.nan)
                if valid.any():
                    si = s[valid]
                    t = tri.transform[si, :2, :2]                 # (m,2,2) 重心坐标仿射变换
                    b = q[valid] - tri.transform[si, 2]           # 相对三角形原点
                    bary = np.einsum('nij,nj->ni', t, b)          # λ1,λ2 (scipy 文档式)
                    w = np.concatenate([bary, 1 - bary.sum(axis=1, keepdims=True)], axis=1)
                    verts = tri.simplices[si]                     # (m,3)
                    pts = w[:, 0:1]*src[verts[:, 0]] + w[:, 1:2]*src[verts[:, 1]] + w[:, 2:3]*src[verts[:, 2]]
                    sx[valid], sy[valid] = pts[:, 0], pts[:, 1]
                return (sx.reshape(np.shape(X)), sy.reshape(np.shape(Y)), valid.reshape(np.shape(X)))
            return piecewise
        except ImportError:
            print("scipy 不可用, 退化为仿射(凸包不裁剪)", file=sys.stderr)
    c = dst.mean(axis=0)
    A = np.column_stack([dst - c, np.ones(len(dst))])
    cx, *_ = np.linalg.lstsq(A, src[:, 0], rcond=None)
    cy, *_ = np.linalg.lstsq(A, src[:, 1], rcond=None)

    def affine(X, Y):
        Xc, Yc = np.asarray(X) - c[0], np.asarray(Y) - c[1]
        return cx[0]*Xc + cx[1]*Yc + cx[2], cy[0]*Xc + cy[1]*Yc + cy[2], np.ones(np.shape(X), bool)
    return affine


def bilinear(img, sx, sy, valid):
    """向量化双线性采样; img HxWxC uint8, sx/sy 浮点数组, valid 布尔。"""
    H, W = img.shape[:2]
    x0 = np.clip(np.floor(sx).astype(int), 0, W-2)
    y0 = np.clip(np.floor(sy).astype(int), 0, H-2)
    fx = np.clip(sx - x0, 0, 1)[..., None]
    fy = np.clip(sy - y0, 0, 1)[..., None]
    p00 = img[y0, x0]; p10 = img[y0, x0+1]; p01 = img[y0+1, x0]; p11 = img[y0+1, x0+1]
    out = (p00*(1-fx)*(1-fy) + p10*fx*(1-fy) + p01*(1-fx)*fy + p11*fx*fy)
    out = np.where(valid[..., None], out, 0).astype(np.uint8)
    return out


def warp(img, gcps, out_w=4096):
    inv = fit_inverse(gcps)
    mb = mercator_bbox()
    aspect = (mb[3]-mb[1]) / (mb[2]-mb[0])
    out_h = round(out_w * aspect)
    arr = np.asarray(img.convert("RGBA"), dtype=np.uint8)
    H, W = arr.shape[:2]
    rows = []
    for j in range(out_h):                      # 逐行分块, 控制内存
        X = np.linspace(mb[0], mb[2], out_w, endpoint=False) + (mb[2]-mb[0])/out_w/2
        Y = np.full(out_w, mb[3] - (j+0.5)*(mb[3]-mb[1])/out_h)
        sx, sy, valid = inv(X, Y)
        valid &= (sx >= 0) & (sx <= W-1) & (sy >= 0) & (sy <= H-1)
        rows.append(bilinear(arr, sx, sy, valid))
    out = np.stack(rows)
    print(f"重采样 {W}x{H} → {out_w}x{out_h}, 覆盖率 "
          f"{(out[...,3]>0).mean()*100:.1f}%", file=sys.stderr)
    return Image.fromarray(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--img", required=True)
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--title-short")
    ap.add_argument("--width", type=int, default=4096)
    ap.add_argument("--gcp", action="append", required=True,
                    help="px,py,lng,lat (可多次)")
    a = ap.parse_args()

    meta_path = os.path.join(MAPS, "meta.json")
    meta = json.load(open(meta_path))
    if any(m["year"] == a.year for m in meta):
        sys.exit(f"meta.json 已有 {a.year} 年条目, 换个年份或先手动移除")

    gcps = []
    for g in a.gcp:
        px, py, lng, lat = map(float, g.split(","))
        gcps.append(dict(px=px, py=py, lng=lng, lat=lat))
    if len(gcps) < 3:
        sys.exit("至少需要 3 个控制点")

    img = Image.open(a.img)
    out = warp(img, gcps, a.width)
    fname = f"{a.year}.png"
    out.save(os.path.join(MAPS, fname))

    meta.append({"year": a.year, "file": fname, "title": a.title,
                 "title_short": a.title_short or f"{a.year} · 用户配准图",
                 "attribution": "用户上传扫描图，示意配准"})
    meta.sort(key=lambda m: m["year"])
    json.dump(meta, open(meta_path, "w"), ensure_ascii=False, indent=2)

    print(f"[ok] maps/{fname} + meta.json 追加 {a.year}")
    print(f"下一步: python3 scripts/make_tiles.py {a.year} && python3 scripts/png2webp.py --clean")


if __name__ == "__main__":
    main()
