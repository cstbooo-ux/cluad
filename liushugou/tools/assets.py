"""
素材加载器：按生图清单编号找图。
- assets/img/ 里有 "编号_*.png/jpg/gif" 就用真图；
- 没有就自动生成灰色占位图（写着编号和要放什么），人物占位带简单剪影，眼睛位置已知，遮挡条照常加。

每个素材的元数据（眼睛位置、嘴型顺序）：
- 占位图：自动生成
- 真图：写在 assets/meta.json 里，坐标都用 0~1 归一化（相对图片宽高）
    {"S3-2": {"eyes": [[cx, cy, w, h, 角度], ...], "mouth_order": [从闭到张的帧号...]}}
"""
import os, glob, json
import numpy as np
from PIL import Image, ImageDraw, ImageSequence
from tools.common import ASSETS, font

IMG_DIR = os.path.join(ASSETS, "img")
META_PATH = os.path.join(ASSETS, "meta.json")

# 编号 -> (说明, 类型, 人物剪影[(cx, 头顶y, 头半径)]，全部按 0~1)
REG = {
    # 录像带/磁带标签（上传者的手机照片）
    "T2": ("录像带②标签：乡土奇闻 第37期 / 送审带 94.9.2", "photo", []),
    "T3": ("录像带③：红色封套「新婚志喜」/ 李卫东 王秀英 1994.7.12", "photo", []),
    "T4": ("录像带④标签：柳树沟 94.8.23 / 素材", "photo", []),
    "T5": ("录像带⑤标签：柳树沟 94.8.29 夜 / 勿播", "photo", []),
    "T6": ("录像带⑥标签：乡土奇闻 37期 / 结尾 重录", "photo", []),
    "T7": ("录像带⑦标签：莫答应（字迹慌乱）", "photo", []),
    "K1": ("磁带：村委会 调解 李家 94.8.10", "photo", []),
    # 段3
    "S3-1": ("小周在村口黄葛树下出镜（GIF）", "gif", [(0.5, 0.18, 0.085)]),
    "S3-2": ("张婆婆坐竹椅讲讨封（GIF）", "gif", [(0.5, 0.22, 0.09)]),
    "S3-3": ("张婆婆转头直视镜头（GIF，近景）", "gif", [(0.5, 0.16, 0.13)]),
    "S3-4": ("年轻村民摆手不信（GIF）", "gif", [(0.5, 0.18, 0.085)]),
    "S3-5": ("小卖部老板说闲话，门外远处站着一个人（GIF）", "gif", [(0.42, 0.2, 0.085)]),
    "S3-6": ("村口黄葛树空镜", "photo", []),
    # 段4
    "X1": ("县志空白书页（可选）", "photo", []),
    # 段5
    "W1": ("婚纱照：新郎新娘双人", "photo", [(0.4, 0.2, 0.07), (0.6, 0.24, 0.065)]),
    "W2": ("婚纱照：新娘回眸", "photo", [(0.5, 0.2, 0.09)]),
    "W3": ("婚纱照：背景里多一个新郎", "photo", [(0.4, 0.2, 0.07), (0.6, 0.24, 0.065), (0.8, 0.22, 0.045)]),
    "W4": ("喜字对联空镜", "photo", []),
    "W5": ("坝坝宴全景（GIF）", "gif", [(0.2, 0.45, 0.03), (0.35, 0.5, 0.03), (0.6, 0.45, 0.03), (0.8, 0.52, 0.03)]),
    "W6": ("敬酒：新郎新娘和宾客碰杯（GIF）", "gif", [(0.38, 0.2, 0.07), (0.55, 0.24, 0.065), (0.8, 0.3, 0.06)]),
    "W7": ("第二个新郎：全身站立、绿底（抠图用）", "photo", [(0.5, 0.08, 0.06)]),
    "W8": ("婚礼合影：两排十几个人", "photo",
           [(0.12 + 0.11 * i, 0.22, 0.035) for i in range(8)] + [(0.18 + 0.13 * i, 0.5, 0.037) for i in range(6)]),
    "W9": ("接亲放鞭炮（GIF，可选）", "gif", []),
    # 段6
    "B1": ("堂屋八仙桌，多一副碗筷，空凳子", "photo", []),
    "B2": ("从屋里拍闩上的木门", "photo", []),
    "B3": ("黄昏村子，远处田坎上一个小人影", "photo", []),
    "B4": ("晾衣竿上两件一样的白衬衫（可选）", "photo", []),
    # 段7
    "P1": ("李卫东一寸证件照（红底）", "photo", [(0.5, 0.18, 0.2)]),
    "P2": ("电线杆上贴满寻人启事", "photo", []),
    "P3": ("手写字条：如发现两个，请勿带回（用户手写拍照）", "photo", []),
    # 段9
    "N1a": ("夜里田坎，手电照着前方", "photo", []),
    "N1b": ("夜里手电扫向水田，稻子倒伏", "photo", []),
    "N2": ("小周夜里回头对镜头笑（GIF）", "gif", [(0.5, 0.16, 0.12)]),
    "N3": ("小周白天在田坎边补拍串场（GIF）", "gif", [(0.5, 0.18, 0.085)]),
    # 段10
    "H2": ("主持人近景说话（GIF）", "gif", [(0.5, 0.16, 0.13)]),
    "H3": ("主持人近景，笑容僵住", "photo", [(0.5, 0.16, 0.13)]),
    # 段11
    "E1": ("喇叭电线杆·天快黑", "photo", []),
    "E2": ("村子夜景（可选）", "photo", []),
}

# 没有专门的图时先借用已有的真图（例如段10 主持人近景先用段2 的主持人 GIF 推近）
FALLBACK = {"H2": "host", "H3": "host", "E1": "s1_喇叭", "E2": "s1_村子全景"}

MOUTH_OPEN = [0.04, 0.14, 0.24, 0.32, 0.2, 0.09]   # 占位 GIF 每帧的张嘴程度
TURN_IDS = {"S3-3"}                               # 占位时做成"转头"的 GIF


def _turn(i):
    return (1 - min(1, i / 3)) * -1.2
PH_SIZE = (1200, 900)


# 文件名里的编号和代码里的编号写法不一样时，在这里对上
ALIAS = {"N1a": "N1-1", "N1b": "N1-2"}


def _find_own(aid):
    """在 assets/img/ 和它的子文件夹里找「编号_*.扩展名」或「编号.扩展名」"""
    for name in dict.fromkeys((aid, ALIAS.get(aid, aid))):
        for ext in ("gif", "png", "jpg", "jpeg", "webp"):
            hits = []
            for pat in (f"{name}_*.{ext}", f"{name}.{ext}"):
                hits += glob.glob(os.path.join(IMG_DIR, pat))
                hits += glob.glob(os.path.join(IMG_DIR, "**", pat), recursive=True)
            if hits:
                return sorted(set(hits))[0]
    return None


def find(aid):
    return _find_own(aid) or (_find_own(FALLBACK[aid]) if aid in FALLBACK else None)


def _meta_for(aid):
    m = _meta()
    if _find_own(aid) is None and aid in FALLBACK:
        return m.get(FALLBACK[aid])
    return m.get(aid)


def _meta():
    if os.path.exists(META_PATH):
        return json.load(open(META_PATH, encoding="utf-8"))
    return {}


def _placeholder(aid, mouth=0.1, turn=0.0):
    desc, kind, people = REG.get(aid, (aid, "photo", []))
    W, H = PH_SIZE
    im = Image.new("RGB", (W, H), (58, 62, 70))
    d = ImageDraw.Draw(im)
    for k in range(-H, W, 46):
        d.line([(k, 0), (k + H, H)], fill=(64, 68, 77), width=14)
    for (cx, ty, r) in people:
        R = r * H
        x, y = cx * W + turn * R * 0.6, ty * H + R
        lw = max(2, int(R * 0.06))
        d.rounded_rectangle([x - R * 2.1, y + R * 1.2, x + R * 2.1, y + R * 6], radius=R * 0.8, fill=(118, 122, 130),
                            outline=(42, 44, 50), width=lw)
        d.ellipse([x - R, y - R, x + R, y + R * 1.05], fill=(150, 150, 156), outline=(42, 44, 50), width=lw)
        for sx in (-1, 1):
            ex = x + sx * R * 0.38 + turn * R * 0.25
            d.ellipse([ex - R * 0.13, y - R * 0.2, ex + R * 0.13, y - R * 0.02], fill=(40, 40, 44))
        mh = max(1.5, mouth * R)
        d.ellipse([x - R * 0.28 + turn * R * 0.2, y + R * 0.48 - mh / 2, x + R * 0.28 + turn * R * 0.2,
                   y + R * 0.48 + mh / 2], fill=(70, 40, 44))
    f_big, f = font("sans", 84, 800), font("sans", 36, 500)
    tag = f"占位 {aid}" + ("（GIF）" if kind == "gif" else "")
    for (yy, txt, ff, col) in [(0.13, tag, f_big, (255, 214, 60)), (0.74, desc, f, (235, 235, 235))]:
        bb = d.textbbox((W / 2, yy * H), txt, font=ff, anchor="mm")
        d.rectangle([bb[0] - 24, bb[1] - 14, bb[2] + 24, bb[3] + 14], fill=(28, 30, 36))
        d.text((W / 2, yy * H), txt, font=ff, fill=col, anchor="mm")
    return np.asarray(im)


def is_placeholder(aid):
    return find(aid) is None


def is_fallback(aid):
    """现在用的是借来的图（不是这个编号自己的图）"""
    return _find_own(aid) is None and find(aid) is not None


def _fix_text(img, fixes):
    """改掉图里写错的字：meta 里 "fix_text": [[x0, y0, x1, y1, "新字"], ...]（归一化框）。
    框里的笔迹先抹掉（按周围纸色补），再用行书字体按原来的墨色写上新字"""
    import cv2
    out = img.copy()
    H, W = img.shape[:2]
    for (x0, y0, x1, y1, txt) in fixes:
        X0, Y0, X1, Y1 = int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H)
        box = out[Y0:Y1, X0:X1]
        L = box.mean(2)
        ink = L < np.percentile(L, 60) - 25
        dark = L < np.percentile(L[ink], 30) if ink.any() else ink
        ink_col = np.median(box[dark], 0) if dark.any() else np.array([40, 50, 110])
        mask = np.zeros((H, W), np.uint8)
        mask[Y0:Y1, X0:X1] = cv2.dilate(ink.astype(np.uint8) * 255, np.ones((5, 5), np.uint8))
        out = cv2.inpaint(out, mask, 7, cv2.INPAINT_TELEA)
        # 圆珠笔：细笔画，字往右斜，大小高低不齐
        lay = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(lay)
        rng = np.random.default_rng(len(txt))
        size = int((Y1 - Y0) * 0.95)
        x = X0 + (X1 - X0) * 0.02
        for ch in txt:
            f = font("sans", int(size * rng.uniform(0.9, 1.05)), 250)
            d.text((x, (Y0 + Y1) / 2 + rng.uniform(-1.5, 1.5)), ch, font=f, fill=255, anchor="lm")
            x += d.textlength(ch, font=f) * (0.82 if ch != "." else 0.7)
        a = np.asarray(lay).astype(np.float32) / 255
        sh = np.float32([[1, -0.18, 0.18 * (Y0 + Y1) / 2], [0, 1, 0]])          # 往右斜
        a = cv2.warpAffine(a, sh, (W, H))
        a = cv2.GaussianBlur(a, (0, 0), 0.6)[..., None] * 0.95
        out = (out * (1 - a) + ink_col * a).astype(np.uint8)
    return out


def image(aid):
    """单张图（GIF 取第一帧），RGB uint8"""
    p = find(aid)
    if p is None:
        return _placeholder(aid)
    im = np.asarray(Image.open(p).convert("RGB"))
    fixes = (_meta().get(aid) or {}).get("fix_text") if _find_own(aid) else None
    return _fix_text(im, fixes) if fixes else im


def frames(aid, turn=None):
    """GIF 的全部帧；占位图生成 6 帧不同嘴型（turn=True 时头从侧面转到正面）"""
    p = find(aid)
    if p is None:
        turn = (aid in TURN_IDS) if turn is None else turn
        return [_placeholder(aid, MOUTH_OPEN[i], turn=_turn(i) if turn else 0.0)
                for i in range(len(MOUTH_OPEN))]
    im = Image.open(p)
    return [np.asarray(f.convert("RGB")) for f in ImageSequence.Iterator(im)]


def eyes(aid, frame=None):
    """遮挡条列表 [(cx, cy, w, h, 角度)]，归一化坐标。meta 里有 eyes_frames 时按帧取"""
    m = _meta_for(aid)
    if find(aid) is not None:
        extra = [tuple(e) for e in (m or {}).get("eyes_extra", [])]       # 自动检测漏掉、手动补的
        if m and frame is not None and "eyes_frames" in m:
            return [tuple(e) for e in m["eyes_frames"][frame % len(m["eyes_frames"])]] + extra
        if not m or "eyes" not in m:
            print(f"  ! {aid} 是真图但 meta.json 里还没有眼睛位置，先不加遮挡条（运行 python3 tools/auto_meta.py）")
            return extra
        return [tuple(e) for e in m["eyes"]] + extra
    W, H = PH_SIZE
    out = []
    tr = _turn(frame) if (aid in TURN_IDS and frame is not None) else 0.0
    for (cx, ty, r) in REG.get(aid, ("", "", []))[2]:
        R = r * H
        out.append(((cx * W + tr * R * 0.85) / W, (ty * H + R - R * 0.11) / H, R * 1.45 / W, R * 0.42 / H, 0.0))
    return out


def _sil(d, x, y, R, full=False):
    """占位人物剪影：头 + 身子（full=True 时画到脚）"""
    lw = max(2, int(R * 0.06))
    d.rounded_rectangle([x - R * 2.1, y + R * 1.2, x + R * 2.1, y + R * (12 if full else 6)],
                        radius=R * 0.8, fill=(108, 114, 128, 255), outline=(42, 44, 50, 255), width=lw)
    if full:
        for sx in (-1, 1):
            xa, xb = sorted((x + sx * R * 0.25, x + sx * R * 1.3))
            d.rectangle([xa, y + R * 11, xb, y + R * 18], fill=(70, 74, 86, 255))
    d.ellipse([x - R, y - R, x + R, y + R * 1.05], fill=(150, 150, 156, 255), outline=(42, 44, 50, 255), width=lw)


def fg_mask(aid, shape, idxs):
    """图里第 idxs 个人的前景遮罩（0~1 浮点），用来把合成进去的人放到他们"身后"。
    占位图按剪影算；真图读 meta.json 里的 "fg": [[[x,y],...], ...]（归一化多边形）"""
    H, W = shape[:2]
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    if find(aid) is None:
        people = REG.get(aid, ("", "", []))[2]
        for i in idxs:
            cx, ty, r = people[i]
            R = r * H
            x, y = cx * W, ty * H + R
            d.rounded_rectangle([x - R * 2.1, y + R * 1.2, x + R * 2.1, y + R * 6], radius=R * 0.8, fill=255)
            d.ellipse([x - R, y - R, x + R, y + R * 1.05], fill=255)
    else:
        polys = _meta().get(aid, {}).get("fg", [])
        if not polys:
            print(f"  ! {aid} 是真图但 meta.json 里没有 fg 前景多边形，合成的人会盖在最上面")
        for poly in polys:
            d.polygon([(x * W, y * H) for x, y in poly], fill=255)
    return np.asarray(m).astype(np.float32) / 255


def cutout(aid="W7"):
    """抠出单独站着的人（绿幕图）。返回 (RGBA 图, 头半径像素, 头中心(x,y)像素, 眼睛列表[归一化])"""
    p = find(aid)
    if p is None:
        Wc, Hc, R = 600, 2000, 100
        im = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0))
        x, y = Wc / 2, R * 1.1
        _sil(ImageDraw.Draw(im), x, y, R, full=True)
        f = font("sans", 34, 700)
        ImageDraw.Draw(im).text((x, y + R * 4), aid, font=f, fill=(255, 214, 60, 255), anchor="mm")
        rgba = np.asarray(im)
        eyes_ = [(x / Wc, (y - R * 0.11) / Hc, R * 1.45 / Wc, R * 0.42 / Hc, 0.0)]
        return rgba, R, (x, y), eyes_
    rgb = np.asarray(Image.open(p).convert("RGB")).astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    key = np.clip((g - np.maximum(r, b) - 25) / 40, 0, 1)        # 绿得越多越透明
    import cv2
    a = cv2.erode(1 - key, np.ones((3, 3), np.uint8))            # 往里收 1 像素，去掉绿边
    a = cv2.GaussianBlur(a, (0, 0), 1.0)
    rgb[..., 1] = np.minimum(g, np.maximum(r, b) + 4)            # 去绿溢色（人身上本来就没有绿色）
    rgba = np.dstack([rgb, a * 255]).clip(0, 255).astype(np.uint8)
    H, W = rgba.shape[:2]
    m = _meta().get(aid, {})
    eyes_ = [tuple(e) for e in m.get("eyes", [])]
    if not eyes_:
        print(f"  ! {aid} 是真图但 meta.json 里还没有眼睛位置")
        return rgba, W * 0.06, (W / 2, H * 0.1), []
    cx, cy, w, h, _ = eyes_[0]
    R = w * W / 1.45
    return rgba, R, (cx * W, cy * H + 0.11 * R), eyes_


def _match_color(lay, a, base, k=0.6):
    """把贴进去的人的颜色往周围画面靠（每个通道的均值和反差），k 是靠拢的程度"""
    import cv2
    m = a > 0.5
    if m.sum() < 50:
        return lay
    ring = cv2.dilate(m.astype(np.uint8), np.ones((61, 61), np.uint8)).astype(bool) & ~m
    out = lay.copy()
    for c in range(3):
        mu_p, sd_p = lay[..., c][m].mean(), lay[..., c][m].std() + 1e-3
        mu_b, sd_b = base[..., c][ring].mean(), base[..., c][ring].std() + 1e-3
        mu = mu_p + (mu_b - mu_p) * k * 0.5          # 均值只靠一半，免得人整个变成背景色
        sd = sd_p * (1 + (sd_b / sd_p - 1) * k * 0.5)
        out[..., c] = (lay[..., c] - mu_p) / sd_p * sd + mu
    return np.clip(out, 0, 255)


def paste_person(base, aid_base, at, behind=(), aid_person="W7", _cache={}):
    """把抠出来的人贴进 base 图。at=(头中心x, 头中心y, 头半径)，相对 base 归一化（半径按高度）。
    behind: base 里挡在他前面的人（序号）。返回 (新图, 他的眼睛[(cx,cy,w,h,角度)] 相对 base 归一化)"""
    import cv2
    if aid_person not in _cache:
        _cache[aid_person] = cutout(aid_person)
    rgba, R, (hx, hy), eyes_ = _cache[aid_person]
    H, W = base.shape[:2]
    s = at[2] * H / R
    M = np.float32([[s, 0, at[0] * W - hx * s], [0, s, at[1] * H - hy * s]])
    lay = cv2.warpAffine(rgba, M, (W, H), flags=cv2.INTER_AREA, borderValue=(0, 0, 0, 0)).astype(np.float32)
    a = lay[..., 3:] / 255
    lay[..., :3] = _match_color(lay[..., :3], a[..., 0], base)
    key = (aid_base, behind, base.shape)
    if key not in _cache:
        _cache[key] = fg_mask(aid_base, base.shape, behind)[..., None] if behind else 0.0
    a = a * (1 - _cache[key])
    out = (base * (1 - a) + lay[..., :3] * a).astype(np.uint8)
    h0, w0 = rgba.shape[:2]
    e2 = []
    for (cx, cy, w, h, ang) in eyes_:
        p = M @ np.array([cx * w0, cy * h0, 1.0])
        e2.append((p[0] / W, p[1] / H, w * w0 * s / W, h * h0 * s / H, ang))
    return out, e2


def mouth_order(aid, n):
    """帧号按嘴张开程度从小到大排列"""
    m = _meta_for(aid) or {}
    if find(aid) is not None:
        return m.get("mouth_order", list(range(n)))
    return list(np.argsort(MOUTH_OPEN[:n]))
