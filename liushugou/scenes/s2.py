"""
段2（开头部分）：节目信息板 -> 黑场 -> 《乡土奇闻》三维片头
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
    path = os.path.join(OUT, "s2_title.mp4")
    enc = Encoder(path, OUT_SIZE)
    aud = A.silence(0)
    t, fi = 0.0, 0
    sec = lambda n: int(round(n * FPS))

    # 雪花进
    for i in range(sec(0.5)):
        enc.write(snow(fi, OUT_SIZE, seed=2)); fi += 1
    aud = A.place(aud, A.fade(A.hp(A.white(int(0.5 * A.SR), 3), 300) * 0.2, 0.01, 0.02), t); t += 0.5

    # 信息板 4.5s（开头几帧跟踪不稳）
    sl = slate()
    for i in range(sec(4.5)):
        tr = max(0.0, 0.8 - i / 10) if i < 10 else 0.0
        enc.write(vhs.process(sl, fi, tracking=tr)); fi += 1
    aud = A.place(aud, A.tape(A.silence(4.5), hiss=0.006, seed=1), t); t += 4.5

    # 黑场 1s（带底噪的黑，不是数字黑）
    black = np.zeros((SRC_H, SRC_W, 3), np.uint8)
    for i in range(sec(1.0)):
        enc.write(vhs.process(black, fi)); fi += 1
    aud = A.place(aud, A.tape(A.silence(1.0), hiss=0.006, seed=2), t); t += 1.0

    # 片头
    frames = sorted(glob.glob(os.path.join(BUILD, "title_frames", "f*.png")))
    for p in frames:
        src = np.asarray(Image.open(p).convert("RGB"))
        enc.write(vhs.process(src, fi)); fi += 1
    aud = A.place(aud, A.load(os.path.join(BUILD, "jingle.wav")), t); t += len(frames) / FPS

    aud = A.place(aud, A.silence(0.01), t)
    wav = os.path.join(BUILD, "s2_title.wav")
    A.save(wav, aud)
    enc.close(wav)
    print("wrote", path, f"{fi / FPS:.1f}s")


if __name__ == "__main__":
    main()
