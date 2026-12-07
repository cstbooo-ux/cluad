"""
段1：录像带①标签（上传者手机照片）-> 录像机蓝屏 -> 1994.8.16 摄像机空镜 + 村广播
两张 GPT 图拆成 6 个镜头（推拉摇 + 手持晃动），镜头之间是摄像机停机再开机的跳帧。

python3 scenes/s1.py                                  # 没有广播配音：只有环境声
python3 scenes/s1.py assets/audio/s1_广播.wav          # 有配音：镜头长度自动按配音拉伸
输出：out/s1.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import cv2
from PIL import Image
from tools.common import *
from tools.vhs import VHS, snow
from tools import audio as A

OUT_SIZE = (960, 720)
cam = VHS(seed=21, out_size=OUT_SIZE, noise=0.9, jitter=0.9)
vcr = VHS(seed=22, out_size=OUT_SIZE, noise=0.12, jitter=0.08, head_switch=False)

IMG = os.path.join(ASSETS, "img")
VILLAGE = np.asarray(Image.open(os.path.join(IMG, "s1_村子全景.png")).convert("RGB"))[:930]  # 裁掉 GPT 自带的日期
POLE = np.asarray(Image.open(os.path.join(IMG, "s1_喇叭.png")).convert("RGB"))
LABEL = np.asarray(Image.open(os.path.join(IMG, "tape1_标签.png")).convert("RGB"))
OSD_DATE = "1994  8.16"

# (图, 基准时长, 起始框(cx,cy,w), 结束框, 对焦拉风箱)
SHOTS = [
    (VILLAGE, 8.0, (760, 462, 1220), (800, 462, 1180), False),   # 村子全景，慢摇
    (POLE, 6.0, (724, 543, 1400), (724, 540, 1370), False),      # 电线杆全景
    (POLE, 9.0, (724, 543, 1400), (560, 350, 600), True),        # 推到喇叭
    (VILLAGE, 7.0, (880, 470, 620), (900, 455, 560), True),      # 冒烟的那户人家
    (VILLAGE, 8.0, (820, 700, 600), (660, 700, 600), False),     # 水田、田坎
    (POLE, 8.0, (650, 380, 800), (900, 760, 800), False),        # 从喇叭摇下到房子
]


def smooth_noise(n, seed, scale):
    rng = np.random.default_rng(seed)
    k = max(2, n // 12 + 2)
    pts = rng.normal(0, 1, k)
    return np.interp(np.linspace(0, k - 1, n), np.arange(k), pts) * scale


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def render_shot(img, n, r0, r1, seed):
    """生成 n 帧 768x576 的手持摄像机画面"""
    sx = smooth_noise(n, seed, 1.0) + smooth_noise(n, seed + 1, 0.35)
    sy = smooth_noise(n, seed + 2, 1.0) + smooth_noise(n, seed + 3, 0.35)
    rot = smooth_noise(n, seed + 4, 0.35)
    for i in range(n):
        k = ease(i / max(1, n - 1))
        cx = r0[0] + (r1[0] - r0[0]) * k
        cy = r0[1] + (r1[1] - r0[1]) * k
        w = np.exp(np.log(r0[2]) + (np.log(r1[2]) - np.log(r0[2])) * k)
        cx += sx[i] * w * 0.006
        cy += sy[i] * w * 0.006
        s = SRC_W / w
        M = cv2.getRotationMatrix2D((cx, cy), rot[i], s)
        M[0, 2] += SRC_W / 2 - cx
        M[1, 2] += SRC_H / 2 - cy
        yield cv2.warpAffine(img, M, (SRC_W, SRC_H), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REFLECT)


def osd(src):
    im = Image.fromarray(src)
    pixel_text(im, (64, 488), OSD_DATE, scale=3)
    return np.asarray(im)


# ---------------- 环境声 ----------------
def cicadas(dur, seed=0):
    n = int(dur * A.SR)
    t = np.arange(n) / A.SR
    x = A.bp(A.white(n, seed), 4200, 7500)
    am = 0.55 + 0.45 * np.sin(2 * np.pi * 140 * t)
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * t / 7.3 + seed) * np.sin(2 * np.pi * t / 3.1)
    return (x * am * swell * 0.06).astype(np.float32)


def birds(dur, seed=0):
    rng = np.random.default_rng(seed)
    y = A.silence(dur)
    at = rng.uniform(0.3, 1.5)
    while at < dur - 0.5:
        f0 = rng.uniform(2600, 4200)
        for k in range(int(rng.integers(2, 6))):
            n = int(0.07 * A.SR)
            tt = np.arange(n) / A.SR
            f = f0 * (1 + 0.35 * np.sin(np.pi * tt / tt[-1]))
            ch = np.sin(2 * np.pi * np.cumsum(f) / A.SR) * np.sin(np.pi * tt / tt[-1]) ** 2
            y = A.place(y, ch.astype(np.float32), at + k * 0.11, rng.uniform(0.03, 0.08))
        at += rng.uniform(1.0, 3.5)
    return y[: int(dur * A.SR)]


def wind(dur, seed=0):
    n = int(dur * A.SR)
    t = np.arange(n) / A.SR
    x = A.lp(A.pink(n, seed), 500)
    am = 0.5 + 0.5 * np.clip(np.sin(2 * np.pi * t / 5.7 + seed) + 0.3 * np.sin(2 * np.pi * t / 1.9), 0, None)
    return (x * am * 0.12).astype(np.float32)


def handling():
    n = int(0.15 * A.SR)
    t = np.arange(n) / A.SR
    return (A.lp(A.white(n, 5), 300) * np.exp(-t * 30) * 0.5).astype(np.float32)


def main(vo_path=None):
    sec = lambda s: int(round(s * FPS))
    base = sum(s[1] for s in SHOTS)
    vo = None
    VO_START = 1.2    # 第一个镜头开始后多久响起广播
    if vo_path:
        vo = A.loudspeaker(A.load(vo_path), seed=3, distance=1.3)
        need = VO_START + len(vo) / A.SR + 0.3
        stretch = need / base
    else:
        stretch = 1.0

    path = os.path.join(OUT, "s1.mp4")
    enc = Encoder(path, OUT_SIZE)
    aud = A.silence(0)
    t, fi = 0.0, 0

    # 1) 录像带标签照片（现代手机照片：干净、不做旧）慢推
    lab_dur = 4.5
    H, W = LABEL.shape[:2]
    for i in range(sec(lab_dur)):
        k = i / sec(lab_dur)
        z = 1.0 + 0.07 * k
        cw = 1255 / z
        ch = cw * 0.75
        cx, cy = 870, 500
        crop = LABEL[int(cy - ch / 2):int(cy + ch / 2), int(cx - cw / 2):int(cx + cw / 2)]
        fr = cv2.resize(crop, OUT_SIZE, interpolation=cv2.INTER_AREA)
        fade = min(1, i / 12) * min(1, (sec(lab_dur) - i) / 8)
        enc.write((fr * fade).astype(np.uint8)); fi += 1
    t += lab_dur
    for _ in range(sec(0.6)):
        enc.write(np.zeros((OUT_SIZE[1], OUT_SIZE[0], 3), np.uint8)); fi += 1
    t += 0.6

    # 2) 录像机蓝屏 PLAY
    blue = Image.new("RGB", (SRC_W, SRC_H), (18, 30, 196))
    pixel_text(blue, (56, 44), "PLAY ▶", scale=3)
    blue = np.asarray(blue)
    for i in range(sec(1.3)):
        enc.write(vcr.process(blue, fi)); fi += 1
    aud = A.place(aud, A.lp(A.white(int(1.3 * A.SR), 5), 120) * 0.02, t)
    t += 1.3

    # 3) 摄像机素材
    cam_t0 = t
    for k, (img, d, r0, r1, focus) in enumerate(SHOTS):
        n = sec(d * stretch)
        last = k == len(SHOTS) - 1
        for i, src in enumerate(render_shot(img, n, r0, r1, seed=100 + k * 10)):
            if focus and i < sec(0.9):  # 自动对焦拉风箱
                s = 6 * abs(np.sin(i / sec(0.9) * np.pi * 1.5)) * (1 - i / sec(0.9))
                if s > 0.3:
                    src = cv2.GaussianBlur(src, (0, 0), s)
            src = osd(src)
            tr = [0.95, 0.7, 0.4, 0.15][i] if i < 4 else 0.0   # 开机跳帧
            out = cam.process(src, fi, tracking=tr)
            if i == 0:
                out = (out * 0.5 + snow(fi, OUT_SIZE, seed=k) * 0.5).astype(np.uint8)
            enc.write(out); fi += 1
        aud = A.place(aud, handling(), t)
        t += n / FPS

    # 停机：雪花 -> 黑
    for i in range(sec(0.4)):
        enc.write(snow(fi, OUT_SIZE, seed=9)); fi += 1
    aud = A.place(aud, A.fade(A.hp(A.white(int(0.4 * A.SR), 7), 300) * 0.2, 0.005, 0.02), t)
    t += 0.4
    for _ in range(sec(0.8)):
        enc.write(np.zeros((OUT_SIZE[1], OUT_SIZE[0], 3), np.uint8)); fi += 1
    t += 0.8

    # 环境声（只在摄像机素材部分）
    cam_dur = t - 1.2 - cam_t0
    amb = wind(cam_dur, 1) + cicadas(cam_dur, 2) + birds(cam_dur, 3)
    if vo is not None:
        amb = A.place(amb, vo, VO_START, 0.9)
        amb = amb[: int(cam_dur * A.SR)]
    amb = A.tape(amb, hiss=0.007, seed=21)
    aud = A.place(aud, amb, cam_t0)
    aud = A.place(aud, A.silence(0.01), t)

    wav = os.path.join(BUILD, "s1.wav")
    A.save(wav, aud)
    enc.close(wav)
    print("wrote", path, f"{t:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
