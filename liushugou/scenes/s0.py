"""
段0：录像机蓝屏 -> 雪花 -> 彩条+1kHz -> 黑 -> 上传者字幕卡
输出：out/s0.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PIL import Image, ImageDraw
from tools.common import *
from tools.vhs import VHS, snow
from tools import audio as A

OUT_SIZE = (960, 720)
vhs = VHS(seed=3, out_size=OUT_SIZE)
vcr = VHS(seed=4, out_size=OUT_SIZE, noise=0.12, jitter=0.08, head_switch=False)


def blue_screen(show_play=True, counter=None):
    img = Image.new("RGB", (SRC_W, SRC_H), (18, 30, 196))
    if show_play:
        pixel_text(img, (56, 44), "PLAY ▶", scale=3)
    if counter:
        pixel_text(img, (SRC_W - 56 - 8 * 3 * len(counter), SRC_H - 80), counter, scale=3)
    return to_np(img)


def ebu_bars(s="回音县电视台"):
    cols = [(191, 191, 191), (191, 191, 0), (0, 191, 191), (0, 191, 0),
            (191, 0, 191), (191, 0, 0), (0, 0, 191), (0, 0, 0)]
    img = Image.new("RGB", (SRC_W, SRC_H))
    d = ImageDraw.Draw(img)
    bw = SRC_W / 8
    for i, c in enumerate(cols):
        d.rectangle([round(i * bw), 0, round((i + 1) * bw), SRC_H], fill=c)
    # 台标框
    f = font("sans", 40, 700)
    w, h, _ = text_size(d, s, f)
    bx0, by0 = (SRC_W - w) / 2 - 26, 150
    d.rectangle([bx0, by0, bx0 + w + 52, by0 + h + 40], fill=(0, 0, 0))
    draw_text(img, (SRC_W / 2, by0 + 20 + h / 2), s, f, anchor="mm")
    return to_np(img)


CARD_LINES = [
    "2019年冬天，我在四川一个县城的旧货市场，\n买下了一纸箱旧录像带。",
    "其中七盘的标签上，\n写着同一个地名：柳树沟。",
    "还有一盘没贴标签，\n是有人在家里从电视上录下来的。\n就是刚才那一段。",
    "我把它们全部转录了下来。",
    "为保护当事人隐私，\n已对画面中人物的眼部进行遮挡处理。",
]


def card_frame(text, alpha):
    img = Image.new("RGB", OUT_SIZE, (0, 0, 0))
    if alpha > 0:
        f = font("sans", 31, 300)
        c = int(225 * alpha)
        ImageDraw.Draw(img).multiline_text((OUT_SIZE[0] / 2, OUT_SIZE[1] / 2), text, font=f,
                                           fill=(c, c, c), anchor="mm", align="center", spacing=18)
    return np.asarray(img)


def main():
    path = os.path.join(OUT, "s0.mp4")
    enc = Encoder(path, OUT_SIZE)
    aud = A.silence(0)
    t = 0.0
    fi = 0

    def sec(n):
        return int(round(n * FPS))

    # A. 黑场 1s
    for _ in range(sec(1.0)):
        enc.write(np.zeros((OUT_SIZE[1], OUT_SIZE[0], 3), np.uint8)); fi += 1
    t += 1.0

    # B. 录像机蓝屏 + PLAY
    n = sec(2.6)
    for i in range(n):
        enc.write(vcr.process(blue_screen(show_play=i < sec(2.0)), fi)); fi += 1
    hum = A.lp(A.white(int(2.6 * A.SR), 5), 120) * 0.02
    aud = A.place(aud, hum, t); t += 2.6

    # C. 雪花过渡
    n = sec(0.7)
    for i in range(n):
        enc.write(snow(fi, OUT_SIZE, seed=1)); fi += 1
    hiss = A.hp(A.white(int(0.7 * A.SR), 9), 300) * 0.22
    aud = A.place(aud, A.fade(hiss, 0.01, 0.03), t); t += 0.7

    # D. 彩条 + 1kHz
    bars = ebu_bars()
    dur = 6.0
    n = sec(dur)
    for i in range(n):
        tr = max(0.0, 0.9 - i / 14) if i < 14 else 0.0
        enc.write(vhs.process(bars, fi, tracking=tr)); fi += 1
    tn = A.tone(1000, dur, 0.32)
    tn = A.tape(tn, hiss=0.006, seed=2)
    aud = A.place(aud, A.fade(tn, 0.002, 0.002), t); t += dur

    # E. 硬切黑场
    for _ in range(sec(0.9)):
        enc.write(np.zeros((OUT_SIZE[1], OUT_SIZE[0], 3), np.uint8)); fi += 1
    t += 0.9

    # F. 上传者字幕卡（现代、干净，不做旧）
    for k, line in enumerate(CARD_LINES):
        hold = 4.2 if k < len(CARD_LINES) - 1 else 5.0
        fin, fout = 0.7, 0.7
        total = fin + hold + fout
        n = sec(total)
        for i in range(n):
            tt = i / FPS
            a = min(1, tt / fin) if tt < fin else (1 if tt < fin + hold else max(0, (total - tt) / fout))
            enc.write(card_frame(line, a)); fi += 1
        for _ in range(sec(0.35)):
            enc.write(np.zeros((OUT_SIZE[1], OUT_SIZE[0], 3), np.uint8)); fi += 1
        t += total + 0.35

    # 末尾留 0.5s 黑
    for _ in range(sec(0.5)):
        enc.write(np.zeros((OUT_SIZE[1], OUT_SIZE[0], 3), np.uint8)); fi += 1
    t += 0.5

    aud = A.place(aud, A.silence(0.01), t)
    wav = os.path.join(BUILD, "s0.wav")
    A.save(wav, aud)
    enc.close(wav)
    print("wrote", path, fi, "frames", f"{fi / FPS:.1f}s")


if __name__ == "__main__":
    main()
