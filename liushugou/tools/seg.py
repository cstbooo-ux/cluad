"""
段落拼装工具：把常用的东西（黑场、雪花、蓝屏、录像带标签、上传者字幕卡、镜头运动、遮挡条、对口型、字幕）收在一起。

    from tools.seg import Seg
    s = Seg("s3")
    s.label("T2")            # 录像带标签照片
    s.blue_play()
    ...
    s.close()
"""
import os
import numpy as np
import cv2
from PIL import Image, ImageDraw
from tools.common import *
from tools.vhs import VHS, snow as _snow
from tools import audio as A
from tools import assets as AS
from tools import eyebar

OUT_SIZE = (960, 720)
FAKE_OFF = (0.08, 0.45)   # 伪人遮挡条偏移：横向偏 8% 条宽，纵向偏 45% 条高（真图上眼睛上半露出来）


def vhs_cam(seed, night=False):
    """摄像机原始素材"""
    return VHS(seed=seed, out_size=OUT_SIZE, noise=1.35 if night else 0.9, jitter=0.9)


def vhs_tv(seed):
    """节目送审带（一代拷贝）"""
    return VHS(seed=seed, out_size=OUT_SIZE, noise=0.75, jitter=0.7)


def vhs_wedding(seed):
    """婚庆录像带（拷贝了好几代，颜色更艳更糊）"""
    return VHS(seed=seed, out_size=OUT_SIZE, noise=1.0, jitter=1.0, chroma=1.3, sat=1.0)


# ---------------- 文字 ----------------
def tv_sub(src, text, y=None, color=(255, 255, 255)):
    """90年代电视字幕：白色黑体加黑边，画在做旧之前"""
    im = Image.fromarray(src)
    draw_text(im, (SRC_W / 2, y or SRC_H - 46), text, font("sans", 30, 700), fill=color,
              anchor="mm", stroke=3, stroke_fill=(0, 0, 0))
    return np.asarray(im)


def up_sub(out, text, y=None, size=27):
    """上传者加的现代字幕：白色细字带柔和阴影，画在做旧之后"""
    im = Image.fromarray(out)
    w, h = im.size
    f = font("sans", size, 400)
    yy = y or h - 28                       # 压在摄像机屏显日期下面，不和它重叠
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((w / 2 + 1, yy + 2), text, font=f, fill=(0, 0, 0, 200), anchor="mm",
                            stroke_width=3, stroke_fill=(0, 0, 0, 120))
    im = im.convert("RGBA")
    im.alpha_composite(sh)
    ImageDraw.Draw(im).text((w / 2, yy), text, font=f, fill=(240, 240, 240, 255), anchor="mm")
    return np.asarray(im.convert("RGB"))


def osd(src, date, time=None):
    """摄像机屏显：左下日期，右下时间（点阵字，画在做旧之前）"""
    im = Image.fromarray(src)
    pixel_text(im, (64, 488), date, scale=3)
    if time:
        pixel_text(im, (SRC_W - 64 - 24 * len(time), 488), time, scale=3)
    return np.asarray(im)


# ---------------- 说话 ----------------
def est_dur(text):
    n = sum(1 for c in text if '一' <= c <= '鿿')
    pauses = sum(text.count(p) for p in "，。？！……")
    return max(1.0, n / 4.3 + pauses * 0.18)


def lay_lines(lines, start=0.0, gap=0.45):
    """lines: [(说话人, 台词)] -> [(t0, t1, 说话人, 台词)]，按估算时长排开"""
    out, t = [], start
    for ln in lines:
        spk, txt = ln[0], ln[1]
        if len(ln) > 2:          # 第三项：这句之前额外停顿多久
            t += ln[2]
        d = est_dur(txt)
        out.append((t, t + d, spk, txt))
        t += d + gap
    return out


def speech_env(intervals, n, seed=1):
    """在给定的时间段里生成假的说话音量（每秒约 4.5 个音节）"""
    rng = np.random.default_rng(seed)
    e = np.zeros(n)
    for (t0, t1) in intervals:
        t = t0
        while t < t1:
            i = int(t * FPS)
            e[i:i + int(rng.integers(2, 5))] = rng.uniform(0.3, 1.0)
            t += rng.uniform(0.17, 0.26)
    return e


def mouth_seq(env, order, seed=3):
    """按音量挑嘴型帧；order 是从闭到张排好的帧号"""
    rng = np.random.default_rng(seed)
    rest, small = order[0], order[1:3] or order[:1]
    mid, big = order[3:4] or small, order[4:] or order[-1:]
    seq, cur = [], rest
    for i, e in enumerate(env):
        if i % 2 == 0:
            if e < 0.1:
                cur = rest
            else:
                grp = small if e < 0.35 else (mid if e < 0.6 else big)
                ch = [g for g in grp if g != cur] or grp
                cur = int(rng.choice(ch))
        seq.append(cur)
    return seq


# ---------------- 镜头 ----------------
def _smooth_noise(n, seed, scale):
    rng = np.random.default_rng(seed)
    k = max(2, n // 12 + 2)
    pts = rng.normal(0, 1, k)
    return np.interp(np.linspace(0, k - 1, n), np.arange(k), pts) * scale


def _ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def fit_rect(cx, cy, w, W, H, margin=1.0, aspect=SRC_W / SRC_H):
    """把取景框（像素）收进图片里面：不比图大，不出边（宽图/窄图都不会露出镜像的边）"""
    w = min(w, W * margin, H * aspect * margin)
    h = w / aspect
    cx = float(np.clip(cx, w / 2, W - w / 2))
    cy = float(np.clip(cy, h / 2, H - h / 2))
    return cx, cy, w


def shot(imgs, n, r0, r1=None, seed=0, shake=1.0, seq=None, rects=None, fit=True):
    """
    imgs: 一张图或帧列表；r0/r1: 起止取景 (cx, cy, w)，归一化（w 是图宽的比例）
    seq: 每个输出帧用 imgs 里的哪一帧（也可以每帧直接给一张图：imgs 传帧列表，seq 传 range）
    rects: 每帧单独给取景（给了就不用 r0/r1）
    fit: 取景框自动收进图片里（默认开）
    逐帧返回 (768x576 源画面, 仿射矩阵 M)
    """
    if isinstance(imgs, np.ndarray):
        imgs = [imgs]
    r1 = r1 or r0
    H, W = imgs[0].shape[:2]
    sx = _smooth_noise(n, seed, 1.0) + _smooth_noise(n, seed + 1, 0.35)
    sy = _smooth_noise(n, seed + 2, 1.0) + _smooth_noise(n, seed + 3, 0.35)
    rot = _smooth_noise(n, seed + 4, 0.35) * shake
    for i in range(n):
        k = _ease(i / max(1, n - 1))
        a, b = (rects[i], rects[i]) if rects is not None else (r0, r1)
        cx = (a[0] + (b[0] - a[0]) * k) * W
        cy = (a[1] + (b[1] - a[1]) * k) * H
        w = np.exp(np.log(a[2] * W) + (np.log(b[2] * W) - np.log(a[2] * W)) * k)
        cx += sx[i] * w * 0.006 * shake
        cy += sy[i] * w * 0.006 * shake
        if fit:
            cx, cy, w = fit_rect(cx, cy, w, W, H, margin=0.985 if shake else 1.0)
        M = cv2.getRotationMatrix2D((cx, cy), rot[i], SRC_W / w)
        M[0, 2] += SRC_W / 2 - cx
        M[1, 2] += SRC_H / 2 - cy
        img = imgs[seq[i] if seq is not None else 0]
        if img.shape[:2] != (H, W):
            img = cv2.resize(img, (W, H))
        yield cv2.warpAffine(img, M, (SRC_W, SRC_H), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REFLECT), M


def bars(out, aid, img_shape, M, fake=(), skip=(), frame=None, extra=()):
    """按素材的眼睛位置画遮挡条；fake 里的人（序号）遮挡条偏一点。
    extra: 额外的眼睛 [(cx, cy, w, h, 角度, 是否伪人)]（例如合成进去的第二个新郎），坐标相对同一张图"""
    H, W = img_shape[:2]
    sx = np.hypot(M[0, 0], M[1, 0])          # 横向、纵向缩放分开算（翻页时只压横向）
    sy = np.hypot(M[0, 1], M[1, 1])
    ang = np.degrees(np.arctan2(M[1, 0], M[0, 0]))
    kx, ky = out.shape[1] / SRC_W, out.shape[0] / SRC_H
    items = [(e, j in fake) for j, e in enumerate(AS.eyes(aid, frame) if aid else []) if j not in skip]
    items += [(e[:5], bool(e[5])) for e in extra]
    for (cx, cy, w, h, a), is_fake in items:
        p = M[:2] @ np.array([cx * W, cy * H, 1.0])
        bw, bh = w * W * sx * kx, h * H * sy * ky
        if bw < 2:
            continue
        off = (FAKE_OFF[0] * bw, FAKE_OFF[1] * bh) if is_fake else (0, 0)
        out = eyebar.draw(out, p[0] * kx, p[1] * ky, bw, bh, a - ang, offset=off)
    return out


# ---------------- 段落 ----------------
class Seg:
    def __init__(self, name, size=OUT_SIZE):
        self.name = name
        self.size = size
        self.path = os.path.join(OUT, f"{name}.mp4")
        self.enc = Encoder(self.path, size)
        self.aud = A.silence(0)
        self.fi = 0

    @property
    def t(self):
        return self.fi / FPS

    @staticmethod
    def n(d):
        return int(round(d * FPS))

    def put(self, frame):
        self.enc.write(frame)
        self.fi += 1

    def sound(self, x, at=None, gain=1.0):
        self.aud = A.place(self.aud, x, self.t if at is None else at, gain)

    def black(self, d):
        z = np.zeros((self.size[1], self.size[0], 3), np.uint8)
        for _ in range(self.n(d)):
            self.put(z)

    def snow(self, d, seed=0, sound=True):
        if sound:
            self.sound(A.fade(A.hp(A.white(int(d * A.SR), seed + 3), 300) * 0.2, 0.005, 0.02))
        for _ in range(self.n(d)):
            self.put(_snow(self.fi, self.size, seed=seed))

    def blue_play(self, d=1.3):
        v = VHS(seed=4, out_size=self.size, noise=0.12, jitter=0.08, head_switch=False)
        blue = Image.new("RGB", (SRC_W, SRC_H), (18, 30, 196))
        pixel_text(blue, (56, 44), "PLAY ▶", scale=3)
        blue = np.asarray(blue)
        self.sound(A.lp(A.white(int(d * A.SR), 5), 120) * 0.02)
        for _ in range(self.n(d)):
            self.put(v.process(blue, self.fi))

    def label(self, aid, d=4.5, center=None):
        """录像带标签照片：现代手机照片，干净不做旧，慢推，前后淡入淡出"""
        img = AS.image(aid)
        H, W = img.shape[:2]
        cx, cy = center or (W / 2, H / 2)
        base_w = min(W, H * 4 / 3) * 0.92
        n = self.n(d)
        for i in range(n):
            z = 1.0 + 0.07 * i / n
            cw, ch = base_w / z, base_w / z * 0.75
            x0 = int(np.clip(cx - cw / 2, 0, W - cw)); y0 = int(np.clip(cy - ch / 2, 0, H - ch))
            crop = img[y0:y0 + int(ch), x0:x0 + int(cw)]
            fr = cv2.resize(crop, self.size, interpolation=cv2.INTER_AREA)
            a = min(1, i / 12) * min(1, (n - i) / 8)
            self.put((fr * a).astype(np.uint8))
        self.black(0.5)

    def tape_start(self, aid, label_center=None):
        self.label(aid, center=label_center)
        self.blue_play()

    def card(self, lines, hold=4.0, size=31):
        """上传者字幕卡：黑底白字，逐条淡入淡出"""
        for k, text in enumerate(lines):
            h = hold if k < len(lines) - 1 else hold + 0.8
            fin = fout = 0.7
            total = fin + h + fout
            n = self.n(total)
            for i in range(n):
                tt = i / FPS
                a = min(1, tt / fin) if tt < fin else (1 if tt < fin + h else max(0, (total - tt) / fout))
                img = Image.new("RGB", self.size, (0, 0, 0))
                if a > 0:
                    c = int(225 * a)
                    ImageDraw.Draw(img).multiline_text((self.size[0] / 2, self.size[1] / 2), text,
                                                       font=font("sans", size, 300), fill=(c, c, c),
                                                       anchor="mm", align="center", spacing=18)
                self.put(np.asarray(img))
            self.black(0.35)

    def close(self):
        self.aud = A.place(self.aud, A.silence(0.01), self.t)
        self.aud = self.aud[: int(self.t * A.SR)]
        wav = os.path.join(BUILD, f"{self.name}.wav")
        A.save(wav, self.aud)
        self.enc.close(wav)
        print("wrote", self.path, f"{self.t:.1f}s")
        return self.path


# ---------------- 人名条（90年代县台风格） ----------------
def lower_third(src, title, name, alpha=1.0):
    if alpha <= 0:
        return src
    img = Image.fromarray(src)
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    ft, fn = font("sans", 24, 500), font("sans", 32, 700)
    tw = d.textbbox((0, 0), title, font=ft)[2]
    nw = d.textbbox((0, 0), name, font=fn)[2]
    x0, y0, y1 = 70, 452, 508
    x1 = x0 + 22 + tw + 18 + nw + 30
    for x in range(x0, x1):
        k = (x - x0) / (x1 - x0)
        d.line([(x, y0), (x, y1)], fill=(int(10 + 20 * k), int(70 - 40 * k), int(170 - 90 * k), int(225 * alpha)))
    d.rectangle([x0, y0 - 4, x1, y0 - 1], fill=(240, 200, 60, int(255 * alpha)))
    d.text((x0 + 22, (y0 + y1) / 2), title, font=ft, fill=(230, 230, 230, int(255 * alpha)), anchor="lm")
    d.text((x0 + 22 + tw + 18, (y0 + y1) / 2), name, font=fn, fill=(255, 255, 255, int(255 * alpha)), anchor="lm")
    img = img.convert("RGBA")
    img.alpha_composite(ov)
    return np.asarray(img.convert("RGB"))


def chunks(text, maxlen=16):
    """把一句台词按标点切成适合字幕的小段"""
    import re
    parts = [p for p in re.split(r"(?<=[，。？！；：])", text) if p.strip()]
    out = []
    for p in parts:
        while len(p) > maxlen:
            out.append(p[:maxlen]); p = p[maxlen:]
        out.append(p)
    return out


def sub_at(timed, t):
    """当前时刻应该显示的字幕（已按标点切段）"""
    for (t0, t1, spk, txt) in timed:
        if t0 <= t < t1 + 0.15:
            cs = chunks(txt)
            lens = np.cumsum([max(1, len(c)) for c in cs]) / sum(max(1, len(c)) for c in cs)
            k = (t - t0) / max(0.01, t1 - t0)
            idx = int(np.searchsorted(lens, min(k, 0.999), side="right"))
            return cs[min(idx, len(cs) - 1)].rstrip("，"), spk
    return None, None


def audio_env(y, n):
    """配音的音量包络，每帧一个值（0~1），用来对口型"""
    hop = A.SR / FPS
    e = np.array([np.sqrt(np.mean(y[int(i * hop):int((i + 1) * hop)] ** 2) + 1e-12) for i in range(n)])
    e = e / (np.percentile(e, 98) + 1e-9)
    return np.clip(e, 0, 1)


def _talk(self, aid, vhs, lines, on=(), rect=(0.5, 0.45, 0.95), rect_end=None, lower=None,
          lower_range=(0.8, 5.5), fake=(), sub="tv", osd_date=None, osd_time=None, head=0.5, tail=0.7,
          shake=0.5, seed=0, amb=None, seq=None, extra=0.0, prefix=(), vo=None, f0=125.0, voice_fx=None):
    """
    人物说话镜头。lines=[(说话人, 台词)]；on=画面里会动嘴的说话人；
    sub: "tv"=节目字幕（做旧前）, "up"=上传者字幕（做旧后）, None=不加
    prefix: 这些说话人的字幕前面加"某某："（画外音时用）
    extra: 说完以后再停多久（例如盯着镜头笑）
    vo: 配音文件名（assets/audio/ 下，不带扩展名）。有文件就用真配音、按音量对口型、按停顿对字幕；
        没有文件就用占位人声。vo=None 时不出人声。f0: 占位人声音高（可以是 {说话人: 音高}）
    voice_fx: 人声要过的效果（例如 A.tv、A.tape），默认不处理
    返回排好的台词时间表（相对本镜头开始）
    """
    frames = AS.frames(aid)
    order = AS.mouth_order(aid, len(frames))
    voice = None
    if vo:
        voice, timed, vend = voice_track(vo, lines, start=head, babble_seed=seed * 10 + 3, f0=f0)
        dur = vend + tail + extra
    else:
        timed = lay_lines(lines, start=head)
        dur = (timed[-1][1] if timed else head) + tail + extra
    n = self.n(dur)
    if voice is not None:                 # 按（真的或占位的）人声音量对口型，只在画面里的人说话时动嘴
        env = audio_env(A.place(A.silence(dur), voice, 0), n)
        talking = np.zeros(n, bool)
        for (a, b, s_, _) in timed:
            if s_ in on:
                talking[int(a * FPS):int(b * FPS) + 1] = True
        env = env * talking[:n]
    else:
        env = speech_env([(a, b) for (a, b, s_, _) in timed if s_ in on], n, seed=seed + 7)
    if callable(seq):                     # 自定义：seq(台词时间表, 帧数, 音量) -> 每帧用哪张
        seq = seq(timed, n, env)
    elif seq is None:
        seq = mouth_seq(env, order, seed=seed)
    t_start = self.t
    if voice is not None:
        self.sound(voice_fx(voice) if voice_fx else voice)
    if amb is not None:
        self.sound(amb(dur))
    for i, (src, M) in enumerate(shot(frames, n, rect, rect_end, seed=seed, shake=shake, seq=seq)):
        t = i / FPS
        if lower:
            a = min(1, max(0, (t - lower_range[0]) / 0.3)) * min(1, max(0, (lower_range[1] - t) / 0.3))
            src = lower_third(src, lower[0], lower[1], a)
        txt, spk = sub_at(timed, t)
        if txt and spk in prefix:
            txt = f"{spk}：{txt}"
        if sub == "tv" and txt:
            src = tv_sub(src, txt)
        if osd_date:
            tm = osd_time(t) if callable(osd_time) else osd_time
            src = osd(src, osd_date, tm)
        out = vhs.process(src, self.fi)
        out = bars(out, aid, frames[seq[i]].shape, M, fake=fake, frame=seq[i])
        if sub == "up" and txt:
            out = up_sub(out, txt)
        self.put(out)
    return [(t_start + a, t_start + b, s_, x) for (a, b, s_, x) in timed]


Seg.talk = _talk


def photo_shot(img, n, r0, r1=None, size=OUT_SIZE, with_m=False, fit=True):
    """上传者那一层的照片：干净、不晃、直接按输出分辨率取景（慢推慢移）。
    with_m=True 时返回 (画面, M)，M 把照片坐标换到输出画面（像素）"""
    r1 = r1 or r0
    H, W = img.shape[:2]
    for i in range(n):
        k = _ease(i / max(1, n - 1))
        cx = (r0[0] + (r1[0] - r0[0]) * k) * W
        cy = (r0[1] + (r1[1] - r0[1]) * k) * H
        w = np.exp(np.log(r0[2] * W) + (np.log(r1[2] * W) - np.log(r0[2] * W)) * k)
        if fit:
            cx, cy, w = fit_rect(cx, cy, w, W, H, aspect=size[0] / size[1])
        s = size[0] / w
        M = np.float32([[s, 0, size[0] / 2 - cx * s], [0, s, size[1] / 2 - cy * s]])
        fr = cv2.warpAffine(img, M, size, flags=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC,
                            borderMode=cv2.BORDER_REFLECT)
        yield (fr, M) if with_m else fr


# ---------------- 配音 ----------------
def align(vo, n_lines, min_gap=0.28):
    """按停顿把一段配音切成 n_lines 句，返回 [(t0, t1)]（秒）。
    录配音时每句之间停半秒左右，就能自动对上字幕。"""
    hop = int(0.01 * A.SR)
    e = np.sqrt(np.convolve(vo.astype(np.float64) ** 2, np.ones(hop * 3) / (hop * 3), "same")[::hop])
    th = max(e.max() * 0.06, 1e-4)
    on = e > th
    segs, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j]:
                j += 1
            segs.append([i * 0.01, j * 0.01])
            i = j
        else:
            i += 1
    merged = []
    for s_ in segs:                      # 先把太近的合起来
        if merged and s_[0] - merged[-1][1] < min_gap:
            merged[-1][1] = s_[1]
        else:
            merged.append(s_)
    while len(merged) > n_lines:         # 多了：合并间隔最小的
        k = int(np.argmin([merged[i + 1][0] - merged[i][1] for i in range(len(merged) - 1)]))
        merged[k][1] = merged[k + 1][1]
        del merged[k + 1]
    while 0 < len(merged) < n_lines:     # 少了：最长的一段对半切
        k = int(np.argmax([b - a for a, b in merged]))
        a, b = merged[k]
        merged[k:k + 1] = [[a, (a + b) / 2], [(a + b) / 2, b]]
    return [tuple(m) for m in merged]


def vo_file(name):
    """assets/audio/ 里找配音文件（任意格式），没有返回 None"""
    import glob
    hits = sorted(glob.glob(os.path.join(ASSETS, "audio", name + ".*")))
    return hits[0] if hits else None


# 分角色录的文件名里，角色也可以用这些别名（例如 s8_调解_卫东.m4a）
ROLE_ALIAS = {"两个声音同时": ["卫东", "李卫东"], "年轻人": ["王小军"], "老板": ["刘德富"], "秀英": ["王秀英"],
              "记者": ["小周"], "广播": ["村干部"]}


def role_files(name, speakers):
    """分角色录的配音：assets/audio/名字_角色.*（例如 s8_调解_秀英.m4a）"""
    out = {}
    for spk in speakers:
        for alias in [spk] + ROLE_ALIAS.get(spk, []):
            p = vo_file(f"{name}_{alias}")
            if p:
                out[spk] = p
                break
    return out


def _stretch_pauses(vo, spans, lines, gap):
    """剧本里要求「这句前面停很久」的地方，录音里停得不够长就补上静音（录的人正常停一秒就行）"""
    out, new_spans, shift, prev = [], [], 0.0, 0
    for i, ((a, b), ln) in enumerate(zip(spans, lines)):
        pre = ln[2] if len(ln) > 2 else 0.0
        if i == 0 and pre > a:                                          # 第一句前面也要停：开头补静音
            out.append(np.zeros(int((pre - a) * A.SR), np.float32))
            shift += pre - a
        elif i > 0 and pre > 0:
            want = gap + pre
            have = a - spans[i - 1][1]
            if want > have:
                cut = int((spans[i - 1][1] + have / 2) * A.SR)          # 在两句中间插静音
                out.append(vo[prev:cut])
                out.append(np.zeros(int((want - have) * A.SR), np.float32))
                prev = cut
                shift += want - have
        new_spans.append((a + shift, b + shift))
    out.append(vo[prev:])
    return np.concatenate(out), new_spans


def voice_track(name, lines, start=0.0, gap=0.45, babble_seed=0, f0=125.0):
    """有配音就用配音（按停顿对齐字幕），没有就用占位人声 + 按字数估的时间。
    配音可以是一个文件录全部（名字.*），也可以每个角色各录各的（名字_角色.*，只录自己的台词，
    我按剧本顺序穿插起来）；缺的角色用占位人声。每个角色按 assets/voices.json 变声。
    lines: [(说话人, 台词[, 句前额外停顿])]；f0: 占位人声音高，可以是 {说话人: 音高}。
    返回 (音频, [(t0, t1, 说话人, 台词)], 总长)"""
    from tools import sfx, voice as VC
    p = vo_file(name)
    if p:
        vo = A.load(p)
        spans = align(vo, len(lines))
        if any(len(ln) > 2 and ln[2] > 0 for ln in lines):
            vo, spans = _stretch_pauses(vo, spans, lines, gap)
        timed = [(start + a, start + b, ln[0], ln[1]) for (a, b), ln in zip(spans, lines)]
        vo = VC.by_lines(vo, timed, start)
        return A.place(A.silence(0), vo, start), timed, start + len(vo) / A.SR
    f0s = f0 if isinstance(f0, dict) else {}
    speakers = list(dict.fromkeys(ln[0] for ln in lines))
    files = role_files(name, speakers)
    if files:
        clips = {}
        for k, (spk, fp) in enumerate(files.items()):
            v = VC.for_role(spk, A.load(fp), seed=k)
            idx = [i for i, ln in enumerate(lines) if ln[0] == spk]
            for i, (a, b) in zip(idx, align(v, len(idx))):
                clips[i] = v[int(max(0.0, a - 0.04) * A.SR):int((b + 0.1) * A.SR)]
        y, t, timed = A.silence(0), start, []
        for i, ln in enumerate(lines):
            if len(ln) > 2:
                t += ln[2]
            if i in clips:
                c = clips[i]
                d = len(c) / A.SR - 0.14
                lead = int(max(0.0, 0.04 - t) * A.SR)          # 开头太靠前就把多留的那一点剪掉
                y = A.place(y, c[lead:], max(0.0, t - 0.04))
            else:
                d = est_dur(ln[1])
                b = sfx.babble([(0.0, d)], d + 0.2, seed=babble_seed + i, f0=f0s.get(ln[0], f0 if not f0s else 125.0))
                y = A.place(y, b, t)
            timed.append((t, t + d, ln[0], ln[1]))
            t += d + gap
        end = timed[-1][1] + 0.3
        return A.place(A.silence(end), y, 0), timed, end
    timed = lay_lines(lines, start=start, gap=gap)
    end = timed[-1][1] + 0.3
    y = A.silence(end)
    for k, spk in enumerate(dict.fromkeys(sp for (_, _, sp, _) in timed)):
        iv = [(a, b) for (a, b, sp, _) in timed if sp == spk]
        y = y + sfx.babble(iv, end, seed=babble_seed + k, f0=f0s.get(spk, f0 if not f0s else 125.0))[:len(y)]
    return y, timed, end
