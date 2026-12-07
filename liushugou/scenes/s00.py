"""
段00：冷开场「播出事故」（放在全片最前面，比蓝屏彩条还早）
来源：纸箱里唯一一盘没贴标签的带子，是有人在家里用录像机从电视上录下来的：
1994年9月16日（星期五）晚上，回音县电视台。录像是从天气预报中途开始录的。

  天气预报（中途开始录）-> 节目预告「下面请收看 乡土奇闻」-> 片头
  -> 演播室：机位、晃动、人名条、节目字幕、主持人的声音都和段2一模一样，只是人不在，
     椅子空着，领夹话筒夹在椅背上
  -> 第一句说完，空了几秒 -> 贴着话筒的声音：「观众朋友们……你们看我，像不像人？」
  -> 硬切「由于技术原因 节目暂时中断 请稍候」+ 等待音乐 -> 录像机停，雪花

素材：assets/img/host.gif 第一帧，用代码抹掉主持人（结果存在 build/empty_studio.png）
配音：s2_主持人 的第一句（复用，不用另录）
      s00_主持人（新录：「观众朋友们……」「你们看我，像不像人？」；没有就用占位人声）
      s00_播音员（可选，女声：「观众朋友，下面请收看《乡土奇闻》。」；没有就只出字）
输出：out/s00.mp4
"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.seg import *
from tools import sfx
from tools import tvmusic as TM
from tools.jingle import bell, pad
import scenes.s2_studio as S2

V = VHS(seed=31, out_size=OUT_SIZE, noise=1.0, jitter=0.55, sat=0.8)
_YY, _XX = np.mgrid[0:SRC_H, 0:SRC_W].astype(np.float32)

TOWNS = [("城关镇", "阴转小雨", "17～23"), ("龙泉乡", "阴", "16～22"), ("白马乡", "小雨", "15～21"),
         ("石门乡", "阴转小雨", "15～22"), ("双河乡", "阴", "16～23")]
CREEPY = [("何平", "观众朋友们……"), ("何平", "你们看我，像不像人？", 0.9)]
ANNOUNCE = [("播音员", "观众朋友，下面请收看《乡土奇闻》。")]


# ---------------- 画面 ----------------
def offair(src, fi):
    """从电视上录的：天线信号的重影 + 斜纹干扰（做旧之前加）"""
    x = src.astype(np.float32)
    x = x * 0.86 + np.roll(x, 11, axis=1) * 0.14
    x += (np.sin(2 * np.pi * (_XX * 0.093 + _YY * 0.061) - fi * 0.7) * 3.0)[..., None]
    return np.clip(x, 0, 255).astype(np.uint8)


def gradient(top, bottom, size=(SRC_W, SRC_H)):
    k = np.linspace(0, 1, size[1])[:, None, None]
    g = np.array(top, np.float32) * (1 - k) + np.array(bottom, np.float32) * k
    return Image.fromarray(np.repeat(g, size[0], 1).astype(np.uint8))


def _cloud(d, x, y, s, fill=(205, 210, 220)):
    for (dx, dy, r) in ((-0.55, 0.1, 0.42), (0.0, -0.15, 0.55), (0.55, 0.1, 0.4)):
        d.ellipse([x + (dx - r) * s, y + (dy - r) * s, x + (dx + r) * s, y + (dy + r) * s], fill=fill)
    d.rectangle([x - 0.95 * s, y + 0.05 * s, x + 0.95 * s, y + 0.5 * s], fill=fill)


def _icon(d, x, y, kind):
    rain = "雨" in kind
    _cloud(d, x, y - (6 if rain else 0), 24, (190, 195, 210) if rain else (215, 218, 226))
    if rain:
        for i in range(4):
            xx = x - 22 + i * 14
            d.line([(xx, y + 14), (xx - 6, y + 30)], fill=(120, 200, 255), width=3)


def weather_card():
    img = gradient((12, 36, 110), (28, 92, 168))
    d = ImageDraw.Draw(img)
    draw_text(img, (60, 62), "天气预报", font("sans", 52, 900), fill=(255, 220, 60), anchor="lm",
              stroke=3, stroke_fill=(20, 20, 60))
    draw_text(img, (SRC_W - 60, 70), "回音县气象站 提供", font("sans", 24, 500), fill=(220, 230, 255), anchor="rm")
    d.rectangle([60, 104, SRC_W - 60, 107], fill=(255, 220, 60))
    draw_text(img, (60, 140), "9月16日夜间到17日白天", font("sans", 30, 700), anchor="lm")
    y = 214
    for name, kind, temp in TOWNS:
        d.rectangle([60, y - 30, SRC_W - 60, y + 30], fill=(18, 50, 120) if TOWNS.index((name, kind, temp)) % 2 else (24, 64, 140))
        draw_text(img, (90, y), name, font("sans", 32, 700), anchor="lm")
        _icon(d, 300, y, kind)
        draw_text(img, (370, y), kind, font("sans", 32, 500), anchor="lm")
        draw_text(img, (SRC_W - 90, y), f"{temp}℃", font("sans", 32, 700), fill=(255, 235, 150), anchor="rm")
        y += 66
    return to_np(img)


def promo_card():
    img = gradient((8, 14, 60), (22, 40, 120))
    draw_text(img, (SRC_W / 2, 188), "下面请收看", font("sans", 38, 500), anchor="mm")
    draw_text(img, (SRC_W / 2, 300), "乡土奇闻", font("calli", 120), fill=(250, 205, 90), anchor="mm",
              stroke=4, stroke_fill=(70, 30, 0))
    draw_text(img, (SRC_W / 2, 470), "回音县电视台", font("sans", 28, 700), fill=(210, 220, 255), anchor="mm")
    return to_np(img)


def fault_card():
    img = gradient((10, 30, 120), (10, 30, 120))
    d = ImageDraw.Draw(img)
    d.rectangle([48, 48, SRC_W - 48, SRC_H - 48], outline=(230, 230, 230), width=3)
    draw_text(img, (SRC_W / 2, 120), "回音县电视台", font("sans", 34, 700), fill=(255, 220, 60), anchor="mm")
    for k, line in enumerate(("由于技术原因", "节目暂时中断", "请　稍　候")):
        draw_text(img, (SRC_W / 2, 238 + k * 78), line, font("sans", 50, 700), anchor="mm")
    return to_np(img)


def empty_studio():
    """把 host.gif 第一帧里的主持人抹掉：蓝色背景按周围拟合补上，桌沿和桌面倒影修掉，
    再画一把空的高背椅（段2 里正好被他的身体挡住），领夹话筒夹在椅背上"""
    cache = os.path.join(BUILD, "empty_studio.png")
    src = AS.image("host") if AS.is_placeholder("host") else None
    if src is not None:
        return src
    if os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(__file__):
        return np.asarray(Image.open(cache).convert("RGB"))
    a = AS.frames("host")[0].astype(np.float32)
    H, W = a.shape[:2]
    sx, sy = W / 507, H / 508                    # 坐标是按 507x508 的原图量的
    DESK = int(458 * sy)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    poly = (np.array([[60, 470], [70, 330], [110, 240], [190, 200], [200, 90], [250, 60], [320, 80],
                      [330, 190], [400, 230], [437, 300], [440, 470]]) * [sx, sy]).astype(np.int32)
    roi = np.zeros((H, W), np.uint8)
    cv2.fillPoly(roi, [poly], 1)
    flower = (xs >= 405 * sx) & (ys >= 250 * sy)
    bgs = (ys < DESK - 2) & (roi == 0) & ~flower

    def feats(x, y):
        x = x / W; y = y / H
        return np.stack([np.ones_like(x), x, y, x * x, x * y, y * y, y * y * y], -1)
    model = np.zeros_like(a)
    for c in range(3):
        coef, *_ = np.linalg.lstsq(feats(xs[bgs], ys[bgs]), a[..., c][bgs], rcond=None)
        model[..., c] = feats(xs, ys) @ coef
    res = np.abs(a - model).sum(-1)
    host = ((roi == 1) & (ys < DESK) & (res > 30)).astype(np.uint8)
    host = cv2.morphologyEx(host, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    cnts, _ = cv2.findContours(host, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    hm = np.zeros_like(host)
    cv2.drawContours(hm, [max(cnts, key=cv2.contourArea)], -1, 1, -1)
    hm = cv2.dilate(hm, np.ones((5, 5), np.uint8))
    out = a.copy()
    up = (hm == 1) & (ys < DESK)
    out[up] = model[up] + np.random.default_rng(1).normal(0, 1.2, (up.sum(), 3))
    stray = np.zeros((H, W), np.uint8)                         # 一根头发丝留下的点
    cv2.circle(stray, (int(193 * sx), int(125 * sy)), 5, 1, -1)
    out = cv2.inpaint(np.clip(out, 0, 255).astype(np.uint8), stray, 4, cv2.INPAINT_TELEA).astype(np.float32)
    # 桌子
    paper = (a.min(-1) > 175) & (np.ptp(a, -1) < 45) & (ys >= DESK + 2)
    paper = cv2.morphologyEx(paper.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)).astype(bool)
    X0, X1 = int(62 * sx), int(446 * sx)
    for y in range(DESK - 4, DESK + 4):                        # 桌沿上外套的影子：用左边的桌沿贴过去
        for x in range(X0, X1):
            if not paper[y, x]:
                out[y, x] = a[y, 6 + (x * 7) % 52]
    dk = (ys >= DESK + 4) & ~paper                             # 桌面上外套的红色倒影：去掉低频偏色，留木纹
    tgt = np.zeros((H, 3), np.float32)
    for y in range(DESK + 4, H):
        tgt[y] = (a[y, 4:58].mean(0) + a[y, W - 55:W - 3].mean(0)) / 2
    den = cv2.blur(dk.astype(np.float32), (61, 9)) + 1e-6
    w = np.clip(np.minimum(xs - (X0 - 20), (X1 + 20) - xs) / 30, 0, 1)
    m = dk & (xs >= X0 - 20) & (xs <= X1 + 20)
    for c in range(3):
        loc = cv2.blur(np.where(dk, out[..., c], 0), (61, 9)) / den
        out[..., c] = np.where(m, out[..., c] + (tgt[:, None, c] - loc) * w, out[..., c])
    lum = out.mean(-1)
    spot = ((xs > 170 * sx) & (xs < 355 * sx) & (ys >= DESK) & (ys < DESK + 14) & (lum < 200) & paper)
    spot |= ((xs > 170 * sx) & (xs < 355 * sx) & (ys >= DESK) & (ys < DESK + 8) & (lum < 120))
    out = cv2.inpaint(np.clip(out, 0, 255).astype(np.uint8), cv2.dilate(spot.astype(np.uint8), np.ones((3, 3), np.uint8)),
                      4, cv2.INPAINT_TELEA)
    out = _chair(out, sx, sy, DESK)
    Image.fromarray(out).save(cache)
    return out


def _chair(img, sx, sy, desk):
    """空的高背皮椅（4 倍大画再缩小，边缘柔和），椅背上夹着领夹话筒"""
    H, W = img.shape[:2]
    S = 4
    cx, top, hw, arch = 256 * sx, 268 * sy, 80 * sx, 16 * sy
    bot = desk + 2
    # 轮廓：上沿是拱形，两侧往下略收
    pts = []
    for k in np.linspace(-1, 1, 41):
        pts.append((cx + k * hw * 0.92, top + arch * k * k))
    pts += [(cx + hw * 0.97, top + arch + 14 * sy), (cx + hw * 0.9, bot), (cx - hw * 0.9, bot),
            (cx - hw * 0.97, top + arch + 14 * sy)]
    big = Image.new("L", (W * S, H * S), 0)
    ImageDraw.Draw(big).polygon([(x * S, y * S) for x, y in pts], fill=255)
    al = np.asarray(big.resize((W, H), Image.LANCZOS)).astype(np.float32)[..., None] / 255.0
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    k = np.clip((ys - top) / (bot - top), 0, 1)
    base = 64 - 30 * k                                         # 顶灯打下来，上亮下暗
    cyl = 1.0 + 0.4 * np.clip(1 - np.abs(xs - cx) / hw, 0, 1) ** 1.5   # 中间鼓起来
    edge = top + arch * ((xs - cx) / (hw * 0.92)) ** 2
    rim = 1.0 + 0.45 * np.exp(-np.clip(ys - edge, 0, None) / (4 * sy))  # 上沿高光
    seam = int(top + (bot - top) * 0.42)
    v = base * cyl * rim
    v[seam:seam + 2] *= 0.62
    v[seam + 2:seam + 4] *= 1.12
    col = np.stack([v, v, v * 1.12], -1)
    out = img.astype(np.float32) * (1 - al) + col * al
    # 领夹话筒：夹在椅背上沿偏左，线垂下来
    im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    mx = cx - 22 * sx
    my = top + arch * ((mx - cx) / (hw * 0.92)) ** 2 + 2 * sy
    d.rectangle([mx - 3 * sx, my - 2 * sy, mx + 3 * sx, my + 9 * sy], fill=(18, 18, 20))
    d.ellipse([mx - 3.5 * sx, my - 6 * sy, mx + 3.5 * sx, my + 1 * sy], fill=(25, 25, 28))
    cable = [(mx + 4 * np.sin(j * 0.5) * sx, my + 9 * sy + j * 11 * sy) for j in range(12)]
    d.line(cable, fill=(14, 14, 16), width=max(1, int(1.6 * sx)))
    return np.asarray(im)


# ---------------- 声音 ----------------
def breath(seed=0):
    """贴着话筒吸一口气"""
    n = int(0.7 * A.SR)
    x = A.bp(A.white(n, seed), 400, 3800)
    e = np.sin(np.linspace(0, np.pi, n)) ** 2
    return (x * e * 0.08).astype(np.float32)


def close_mic(v):
    """贴着领夹话筒说：比节目里的声音更近、更干、低频更多"""
    return A.tape(A.compress(A.hp(v, 60), thresh=0.3, ratio=2.5) * 0.9 + A.lp(v, 300) * 0.5, hiss=0.003, seed=7)


def stop_glitch(s, n=5):
    """录像机按了停：画面扯一下"""
    last = s._last
    for i in range(n):
        s.put(V.process(last, s.fi, tracking=1.0))


def main():
    s = Seg("s00")

    # A. 天气预报：从中途开始录（开头几帧跟踪不稳，声音没有淡入）
    wc = weather_card()
    d = 6.5
    s.sound(A.tv(TM.weather(d + 3.0, seed=2)[int(3.0 * A.SR):], seed=31))
    for i in range(s.n(d)):
        tr = max(0.0, 1.0 - i / 8) if i < 8 else 0.0
        s.put(V.process(offair(wc, s.fi), s.fi, tracking=tr))

    # B. 节目预告（有女声播音员就配上，没有就只有字和一声铃）
    pc = promo_card()
    d = 4.2
    t0 = s.t
    s.sound(A.tv(A.place(pad([62, 69, 74], d, 0.06), bell(587.33, 2.4, 0.18), 0.2), seed=32))
    if vo_file("s00_播音员"):
        v, _, end = voice_track("s00_播音员", ANNOUNCE, start=0.6)
        d = max(d, end + 0.8)
        s.sound(A.tv(v, seed=33), at=t0)
    for i in range(s.n(d)):
        s.put(V.process(offair(pc, s.fi), s.fi))

    # C. 片头（从字开始飞入的地方接，10 秒）
    frames = sorted(glob.glob(os.path.join(BUILD, "title_frames", "f*.png")))[50:]
    jingle = A.load(os.path.join(BUILD, "jingle.wav"))[int(2.0 * A.SR):]
    s.sound(A.tv(jingle, seed=34) * 0.9)
    for p in frames:
        src = np.asarray(Image.open(p).convert("RGB"))
        s.put(V.process(offair(src, s.fi), s.fi))

    # D. 空演播室：和段2 一样的机位、晃动（同一个 seed）、人名条、字幕、第一句
    studio = empty_studio()
    voice, timed, _ = voice_track("s2_主持人", S2.LINES, start=0.8, babble_seed=133, f0=118)
    l0, l1 = timed[0][0], timed[0][1]
    first = voice[:int((l1 + 0.25) * A.SR)]
    first = A.fade(first, 0.005, 0.12)
    t_breath = l1 + 3.2
    # 这句没录的话，先借段10 结尾那条录音（本来就是同一个「它」的声音）
    if vo_file("s00_主持人") or not vo_file("s10_何平_结尾"):
        cname, clines = "s00_主持人", CREEPY
    else:
        cname, clines = "s10_何平_结尾", [("何平", "观众朋友……"), ("何平", "你看我……", 0.9)]
    cv_, ctimed, cend = voice_track(cname, clines, start=t_breath + 0.9, babble_seed=611, f0=112)
    dur = cend + 1.3
    t_st = s.t
    s.sound(A.tv(first, seed=13))
    s.sound(S2.studio_tone(dur, 14))
    s.sound(breath(5), at=t_st + t_breath)
    s.sound(close_mic(cv_[int((t_breath + 0.6) * A.SR):]), at=t_st + t_breath + 0.6)
    n = s.n(dur)
    for i, (src, M) in enumerate(shot([studio], n, S2.RECT, seed=13, shake=0.12)):
        t = i / FPS
        a = min(1, max(0, (t - 1.2) / 0.3)) * min(1, max(0, (6.5 - t) / 0.3))
        src = lower_third(src, "主持人", "何平", a)
        txt, _ = sub_at([timed[0]], t)
        if txt:
            src = tv_sub(src, txt)
        out = V.process(offair(src, s.fi), s.fi)
        ctxt, _ = sub_at(ctimed, t)
        if ctxt:
            out = up_sub(out, ctxt)
        s._last = offair(src, s.fi)
        s.put(out)

    # E. 硬切：技术故障卡 + 等待音乐
    fc = fault_card()
    d = 6.0
    s.sound(A.tv(TM.waiting(d, seed=3), seed=35))
    for i in range(s.n(d)):
        s._last = offair(fc, s.fi)
        s.put(V.process(s._last, s.fi))

    # F. 家里的人按了停
    stop_glitch(s, 5)
    s.snow(0.7, seed=31)
    s.black(0.8)
    s.aud = A.tape(s.aud, hiss=0.003, seed=36)
    s.close()


if __name__ == "__main__":
    main()
