"""
段2（开头部分）：录像带②标签 -> 蓝屏 -> 节目信息板 -> 黑场 -> 《乡土奇闻》三维片头
演播室部分等主持人图片和录音到了再接。
需要先渲染：node tools/render3d.js scenes/title/index.html build/title_frames 300
输出：out/s2_title.mp4
"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PIL import Image, ImageDraw
from tools.common import *
from tools.vhs import VHS, snow
from tools import audio as A

OUT_SIZE = (960, 720)
# 送审带是一代拷贝，比摄像机素材干净一点
vhs = VHS(seed=11, out_size=OUT_SIZE, noise=0.75, jitter=0.7)


def slate():
    img = Image.new("RGB", (SRC_W, SRC_H), (10, 22, 92))
    d = ImageDraw.Draw(img)
    f_head = font("sans", 44, 700)
    f = font("sans", 34, 500)
    draw_text(img, (SRC_W / 2, 92), "回音县电视台", f_head, anchor="mm", spacing=10)
    d.line([(96, 140), (SRC_W - 96, 140)], fill=(230, 230, 230), width=3)
    rows = [("节目名称", "乡土奇闻"), ("期　　数", "第37期"), ("节目长度", "12′40″"),
            ("录制日期", "1994年9月2日"), ("审　　核", "")]
    y = 186
    for k, v in rows:
        draw_text(img, (130, y), k, f, anchor="lm")
        draw_text(img, (330, y), v, f, anchor="lm")
        if not v:
            d.line([(330, y + 18), (560, y + 18)], fill=(200, 200, 200), width=2)
        y += 62
    d.line([(96, y - 10), (SRC_W - 96, y - 10)], fill=(230, 230, 230), width=3)
    draw_text(img, (SRC_W - 110, y + 36), "送审带", font("sans", 28, 400), fill=(255, 220, 120), anchor="rm")
    return to_np(img)


def main():
    from tools.seg import Seg
    sg = Seg("s2_title")
    sg.tape_start("T2")           # 录像带②标签照片 -> 蓝屏 PLAY
    sg.snow(0.5, seed=2)

    # 信息板 4.5s（开头几帧跟踪不稳）
    sl = slate()
    sg.sound(A.tape(A.silence(5.5), hiss=0.006, seed=1))
    for i in range(sg.n(4.5)):
        tr = max(0.0, 0.8 - i / 10) if i < 10 else 0.0
        sg.put(vhs.process(sl, sg.fi, tracking=tr))
    # 黑场 1s（带底噪的黑，不是数字黑）
    black = np.zeros((SRC_H, SRC_W, 3), np.uint8)
    for i in range(sg.n(1.0)):
        sg.put(vhs.process(black, sg.fi))

    # 片头
    frames = sorted(glob.glob(os.path.join(BUILD, "title_frames", "f*.png")))
    sg.sound(A.load(os.path.join(BUILD, "jingle.wav")))
    for p in frames:
        src = np.asarray(Image.open(p).convert("RGB"))
        sg.put(vhs.process(src, sg.fi))
    sg.close()


if __name__ == "__main__":
    main()
