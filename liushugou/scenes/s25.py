"""
段2.5：电脑动画模拟（三维画面 + 字幕 + 音效），主持人画外音到了再混进来。
需要先渲染：node tools/render3d.js scenes/sim/index.html build/sim_frames 975
输出：out/s25.mp4
"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PIL import Image, ImageDraw
from tools.common import *
from tools.vhs import VHS
from tools import audio as A
from tools.jingle import pad, bell, mf

OUT_SIZE = (960, 720)
vhs = VHS(seed=12, out_size=OUT_SIZE, noise=0.75, jitter=0.7)

# 和 scenes/sim/index.html 里的 T 保持一致
T = dict(markers0=6.0, markerGap=0.75, pushIn=13.0, cutB=17.0, walkEnd=26.0, rustle=24.5,
         turn0=26.0, turn1=28.0, rise0=28.0, rise1=31.5, tilt0=33.5, tilt1=35.5, closer=37.0, end=38.6)


def overlay(src, t):
    img = Image.fromarray(src)
    f = font("sans", 30, 700)
    # 左上角常驻"电脑模拟"
    draw_text(img, (34, 30), "电脑模拟", f, fill=(255, 255, 255), stroke=3, stroke_fill=(0, 0, 0))
    if t < T["cutB"]:
        # 指北针
        d = ImageDraw.Draw(img)
        cx, cy = SRC_W - 62, 70
        d.polygon([(cx, cy - 30), (cx - 12, cy + 8), (cx, cy), (cx + 12, cy + 8)], fill=(255, 255, 255), outline=(0, 0, 0))
        draw_text(img, (cx, cy + 28), "北", font("sans", 24, 700), anchor="mm", stroke=3)
        if 0.8 < t < 5.5:
            draw_text(img, (SRC_W / 2, SRC_H - 52), "柳树沟村地形示意图", font("sans", 32, 700),
                      anchor="mm", stroke=3)
        if T["markers0"] < t < T["pushIn"] + 1.5:
            draw_text(img, (SRC_W / 2, SRC_H - 52), "红点为村民报告的事发地点", font("sans", 30, 700),
                      fill=(255, 235, 90), anchor="mm", stroke=3)
    else:
        if T["cutB"] + 0.5 < t < T["cutB"] + 5.0:
            draw_text(img, (SRC_W / 2, SRC_H - 52), "情景再现　仅供参考", font("sans", 30, 700),
                      anchor="mm", stroke=3)
    return np.asarray(img)


# ---------------- 音效 ----------------
SR = A.SR


def frog_croak(seed, pitch=650, pulses=5):
    rng = np.random.default_rng(seed)
    out = np.zeros(int(0.03 * SR * pulses + 0.1 * SR), np.float32)
    for k in range(pulses):
        n = int(0.022 * SR)
        t = np.arange(n) / SR
        f = pitch * rng.uniform(0.95, 1.05)
        p = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t) + 0.3 * rng.normal(0, 1, n)) * np.exp(-t * 90)
        i = int(k * 0.028 * SR)
        out[i:i + n] += p
    return A.bp(out, 300, 2500) * 0.5


def frogs(dur, seed=0, density=7.0):
    rng = np.random.default_rng(seed)
    y = A.silence(dur)
    n = int(dur * density)
    for k in range(n):
        at = rng.uniform(0, dur - 0.3)
        dist = rng.uniform(0.15, 1.0)
        c = frog_croak(seed * 100 + k, pitch=rng.uniform(450, 900), pulses=int(rng.integers(3, 8)))
        c = A.lp(c, 1200 + 3000 * dist)
        y = A.place(y, c, at, dist * 0.5)
    return y[: int(dur * SR)]


def crickets(dur, seed=0):
    rng = np.random.default_rng(seed)
    y = A.silence(dur)
    for c in range(3):
        f = rng.uniform(4200, 5200)
        per = rng.uniform(0.45, 0.7)
        at = rng.uniform(0, per)
        while at < dur - 0.2:
            for k in range(3):
                n = int(0.018 * SR)
                t = np.arange(n) / SR
                ch = np.sin(2 * np.pi * f * t) * np.sin(np.pi * t / t[-1])
                y = A.place(y, ch.astype(np.float32), at + k * 0.03, 0.05)
            at += per * rng.uniform(0.9, 1.1)
    return y[: int(dur * SR)]


def footstep(seed):
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    x = A.white(n, seed) * np.exp(-t * 35)
    thud = A.lp(x, 500) * 1.2 + A.bp(x, 1500, 5000) * 0.25
    return thud.astype(np.float32) * 0.6


def rustle(dur, seed=0, amp=0.25):
    n = int(dur * SR)
    x = A.bp(A.white(n, seed), 1200, 7000)
    rng = np.random.default_rng(seed)
    grains = np.repeat(rng.random(int(dur * 60)) ** 3, int(SR / 60) + 1)[:n]
    env = np.sin(np.pi * np.arange(n) / n)
    return (x * grains * env * amp).astype(np.float32)


def drip(seed):
    rng = np.random.default_rng(seed)
    n = int(0.06 * SR)
    t = np.arange(n) / SR
    f0 = rng.uniform(700, 1100)
    ph = 2 * np.pi * np.cumsum(f0 * (1 + 2.5 * t / t[-1])) / SR
    return (np.sin(ph) * np.exp(-t * 70) * 0.25).astype(np.float32)


def slosh(dur, seed=0):
    n = int(dur * SR)
    x = A.lp(A.white(n, seed), 900) + A.bp(A.white(n, seed + 1), 1500, 4000) * 0.3
    env = np.sin(np.pi * np.arange(n) / n) ** 0.7
    return (x * env * 0.35).astype(np.float32)


def blip():
    t = A.t_axis(0.09)
    return A.fade((np.sign(np.sin(2 * np.pi * 1320 * t)) * 0.12).astype(np.float32), 0.002, 0.03)


def build_audio(total):
    y = A.silence(total)
    # A 段：神秘的合成器铺底 + 落点"嘀"声
    y = A.place(y, pad([45, 52, 57, 59, 64], 8.8, 0.10), 0.0)
    y = A.place(y, pad([41, 48, 53, 56, 60], 8.8, 0.10), 8.4)
    y = A.place(y, bell(mf(69), 2.0, 0.08), 0.3)
    for i in range(9):
        y = A.place(y, blip(), T["markers0"] + i * T["markerGap"] + 0.45)
    # 段间切换：A 段音乐在 cutB 处收掉
    y[int(T["cutB"] * SR):] *= 0
    # B 段：夜里的田
    cb = T["cutB"]
    amb_dur = T["rustle"] - cb
    fr = frogs(amb_dur + 0.5, seed=3) * 0.9
    fr[-int(0.5 * SR):] *= 0          # 蛙声在响动前一刻戛然而止
    y = A.place(y, fr, cb)
    y = A.place(y, crickets(amb_dur, seed=4), cb)
    # 远处的风
    wind = A.lp(A.pink(int((T["end"] - cb) * SR), 5), 400) * 0.05
    y = A.place(y, wind, cb)
    # 脚步
    t = cb + 0.3
    k = 0
    while t < T["walkEnd"]:
        y = A.place(y, footstep(100 + k), t, 0.9 if k % 2 else 0.75)
        t += 0.56
        k += 1
    # 稻田里的响动
    y = A.place(y, rustle(1.3, 7, 0.22), T["rustle"])
    # 站起来：水声 + 拨开稻子
    y = A.place(y, slosh(T["rise1"] - T["rise0"], 8), T["rise0"])
    y = A.place(y, rustle(T["rise1"] - T["rise0"], 9, 0.15), T["rise0"])
    rng = np.random.default_rng(11)
    t = T["rise0"] + 0.5
    while t < T["rise1"] + 2.5:
        y = A.place(y, drip(int(t * 100)), t, rng.uniform(0.4, 1.0))
        t += rng.uniform(0.08, 0.35) * (1 + (t - T["rise0"]) * 0.4)
    # 低频压迫感，直到硬切
    d0, d1 = T["rise1"], T["closer"]
    tt = A.t_axis(d1 - d0)
    drone = (0.5 * np.sin(2 * np.pi * 41 * tt) + 0.25 * np.sin(2 * np.pi * 82.4 * tt)
             + 0.04 * np.sin(2 * np.pi * 440 * tt) + 0.04 * np.sin(2 * np.pi * 446.5 * tt))
    drone *= (tt / tt[-1]) ** 1.5 * 0.35
    y = A.place(y, drone.astype(np.float32), d0)
    # 硬切之后：只剩底噪
    y[int(T["closer"] * SR):] *= 0
    y = y[: int(total * SR)]
    return A.tv(A.normalize(y, 0.8), seed=9)


def main():
    frames = sorted(glob.glob(os.path.join(BUILD, "sim_frames", "f*.png")))
    path = os.path.join(OUT, "s25.mp4")
    enc = Encoder(path, OUT_SIZE)
    for fi, p in enumerate(frames):
        t = fi / FPS
        src = np.asarray(Image.open(p).convert("RGB"))
        if t < T["end"]:
            src = overlay(src, t)
        tr = 0.0
        if abs(t - T["cutB"]) < 0.16:   # 切换处带一点跟踪噪声
            tr = 0.5
        enc.write(vhs.process(src, fi, tracking=tr))
    total = len(frames) / FPS
    wav = os.path.join(BUILD, "s25.wav")
    A.save(wav, build_audio(total))
    enc.close(wav)
    print("wrote", path, f"{total:.1f}s")


if __name__ == "__main__":
    main()
