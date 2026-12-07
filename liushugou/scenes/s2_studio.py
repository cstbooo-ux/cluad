"""
段2 演播室：男主持人（GPT 生成的 6 帧 GIF），按配音音量切换嘴型 + 眼部遮挡条 + 人名条。

python3 scenes/s2_studio.py                     # 没有配音：用模拟的说话节奏出预览
python3 scenes/s2_studio.py assets/audio/s2_主持人.wav   # 有配音：按配音对口型
输出：out/s2_studio.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PIL import Image, ImageDraw, ImageSequence
from tools.common import *
from tools.vhs import VHS
from tools import audio as A
from tools import eyebar

OUT_SIZE = (960, 720)
vhs = VHS(seed=13, out_size=OUT_SIZE, noise=0.75, jitter=0.7)

HOST_NAME = "何平"
GIF = os.path.join(ASSETS, "img", "host.gif")
CROP = (0, 45, 507, 425)          # 裁成 4:3 中近景
EYE_C = (255.5, 148.0)            # GIF 坐标里两眼中心
EYE_W, EYE_H, EYE_ANG = 88, 21, 4.9
# 嘴型按张开程度分组（GIF 帧号）
REST, SMALL, MID, BIG = [5], [4, 0], [2], [1, 3]


def load_frames():
    im = Image.open(GIF)
    out = []
    for f in ImageSequence.Iterator(im):
        f = f.convert("RGB").crop(CROP).resize((SRC_W, SRC_H), Image.LANCZOS)
        out.append(np.asarray(f))
    return out


def eye_out():
    sx = SRC_W / (CROP[2] - CROP[0])
    sy = SRC_H / (CROP[3] - CROP[1])
    ox, oy = OUT_SIZE[0] / SRC_W, OUT_SIZE[1] / SRC_H
    cx = (EYE_C[0] - CROP[0]) * sx * ox
    cy = (EYE_C[1] - CROP[1]) * sy * oy
    return cx, cy, EYE_W * sx * ox, EYE_H * sy * oy


def envelope(x, n_frames):
    """每个视频帧的音量（0~1）"""
    hop = A.SR // FPS
    e = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(n_frames)])
    e = e / (np.percentile(e, 95) + 1e-9)
    return np.clip(e, 0, 1.2)


def fake_speech(dur, seed=1):
    """没有配音时的假说话节奏：约每秒 4.5 个音节，句间停顿"""
    rng = np.random.default_rng(seed)
    n = int(dur * FPS)
    e = np.zeros(n)
    t = 0.6
    while t < dur - 0.5:
        phrase = rng.uniform(1.4, 3.2)
        end = min(dur - 0.4, t + phrase)
        while t < end:
            i = int(t * FPS)
            L = int(rng.integers(2, 5))
            e[i:i + L] = rng.uniform(0.25, 1.0)
            t += rng.uniform(0.17, 0.27)
        t += rng.uniform(0.4, 0.9)
    return e


def lower_third(img, alpha):
    if alpha <= 0:
        return img
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    x0, y0, x1, y1 = 70, 452, 400, 508
    for x in range(x0, x1):
        k = (x - x0) / (x1 - x0)
        d.line([(x, y0), (x, y1)], fill=(int(10 + 20 * k), int(70 - 40 * k), int(170 - 90 * k), int(225 * alpha)))
    d.rectangle([x0, y0 - 4, x1, y0 - 1], fill=(240, 200, 60, int(255 * alpha)))
    f = font("sans", 32, 700)
    d.text((x0 + 22, (y0 + y1) / 2), "主持人", font=font("sans", 26, 500), fill=(230, 230, 230, int(255 * alpha)), anchor="lm")
    d.text((x0 + 120, (y0 + y1) / 2), HOST_NAME, font=f, fill=(255, 255, 255, int(255 * alpha)), anchor="lm")
    out = img.convert("RGBA")
    out.alpha_composite(ov)
    return out.convert("RGB")


def pick_frames(env, seed=3):
    rng = np.random.default_rng(seed)
    seq, cur = [], REST[0]
    for i, e in enumerate(env):
        if i % 2 == 0:  # 每两帧换一次嘴型（约12次/秒）
            if e < 0.1:
                cur = REST[0]
            else:
                grp = SMALL if e < 0.35 else (MID if e < 0.6 else BIG)
                choices = [g for g in grp if g != cur] or grp
                cur = int(rng.choice(choices))
        seq.append(cur)
    return seq


def main(vo_path=None, out_name="s2_studio.mp4", eye_offset=(0, 0)):
    frames = load_frames()
    if vo_path:
        vo = A.load(vo_path)
        lead_in, tail = 0.8, 1.2
        dur = lead_in + len(vo) / A.SR + tail
        n = int(dur * FPS)
        env = np.zeros(n)
        e = envelope(vo, int(len(vo) / A.SR * FPS))
        env[int(lead_in * FPS):int(lead_in * FPS) + len(e)] = e
        aud = A.place(A.silence(dur), vo, lead_in)
    else:
        dur = 10.0
        n = int(dur * FPS)
        env = fake_speech(dur)
        aud = A.silence(dur)
    seq = pick_frames(env)
    ecx, ecy, ew, eh = eye_out()

    path = os.path.join(OUT, out_name)
    enc = Encoder(path, OUT_SIZE)
    for i in range(n):
        t = i / FPS
        src = Image.fromarray(frames[seq[i]])
        a = min(1, max(0, (t - 1.2) / 0.3)) * min(1, max(0, (6.5 - t) / 0.3))
        src = np.asarray(lower_third(src, a))
        out = vhs.process(src, i)
        out = eyebar.draw(out, ecx, ecy, ew, eh, EYE_ANG, offset=eye_offset)
        enc.write(out)
    wav = os.path.join(BUILD, out_name.replace(".mp4", ".wav"))
    A.save(wav, A.tv(aud, seed=13))
    enc.close(wav)
    print("wrote", path, f"{dur:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
