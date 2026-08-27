#!/usr/bin/env python3
"""清除历史地图源图边缘的装订/书脊黑框。
原理: 近黑且不透明的像素构成掩膜 -> 降采样后做连通域标记 ->
   只删除"触及图像边界"的黑块(地图内部墨迹不触边不会被误伤) ->
   掩膜放大回原分辨率并膨胀数像素盖住抗锯齿灰边 -> 置 alpha=0。
用法: python3 scripts/clean_map_frames.py [年份...]  缺省处理 meta.json 里全部年代。
依赖: numpy + PIL。"""
import json, sys
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DARK = 45        # max(R,G,B) < DARK 视为近黑(残框实测灰度多在26~45区间)
OPAQUE = 140     # alpha > OPAQUE 视为不透明
SCALE = 16       # 连通域标记时的降采样倍率
DILATE_PX = 8    # 全分辨率下膨胀半径

def clean(year):
    p = ROOT / "maps" / f"shanghai-{year}.png"
    img = Image.open(p).convert("RGBA")
    arr = np.asarray(img)
    H, W = arr.shape[:2]
    rgbmax = arr[..., :3].max(axis=2)
    mask_full = (rgbmax < DARK) & (arr[..., 3] > OPAQUE)

    ds = np.asarray(Image.fromarray(mask_full.astype(np.uint8) * 255, "L")
                    .resize((W // SCALE, H // SCALE), Image.BILINEAR)) > 24
    h, w = ds.shape
    # 边缘邻域判定 + 外侧邻空判定双通道:
    # A. 贴边: 距图幅边界 K 格以内(容忍帧与边缘间的细窄非黑隔离带)
    # B. 悬挂: 组件外扩一圈中落在低alpha"空地"上的比例高 => 是悬挂在内容边界外的残留框/楔,
    #    不要求触边(修复被投影弯折进画面内部的三角楔)。地图内部墨迹四周是纸面, 此占比≈0。
    K = 6        # ×SCALE ≈ 全分辨率96px 贴边邻域
    a_ds = np.asarray(Image.fromarray(arr[..., 3]).resize((w, h))) < 60   # 空地格
    yy, xx = np.mgrid[0:h, 0:w]
    near_edge = (np.minimum(yy, h-1-yy) < K) | (np.minimum(xx, w-1-xx) < K)
    MIN_CELLS = max(50, int(w*h*0.0005))
    lab = np.zeros((h, w), dtype=np.int32); nxt = 0
    border_ids = set(); tag_why = {}
    for sy in range(h):
        for sx in range(w):
            if not ds[sy, sx] or lab[sy, sx]:
                continue
            nxt += 1
            q = deque([(sy, sx)]); lab[sy, sx] = nxt
            cells = [(sy, sx)]
            while q:
                y_, x_ = q.popleft()
                for dy, dx in ((1,0),(-1,0),(0,1),(0,-1)):
                    ny, nx_ = y_+dy, x_+dx
                    if 0 <= ny < h and 0 <= nx_ < w and ds[ny, nx_] and not lab[ny, nx_]:
                        lab[ny, nx_] = nxt; q.append((ny, nx_)); cells.append((ny, nx_))
            if len(cells) < MIN_CELLS:
                continue
            if any(near_edge[c] for c in cells[:: max(1,len(cells)//400)]):
                border_ids.add(nxt); tag_why[nxt] = "贴边"
                continue
            # 外侧邻空判定(向量化): 组件的真实边界环=与组件4邻接的非组件格;
            # 厚板的"邻空"是边界面现象, 不能按组件体抽样(会被内部格子稀释成 <1%)。
            comp_mask = lab == nxt   # 此刻 lab 中本组件已完整写入
            nb = np.zeros_like(comp_mask)
            nb[1:, :] |= comp_mask[:-1, :]; nb[:-1, :] |= comp_mask[1:, :]
            nb[:, 1:] |= comp_mask[:, :-1]; nb[:, :-1] |= comp_mask[:, 1:]
            ring = nb & ~comp_mask & (lab == 0)
            tot = int(ring.sum())
            if tot >= 12:
                hits = int((ring & a_ds).sum())
                ratio = hits / tot
                if ratio >= 0.16:
                    border_ids.add(nxt); tag_why[nxt] = f"邻空{ratio:.0%}"
    kill_ds = np.isin(lab, list(border_ids)) if border_ids else np.zeros_like(ds)
    for i in border_ids:
        print(f"      → 删组件#{i} ({tag_why.get(i)})")
    kill = np.asarray(Image.fromarray(kill_ds.astype(np.uint8) * 255, "L")
                      .resize((W, H), Image.NEAREST)) > 24
    for _ in range(DILATE_PX // 2 * 2):          # 简易膨胀(覆盖抗锯齿过渡带)
        kill = kill | np.roll(kill, 1, 0) | np.roll(kill, -1, 0) \
                    | np.roll(kill, 1, 1) | np.roll(kill, -1, 1)
    before = int(mask_full.sum())
    arr = arr.copy()
    arr[..., 3][kill] = 0
    Image.fromarray(arr).save(p)
    print(f"[{year}] {W}x{H} 清除{kill.sum()/1e6:.1f}Mpx"
          f"(黑区{before/1e6:.1f}Mpx, 触边连通域{len(border_ids)}个)")

def main():
    years = sys.argv[1:]
    if not years:
        years = [str(m["year"]) for m in
                 json.loads((ROOT/"maps"/"meta.json").read_text())]
    for y in years:
        clean(int(y))

if __name__ == "__main__":
    main()
