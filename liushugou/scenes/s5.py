"""
段5：李家婚礼录像（录像带③，婚庆录像师拍的，1994.7.12）
  0 T3 封套照片 -> 蓝屏 PLAY
  1 90年代婚庆片头：旋转的爱心、囍、「百年好合」金色花字 -> 马赛克转场 -> 名字和日期
  2 婚纱照电子相册 W1 -> (心形划变) -> W2 -> (翻页) -> W3，卡拉OK字幕
  3 W4 喜字对联、W9 接亲放鞭炮
  4 W5 坝坝宴全景摇镜
  5 W6 敬酒：3 秒后新郎身后多了一个新郎（W7 抠图合成），录像师还往前推
  6 W8 合影：闪光灯、定格，后排最右边半个身子是另一个新郎
  7 回到 W6 定格在两个新郎同框，卡拉OK字幕「祝新郎新娘 白头偕老 早生贵子」
输出：out/s5.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.seg import *
from tools.seg import _ease
from tools import sfx
from tools.wedding_music import march

V = vhs_wedding(51)
DATE = "1994  7.12"
GOLD_TOP, GOLD_BOT = (255, 246, 190), (214, 140, 30)
# 第二个新郎贴在哪：(头中心x, 头中心y, 头半径)，相对底图归一化。真图可以在 meta.json 里用 "double" 改
DOUBLE_AT = {"W6": ((0.262, 0.175, 0.058), (0,)), "W8": ((0.938, 0.205, 0.036), (7,))}


def party(d, seed, amp):
    """坝坝宴的人声：有划拳录音（assets/audio/s5_划拳.*）就用录音（循环截取），没有就用合成的嘈杂声"""
    p = vo_file("s5_划拳")
    if not p:
        return sfx.crowd(d, seed, amp)
    x = A.load(p)
    n = int(d * A.SR)
    off = int(np.random.default_rng(seed).uniform(0, max(1, len(x) - n))) if len(x) > n else 0
    y = np.tile(x, n // len(x) + 2)[off:off + n]
    return A.normalize(y, amp * 2.2) + sfx.crowd(d, seed, amp * 0.3)


def voice_at(name, at, gain=1.0):
    """单句配音：有文件就放在 at 秒，没有返回空"""
    p = vo_file(name)
    return (A.load(p) * gain, at) if p else (None, at)


def hidden_by_double(aid, base, pasted, frame=None):
    """底图里哪些人的脸被贴进去的第二个新郎挡住了（这些人的遮挡条不画）"""
    H, W = base.shape[:2]
    out = []
    for j, (cx, cy, w, h, a) in enumerate(AS.eyes(aid, frame)):
        x, y = int(np.clip(cx * W, 0, W - 1)), int(np.clip(cy * H, 0, H - 1))
        if np.abs(pasted[y, x].astype(int) - base[y, x].astype(int)).sum() > 40:
            out.append(j)
    return tuple(out)


def double_at(aid):
    m = AS._meta().get(aid, {})
    at, behind = DOUBLE_AT[aid]
    return tuple(m.get("double", at)), tuple(m.get("double_behind", behind))


# ---------------- 片头图形 ----------------
def heart_poly(cx, cy, size, sx=1.0, n=120):
    t = np.linspace(0, 2 * np.pi, n)
    x = 16 * np.sin(t) ** 3
    y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    k = size / 32
    return np.stack([cx + x * k * sx, cy + (y + 2) * k], 1).astype(np.int32)


def bg_wedding(t, seed=0):
    """粉红径向渐变 + 慢慢转的光芒 + 闪烁的星星"""
    H, W = SRC_H, SRC_W
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = xx - W / 2, yy - H * 0.45
    r = np.sqrt(dx ** 2 + dy ** 2) / (W * 0.6)
    ang = np.arctan2(dy, dx)
    rays = 0.5 + 0.5 * np.sin(ang * 12 + t * 0.6)
    c0, c1 = np.array([255, 150, 190], np.float32), np.array([150, 10, 60], np.float32)
    k = np.clip(r, 0, 1)[..., None]
    img = c0 * (1 - k) + c1 * k
    img += (rays[..., None] * 28 * (1 - k))
    img = np.clip(img, 0, 255).astype(np.uint8)
    rng = np.random.default_rng(seed)
    pts = rng.uniform(0, 1, (36, 2)) * [W, H]
    ph = rng.uniform(0, 2 * np.pi, 36)
    for (x, y), p in zip(pts, ph):
        a = max(0.0, np.sin(t * 3.0 + p))
        if a > 0.05:
            L = 4 + 12 * a
            c = (255, 255, int(200 + 55 * a))
            cv2.line(img, (int(x - L), int(y)), (int(x + L), int(y)), c, 1, cv2.LINE_AA)
            cv2.line(img, (int(x), int(y - L)), (int(x), int(y + L)), c, 1, cv2.LINE_AA)
            cv2.circle(img, (int(x), int(y)), 2, (255, 255, 255), -1, cv2.LINE_AA)
    return img


def draw_heart(img, cx, cy, size, spin=0.0, alpha=1.0):
    """绕竖轴旋转的立体红心（横向压扁模拟转动，背面颜色暗一点）"""
    sx = np.cos(spin)
    if abs(sx) < 0.03 or alpha <= 0:
        return img
    front = sx > 0
    lay = img.copy()
    edge = heart_poly(cx, cy, size * 1.08, abs(sx))
    cv2.fillPoly(lay, [edge], (240, 190, 60), cv2.LINE_AA)
    body = heart_poly(cx, cy, size, abs(sx))
    cv2.fillPoly(lay, [body], (215, 20, 50) if front else (150, 10, 35), cv2.LINE_AA)
    # 高光
    hl = np.zeros(img.shape[:2], np.float32)
    cv2.ellipse(hl, (int(cx - size * 0.28 * sx), int(cy - size * 0.18)),
                (max(1, int(size * 0.16 * abs(sx))), int(size * 0.09)), -30, 0, 360, 1.0, -1, cv2.LINE_AA)
    hl = cv2.GaussianBlur(hl, (0, 0), size * 0.05)[..., None]
    lay = np.clip(lay * (1 - hl * 0.7) + 255 * hl * 0.7, 0, 255).astype(np.uint8)
    return cv2.addWeighted(lay, alpha, img, 1 - alpha, 0)


def gold_text(text, f, stroke=4, shadow=5):
    """金色渐变字 + 深红描边 + 投影，返回 RGBA"""
    d0 = ImageDraw.Draw(Image.new("L", (10, 10)))
    bb = d0.textbbox((0, 0), text, font=f, stroke_width=stroke)
    w, h = bb[2] - bb[0] + shadow + 8, bb[3] - bb[1] + shadow + 8
    org = (4 - bb[0], 4 - bb[1])
    fill = Image.new("L", (w, h), 0)
    ImageDraw.Draw(fill).text(org, text, font=f, fill=255)
    strk = Image.new("L", (w, h), 0)
    ImageDraw.Draw(strk).text(org, text, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
    fa = np.asarray(fill).astype(np.float32) / 255
    sa = np.asarray(strk).astype(np.float32) / 255
    sh = np.roll(np.roll(sa, shadow, 0), shadow, 1)
    yy = np.linspace(0, 1, h)[:, None, None]
    band = np.clip(1 - np.abs(yy - 0.45) * 5, 0, 1) * 0.6        # 中间一道亮
    gold = np.array(GOLD_TOP) * (1 - yy) + np.array(GOLD_BOT) * yy + 255 * band
    rgb = np.zeros((h, w, 3), np.float32)
    rgb = rgb * (1 - sh[..., None]) + np.array([60, 0, 10]) * sh[..., None]
    rgb = rgb * (1 - sa[..., None]) + np.array([120, 10, 20]) * sa[..., None]
    rgb = rgb * (1 - fa[..., None]) + gold * fa[..., None]
    a = np.maximum.reduce([fa, sa, sh * 0.6])
    return np.dstack([np.clip(rgb, 0, 255), a * 255]).astype(np.uint8)


def paste(img, rgba, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0 or scale <= 0.01:
        return img
    if scale != 1.0:
        rgba = cv2.resize(rgba, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
    h, w = rgba.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(img.shape[1], x0 + w), min(img.shape[0], y0 + h)
    if X1 <= X0 or Y1 <= Y0:
        return img
    sub = rgba[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0].astype(np.float32)
    a = sub[..., 3:] / 255 * alpha
    out = img.copy()
    out[Y0:Y1, X0:X1] = (out[Y0:Y1, X0:X1] * (1 - a) + sub[..., :3] * a).astype(np.uint8)
    return out


def glint(img, rgba, cx, cy, k):
    """一道白光从左往右扫过金字"""
    h, w = rgba.shape[:2]
    xx = np.arange(w)[None, :] - np.arange(h)[:, None] * 0.4
    pos = -h + (w + 2 * h) * k
    band = np.clip(1 - np.abs(xx - pos) / 18, 0, 1) * (rgba[..., 3] / 255)
    lay = np.dstack([np.full((h, w, 3), 255, np.uint8), (band * 230).astype(np.uint8)])
    return paste(img, lay, cx, cy)


def mosaic(img, block):
    if block <= 1:
        return img
    h, w = img.shape[:2]
    small = cv2.resize(img, (max(1, w // block), max(1, h // block)), interpolation=cv2.INTER_AREA)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)


def ease_out(x):
    x = np.clip(x, 0, 1)
    return 1 - (1 - x) ** 3


def back_out(x):
    x = np.clip(x, 0, 1)
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


# ---------------- 卡拉OK字幕 ----------------
_ktv_cache = {}


def ktv(img, text, prog, y=SRC_H - 62, size=44):
    """90年代卡拉OK字幕：白字黑边，从左到右变成蓝字白边。prog 0~1"""
    key = (text, size)
    if key not in _ktv_cache:
        f = font("sans", size, 900)          # 粗黑（综艺体的「白」上面那一点太小，做旧后看着像「巨」）
        d0 = ImageDraw.Draw(Image.new("L", (10, 10)))
        bb = d0.textbbox((0, 0), text, font=f, stroke_width=4)
        w, h = bb[2] - bb[0] + 8, bb[3] - bb[1] + 8
        org = (4 - bb[0], 4 - bb[1])
        a = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(a).text(org, text, font=f, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(20, 20, 40, 255))
        b = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(b).text(org, text, font=f, fill=(40, 90, 255, 255), stroke_width=4, stroke_fill=(255, 255, 255, 255))
        _ktv_cache[key] = (np.asarray(a), np.asarray(b))
    a, b = _ktv_cache[key]
    h, w = a.shape[:2]
    cut = int(w * np.clip(prog, 0, 1))
    lay = a.copy()
    lay[:, :cut] = b[:, :cut]
    return paste(img, lay, SRC_W / 2, y)


# ---------------- 相册 ----------------
def kb_matrix(img_shape, k, z0=1.0, z1=1.08, c0=(0.5, 0.5), c1=(0.5, 0.48), inset=0.86, cy_out=0.46):
    """照片 -> 768x576 画面的仿射矩阵：缩小放进画面中间（inset），再慢慢推（Ken Burns）"""
    H, W = img_shape[:2]
    z = z0 + (z1 - z0) * k
    cx = (c0[0] + (c1[0] - c0[0]) * k) * W
    cy = (c0[1] + (c1[1] - c0[1]) * k) * H
    box_w = SRC_W * inset
    s = box_w / (W * 0.92) * z
    return np.float32([[s, 0, SRC_W / 2 - cx * s], [0, s, SRC_H * cy_out - cy * s]])


def frame_mask(inset=0.86, cy_out=0.46, soft=26):
    """相册里的照片框：圆角矩形，边缘柔和发白（影楼风）"""
    m = np.zeros((SRC_H, SRC_W), np.float32)
    w, h = SRC_W * inset, SRC_W * inset * 0.7
    x0, y0 = SRC_W / 2 - w / 2, SRC_H * cy_out - h / 2
    cv2.rectangle(m, (int(x0 + 30), int(y0 + 30)), (int(x0 + w - 30), int(y0 + h - 30)), 1.0, -1)
    m = cv2.GaussianBlur(m, (0, 0), soft)
    return np.clip(m * 1.25, 0, 1)


def album_bg(t):
    H, W = SRC_H, SRC_W
    yy = np.linspace(0, 1, H)[:, None, None]
    img = np.array([120, 170, 250], np.float32) * (1 - yy) + np.array([250, 150, 200], np.float32) * yy
    img = np.repeat(img, W, 1).astype(np.uint8)
    rng = np.random.default_rng(4)
    for i in range(22):
        x = (rng.uniform(0, W) + t * 18 * (1 + i % 3)) % (W + 60) - 30
        y = (rng.uniform(0, H) - t * 25 * (1 + i % 2)) % (H + 60) - 30
        cv2.fillPoly(img, [heart_poly(x, y, rng.uniform(12, 26))], (255, 225, 240), cv2.LINE_AA)
    return img


def photo_layer(aid, k, kb):
    img = AS.image(aid)
    M = kb_matrix(img.shape, k, **kb)
    lay = cv2.warpAffine(img, M, (SRC_W, SRC_H), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REFLECT)
    return lay, M, img.shape


def glow_photo(bg, lay, fm):
    """照片放进相册框，框边一圈白色柔光"""
    out = bg.astype(np.float32) * (1 - fm[..., None]) + lay.astype(np.float32) * fm[..., None]
    rim = np.clip(fm * (1 - fm) * 4, 0, 1)[..., None]
    out = out * (1 - rim * 0.8) + 255 * rim * 0.8
    return np.clip(out, 0, 255).astype(np.uint8)


# ---------------- 主体 ----------------
def main():
    s = Seg("s5")
    s.tape_start("T3")
    s.snow(0.4, seed=5)

    # ===== 1. 片头（约 10 秒）+ 2. 电子相册（约 19 秒），配婚礼进行曲 =====
    s.sound(march(dur=29.0))
    xi = gold_text("囍", font("serif", 150, 900), stroke=5, shadow=6)
    bnhh = [gold_text(c, font("calli", 92), stroke=4) for c in "百年好合"]
    name = gold_text("李卫东　王秀英", font("serif", 52, 900), stroke=3, shadow=4)
    xh = gold_text("新婚志喜", font("calli", 104), stroke=5, shadow=6)
    date = gold_text("一九九四年七月十二日", font("serif", 34, 700), stroke=2, shadow=3)

    def card1(t):
        img = bg_wedding(t)
        k = ease_out(t / 3.0)
        img = draw_heart(img, SRC_W / 2, 215, 40 + 150 * k, spin=(1 - k) * 6 * np.pi, alpha=min(1, t / 0.4))
        if t > 2.9:
            img = paste(img, xi, SRC_W / 2, 210, scale=max(0.01, back_out((t - 2.9) / 0.5)) * 0.92)
        xs = [SRC_W / 2 + (i - 1.5) * 104 for i in range(4)]
        for i, g in enumerate(bnhh):
            t0 = 3.9 + i * 0.35
            if t > t0:
                q = ease_out((t - t0) / 0.45)
                img = paste(img, g, xs[i], 450, scale=2.4 - 1.4 * q, alpha=q)
        if 5.6 < t < 6.4:
            for i, g in enumerate(bnhh):
                img = glint(img, g, xs[i], 450, np.clip((t - 5.6) / 0.8 * 4 - i, 0, 1))
        return img

    def card2(t):
        img = bg_wedding(t + 7, seed=1)
        for sx, ph in ((-1, 0.0), (1, 1.3)):
            img = draw_heart(img, SRC_W / 2 + sx * 300, 200, 60, spin=t * 2.2 + ph, alpha=0.95)
        img = paste(img, xh, SRC_W / 2, 200, scale=max(0.01, back_out(t / 0.5)))
        q = ease_out((t - 0.6) / 0.6)
        img = paste(img, name, SRC_W / 2 - 300 * (1 - q), 330, alpha=q)
        q2 = np.clip((t - 1.3) / 0.6, 0, 1)
        if q2 > 0:
            w = date.shape[1]
            d2 = date.copy()
            d2[:, int(w * q2):, 3] = 0                # 从左往右擦出来
            img = paste(img, d2, SRC_W / 2, 415)
        return img

    T1, TMOS, T2 = 6.6, 0.8, 3.4
    for i in range(s.n(T1 + TMOS + T2)):
        t = i / FPS
        if t < T1:
            img = card1(t)
            img = (img * min(1, t / 0.5)).astype(np.uint8)
        elif t < T1 + TMOS:                       # 马赛克转场
            u = (t - T1) / TMOS
            img = card1(t) if u < 0.5 else card2(t - T1 - TMOS / 2)
            img = mosaic(img, int(2 + 40 * (1 - abs(u - 0.5) * 2)))
        else:
            img = card2(t - T1 - TMOS / 2)
        s.put(V.process(img, s.fi))

    # 电子相册：W1 -(心形)-> W2 -(翻页)-> W3
    lyrics = {"W1": "相亲相爱　白头到老", "W2": "花好月圆　永结同心", "W3": "天长地久　恩爱一生"}
    kbs = {"W1": dict(z0=1.0, z1=1.1, c0=(0.5, 0.5), c1=(0.5, 0.42)),
           "W2": dict(z0=1.12, z1=1.0, c0=(0.5, 0.42), c1=(0.5, 0.5)),
           "W3": dict(z0=1.0, z1=1.06, c0=(0.47, 0.5), c1=(0.53, 0.47))}
    fakes = {"W3": (2,)}
    fm = frame_mask()
    PH, TR = 5.4, 1.0                     # 每张停留、转场长度
    order = ["W1", "W2", "W3"]
    total = PH * 3 + TR * 2
    starts = {a: k * (PH + TR) for k, a in enumerate(order)}
    span = PH + 2 * TR
    for i in range(s.n(total)):
        t = i / FPS
        bg = album_bg(t)
        layers = []                       # (aid, 照片在画面里的样子, M, shape, 画面遮罩)
        for a in order:
            t0 = starts[a] - (TR if a != "W1" else 0)
            if t0 <= t < starts[a] + PH + TR:
                k = (t - t0) / span
                lay, M, shp = photo_layer(a, k, kbs[a])
                layers.append([a, lay, M, shp])
        comp = None
        masks = []
        if len(layers) == 1:
            a, lay, M, shp = layers[0]
            comp = glow_photo(bg, lay, fm)
            masks = [(layers[0], fm)]
        else:
            A_, B_ = layers
            u = np.clip((t - starts[B_[0]] + TR) / TR, 0, 1)
            pa = glow_photo(bg, A_[1], fm)
            pb = glow_photo(bg, B_[1], fm)
            if B_[0] == "W2":             # 心形划变：心从中间长大，露出下一张
                hm = np.zeros((SRC_H, SRC_W), np.float32)
                cv2.fillPoly(hm, [heart_poly(SRC_W / 2, SRC_H * 0.47, 10 + 900 * ease_out(u) ** 1.4)], 1.0, cv2.LINE_AA)
                hm = cv2.GaussianBlur(hm, (0, 0), 1.2)
                rim = np.clip(cv2.GaussianBlur(hm, (0, 0), 3) * (1 - hm) * 4, 0, 1)
                comp = pa * (1 - hm[..., None]) + pb * hm[..., None]
                comp = np.clip(comp + rim[..., None] * np.array([255, 120, 160]) * 0.9, 0, 255).astype(np.uint8)
                masks = [(A_, fm * (1 - hm)), (B_, fm * hm)]
            else:                         # 翻页：上一张绕左边转走，露出下一张
                cs = np.cos(u * np.pi / 2)
                Mf = np.float32([[cs, 0, 0], [0, 1, 0]])
                turned = cv2.warpAffine(pa, Mf, (SRC_W, SRC_H), borderMode=cv2.BORDER_CONSTANT)
                tm = cv2.warpAffine(np.ones((SRC_H, SRC_W), np.float32), Mf, (SRC_W, SRC_H))
                shade = (0.55 + 0.45 * cs)
                xx = np.arange(SRC_W)[None, :].astype(np.float32)
                drop = np.clip(1 - (xx - SRC_W * cs) / 60, 0, 1) * (xx > SRC_W * cs) * 0.5 * (1 - cs)
                base = (pb * (1 - drop[..., None])).astype(np.float32)
                comp = base * (1 - tm[..., None]) + turned * shade * tm[..., None]
                comp = np.clip(comp, 0, 255).astype(np.uint8)
                A_[2] = np.vstack([Mf, [0, 0, 1]])[:2] @ np.vstack([A_[2], [0, 0, 1]])
                fmA = cv2.warpAffine(fm, Mf, (SRC_W, SRC_H))
                masks = [(A_, fmA * tm), (B_, fm * (1 - tm))]
        # 卡拉OK字幕（跟着当前主照片）
        cur = max(order, key=lambda a: -abs(t - (starts[a] + PH / 2)))
        lt = t - starts[cur]
        if -0.2 < lt < PH:
            comp = ktv(comp, lyrics[cur], (lt - 0.6) / 3.6)
        out = V.process(comp, s.fi)
        res = out.copy()
        for (a, lay, M, shp), m in masks:
            b = bars(out.copy(), a, shp, M, fake=fakes.get(a, ()))
            mu = cv2.resize(m, (out.shape[1], out.shape[0]))[..., None]
            res = (res * (1 - mu) + b * mu).astype(np.uint8)
        s.put(res)

    # ===== 3. 婚宴现场：喜字对联、接亲放鞭炮 =====
    w4 = AS.image("W4")
    n = s.n(4.0)
    s.sound(A.tape(sfx.crowd(4.0, 41, 0.06) + sfx.wind(4.0, 42, 0.05), seed=41))
    for i, (src, M) in enumerate(shot(w4, n, (0.5, 0.38, 0.62), (0.5, 0.55, 0.85), seed=41, shake=1.0)):
        s.put(V.process(osd(src, DATE), s.fi, tracking=max(0, 0.7 - i / 6)))
    w9 = AS.frames("W9")
    n = s.n(4.6)
    seq = [(i // 3) % len(w9) for i in range(n)]
    fc = sfx.firecrackers(4.6, 43)
    s.sound(A.tape(np.tanh(fc * 2.2) * 0.8 + sfx.crowd(4.6, 44, 0.05), seed=43))
    for i, (src, M) in enumerate(shot(w9, n, (0.5, 0.5, 0.9), (0.46, 0.5, 0.8), seed=43, shake=1.6, seq=seq)):
        out = V.process(osd(src, DATE), s.fi)
        s.put(bars(out, "W9", w9[seq[i]].shape, M, frame=seq[i]))

    # ===== 4. 坝坝宴全景，慢慢摇 =====
    w5 = AS.frames("W5")
    n = s.n(8.0)
    seq = [(i // 3) % len(w5) for i in range(n)]
    amb = party(8.0, 51, 0.22)
    for k in range(8):
        amb = A.place(amb, sfx.clink(51 + k, 0.08), 0.4 + k * 0.93)
    s.sound(A.tape(amb, seed=51))
    for i, (src, M) in enumerate(shot(w5, n, (0.32, 0.5, 0.62), (0.68, 0.52, 0.62), seed=51, shake=0.8, seq=seq)):
        out = V.process(osd(src, DATE), s.fi)
        s.put(bars(out, "W5", w5[seq[i]].shape, M, frame=seq[i]))

    # ===== 5. 敬酒：3 秒后新郎身后多了一个新郎 =====
    w6 = AS.frames("W6")
    at, behind = double_at("W6")
    w6d, deyes = [], None
    for f in w6:
        img, deyes = AS.paste_person(f, "W6", at, behind)
        w6d.append(img)
    hid6 = [hidden_by_double("W6", w6[k], w6d[k], k) for k in range(len(w6))]
    APPEAR, PUSH0, PUSH1, D6 = 3.0, 7.2, 11.6, 12.4
    n = s.n(D6)
    seq = [(i // 3) % len(w6) for i in range(n)]
    amb = party(D6, 61, 0.2)
    for tt in (0.7, 1.0, 1.25, 1.6):
        amb = A.place(amb, sfx.clink(int(tt * 10), 0.14), tt)
    amb[int(APPEAR * A.SR):int((APPEAR + 0.12) * A.SR)] *= 0.15     # 跳帧那一下声音也断一下
    s.sound(A.tape(amb, seed=61))
    lines = [(5.2, 6.6, "录像师：新郎官，笑一个！")]
    v, at_ = voice_at("s5_录像师", 5.2, 1.3)          # 录像师离麦克风最近，声音最大
    if v is not None:
        amb = A.place(amb, v, at_)
        lines = [(5.2, 5.2 + len(v) / A.SR + 0.2, lines[0][2])]
    r0 = (0.5, 0.47, 0.95)                               # 前半段不动，PUSH0 后推向两个新郎
    r1 = tuple(AS._meta_for("W6").get("push", (0.33, 0.33, 0.5)) if AS._meta_for("W6") else (0.33, 0.33, 0.5))
    rects = []
    for i in range(n):
        k = _ease((i / FPS - PUSH0) / (PUSH1 - PUSH0))
        rects.append((r0[0] + (r1[0] - r0[0]) * k, r0[1] + (r1[1] - r0[1]) * k,
                      np.exp(np.log(r0[2]) + (np.log(r1[2]) - np.log(r0[2])) * k)))
    frames6 = [(w6d if i / FPS >= APPEAR else w6)[seq[i]] for i in range(n)]
    w6_last = None
    for i, (src, M) in enumerate(shot(frames6, n, None, seed=61, shake=0.8, seq=list(range(n)), rects=rects)):
        t = i / FPS
        src = osd(src, DATE)
        tr = 0.9 if APPEAR - 0.04 <= t < APPEAR + 0.12 else 0.0
        out = V.process(src, s.fi, tracking=tr)
        ex = [e + (True,) for e in deyes] if t >= APPEAR else []
        sk = hid6[seq[i]] if t >= APPEAR else ()
        out = bars(out, "W6", w6[seq[i]].shape, M, frame=seq[i], extra=ex, skip=sk)
        for (a_, b_, txt) in lines:
            if a_ <= t < b_:
                out = up_sub(out, txt)
        w6_last = (src, M, seq[i])
        s.put(out)

    # ===== 6. 合影：闪光灯、定格 =====
    w8 = AS.image("W8")
    at8, behind8 = double_at("W8")
    w8d, deyes8 = AS.paste_person(w8, "W8", at8, behind8)
    ex8 = [e + (True,) for e in deyes8]
    hid8 = hidden_by_double("W8", w8, w8d)
    FLASH, D8 = 4.2, 7.6
    n = s.n(D8)
    amb8 = party(FLASH, 71, 0.1) + sfx.wind(FLASH, 72, 0.04)
    v, _ = voice_at("s5_照相", 0.6, 0.8)              # 「来来来，都看这边——一、二、三！」
    if v is not None:
        amb8 = A.place(amb8, v, 0.6)[: len(amb8)]
    s.sound(A.tape(amb8, seed=71))
    s.sound(sfx.shutter(), at=s.t + FLASH)
    lines8 = [(0.6, 2.4, "照相的：来来来，都看这边——"), (2.7, 4.0, "一、二、三！")]
    frozen = None
    for i, (src, M) in enumerate(shot(w8d, n, (0.52, 0.42, 0.9), (0.55, 0.4, 0.84), seed=71, shake=0.9)):
        t = i / FPS
        if t >= FLASH:
            if frozen is None:
                frozen = (src.copy(), M)
            src, M = frozen
            k = t - FLASH
            fl = max(0.0, 1 - k / 0.35)                     # 闪白，然后定格
            src = np.clip(src.astype(np.float32) + 255 * fl, 0, 255).astype(np.uint8)
        src = osd(src, DATE)
        out = V.process(src, s.fi, jitter=0.2 if t >= FLASH else None)
        out = bars(out, "W8", w8.shape, M, extra=ex8, skip=hid8)
        for (a, b, txt) in lines8:
            if a <= t < b:
                out = up_sub(out, txt)
        s.put(out)

    # ===== 7. 回到敬酒，定格在两个新郎同框，卡拉OK字幕，进行曲收尾 =====
    src, M, fr = w6_last
    s.sound(march(part="ending", seed=9))
    D7 = 10.0
    for i in range(s.n(D7)):
        t = i / FPS
        img = src.copy()
        img = ktv(img, "祝新郎新娘", (t - 0.8) / 1.8, y=SRC_H - 176)
        img = ktv(img, "白头偕老　早生贵子", (t - 2.8) / 3.0, y=SRC_H - 118)
        out = V.process(img, s.fi, jitter=0.2)
        out = bars(out, "W6", w6[fr].shape, M, frame=fr, extra=[e + (True,) for e in deyes], skip=hid6[fr])
        a = min(1.0, (D7 - t) / 0.8)
        s.put((out * a).astype(np.uint8))
    s.snow(0.8, seed=57)
    s.close()


if __name__ == "__main__":
    main()
