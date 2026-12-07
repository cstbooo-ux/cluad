"""
段7：寻人启事（纸箱底下压着的一张，上传者用手机拍的，干净不做旧）
启事用代码生成：油印字（墨色不匀、重影、墨点）、薄纸、折痕、贴着 P1 一寸照。
下面空白处是圆珠笔手写的「如发现两个，请勿带回」（P3：用户手写拍照；没有就先用手写字体占位）。
最后接录像带④里拍的电线杆 P2（摄像机素材，1994.8.23）。
输出：out/s7.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.seg import *
from tools import sfx

PW, PH = 1000, 1480                       # 启事纸张
TITLE = "寻人启事"
BODY = [
    "李卫东，男，二十六岁，回音县柳树沟村人。身高一米七左右，偏瘦，平头，皮肤较黑。"
    "于一九九四年八月二十日晚走失，走时穿白色衬衣、蓝色裤子。走失前言语正常，无异样。",
    "如有知情者，请与柳树沟村李家联系，必有重谢。",
]
SIGN = ["柳树沟村李家", "一九九四年八月二十一日"]
NOTE = "如发现两个，请勿带回"
INK = np.array([52, 40, 78], np.float32)          # 油墨：偏紫的黑
PEN = np.array([30, 52, 150], np.float32)         # 蓝色圆珠笔


def wrap(text, f, width, indent=2):
    d = ImageDraw.Draw(Image.new("L", (10, 10)))
    lines, cur = [], "　" * indent
    for ch in text:
        if d.textlength(cur + ch, font=f) > width:
            if ch in "，。、；：":                   # 标点不放行首
                cur += ch
                continue
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    lines.append(cur)
    return lines


def thin_paper(seed):
    rng = np.random.default_rng(seed)
    base = np.array([228, 224, 208], np.float32)
    low = cv2.resize(rng.normal(0, 1, (PH // 70, PW // 70)).astype(np.float32), (PW, PH), interpolation=cv2.INTER_CUBIC)
    fib = cv2.GaussianBlur(rng.normal(0, 1, (PH, PW)).astype(np.float32), (0, 0), 0.8)
    img = base * (1 + 0.035 * low[..., None]) + 6 * fib[..., None]
    # 发黄的边
    yy, xx = np.mgrid[0:PH, 0:PW].astype(np.float32)
    edge = np.clip(np.minimum.reduce([xx, PW - xx, yy, PH - yy]) / 70, 0, 1)
    img *= (0.9 + 0.1 * edge)[..., None] * np.array([1.0, 0.98, 0.92])
    # 折痕：对折两次（横一道竖一道），一边亮一边暗
    for (a, b, horiz) in [(PH * 0.5, 0, True), (PW * 0.5, 0, False)]:
        c = yy if horiz else xx
        d = c - a + rng.normal(0, 2)
        img *= (1 - 0.07 * np.exp(-(d / 3) ** 2) + 0.035 * np.exp(-((d - 6) / 6) ** 2))[..., None]
    # 皱
    wr = cv2.GaussianBlur(rng.normal(0, 1, (PH, PW)).astype(np.float32), (0, 0), 25)
    img *= (1 + 0.6 * cv2.Sobel(wr, cv2.CV_32F, 1, 1, ksize=5))[..., None]
    return np.clip(img, 0, 255)


def mimeo(mask, seed):
    """油印：墨色不匀、边缘洇开、有一点重影和散落的墨点"""
    rng = np.random.default_rng(seed)
    H, W = mask.shape
    m = cv2.GaussianBlur(mask, (0, 0), 0.9)
    m = np.maximum(m, cv2.GaussianBlur(mask, (0, 0), 2.0) * 0.35)
    patch = cv2.resize(rng.uniform(0.45, 1.0, (H // 40, W // 40)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    grain = np.clip(rng.normal(1, 0.25, (H, W)).astype(np.float32), 0.3, 1.3)
    m = m * np.clip(patch, 0.4, 1) * cv2.GaussianBlur(grain, (0, 0), 0.7)
    ghost = np.roll(np.roll(mask, 3, 0), -2, 1) * 0.12
    specks = (rng.random((H, W)) < 0.00011).astype(np.float32)
    specks = cv2.GaussianBlur(cv2.dilate(specks, np.ones((3, 3))), (0, 0), 0.8)
    return np.clip(m + ghost + specks * 0.8, 0, 1)


def id_photo():
    """一寸照（5:7），白边，眼睛位置返回成照片内归一化"""
    img = AS.image("P1")
    H, W = img.shape[:2]
    if W / H > 5 / 7:
        w = int(H * 5 / 7)
        x0 = (W - w) // 2
        crop = img[:, x0:x0 + w]
        sx, ox = w, x0
        eyes_ = [((cx * W - ox) / w, cy, ew * W / w, eh, a) for (cx, cy, ew, eh, a) in AS.eyes("P1")]
    else:
        crop, eyes_ = img, AS.eyes("P1")
    return crop, eyes_


def poster(seed=7):
    paper = thin_paper(seed)
    mask = Image.new("L", (PW, PH), 0)
    d = ImageDraw.Draw(mask)
    ft = font("serif", 118, 900)
    d.text((PW / 2, 140), TITLE, font=ft, fill=255, anchor="mm")
    # 照片位置（先空出来）
    ph_w, ph_h = 220, 308
    px0, py0 = PW / 2 - ph_w / 2, 240
    fb = font("serif", 38, 500)
    y = py0 + ph_h + 66
    for para in BODY:
        for ln in wrap(para, fb, PW - 180):
            d.text((90, y), ln, font=fb, fill=255, anchor="lm")
            y += 58
        y += 8
    y += 30
    for ln in SIGN:
        d.text((PW - 90, y), ln, font=fb, fill=255, anchor="rm")
        y += 56
    m = mimeo(np.asarray(mask).astype(np.float32) / 255, seed)
    img = paper * (1 - m[..., None] * 0.92) + INK * m[..., None] * 0.92
    # 贴照片：照片本身是相纸，干净一点，四周有一圈浆糊印
    ph, eyes_ = id_photo()
    phr = cv2.resize(ph, (ph_w, ph_h), interpolation=cv2.INTER_AREA).astype(np.float32)
    phr = phr * 0.92 + 8
    glue = np.zeros((PH, PW), np.float32)
    cv2.rectangle(glue, (int(px0 - 10), int(py0 - 10)), (int(px0 + ph_w + 10), int(py0 + ph_h + 10)), 1.0, -1)
    glue = cv2.GaussianBlur(glue, (0, 0), 6)
    img *= (1 - 0.06 * glue)[..., None]
    img[int(py0):int(py0) + ph_h, int(px0):int(px0) + ph_w] = phr
    cv2.rectangle(img, (int(px0), int(py0)), (int(px0 + ph_w), int(py0 + ph_h)), (190, 186, 175), 2)
    eyes_poster = [((px0 + cx * ph_w) / PW, (py0 + cy * ph_h) / PH, ew * ph_w / PW, eh * ph_h / PH, a)
                   for (cx, cy, ew, eh, a) in eyes_]
    # 圆珠笔手写
    note_y = y + 70
    img, note_box = handwriting(img, note_y, seed)
    return np.clip(img, 0, 255).astype(np.uint8), eyes_poster, note_box


def handwriting(img, y, seed):
    """P3 有真图就贴真图（按深浅取出笔迹），没有就用手写字体占位"""
    p = AS.find("P3")
    if p is not None:
        src = np.asarray(Image.open(p).convert("RGB")).astype(np.float32)
        L = src.mean(2)
        bg = cv2.GaussianBlur(L, (0, 0), 25)
        a = np.clip((bg - L - 12) / 60, 0, 1)
        ys, xs = np.where(a > 0.3)
        if len(xs):
            src, a = src[ys.min():ys.max() + 1, xs.min():xs.max() + 1], a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        tw = PW * 0.72
        k = tw / src.shape[1]
        src = cv2.resize(src, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        a = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        col = PEN * 0.5 + src * 0.5
    else:
        f = font("calli", 82)
        d0 = ImageDraw.Draw(Image.new("L", (10, 10)))
        w = int(d0.textlength(NOTE, font=f)) + 40
        lay = Image.new("L", (w, 130), 0)
        dd = ImageDraw.Draw(lay)
        rng = np.random.default_rng(seed)
        x = 20
        for ch in NOTE:                                  # 一个字一个字写，高低大小不齐
            fs = font("calli", int(82 * rng.uniform(0.9, 1.08)))
            dd.text((x, 65 + rng.uniform(-6, 6)), ch, font=fs, fill=255, anchor="lm")
            x += dd.textlength(ch, font=fs) * rng.uniform(0.92, 1.0)
        a = np.asarray(lay).astype(np.float32) / 255
        a = a[:, : int(x) + 20]
        a = np.clip(cv2.GaussianBlur(a, (0, 0), 0.6) * 1.2, 0, 1) * np.clip(np.random.default_rng(seed + 1).normal(0.9, 0.12, a.shape), 0.5, 1)
        col = np.broadcast_to(PEN, a.shape + (3,))
    # 略微倾斜
    h, w = a.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), 2.5, 1.0)
    a = cv2.warpAffine(a.astype(np.float32), M, (w, h))
    col = cv2.warpAffine(np.ascontiguousarray(col, np.float32), M, (w, h))
    x0, y0 = int(PW / 2 - w / 2), int(y)
    y1, x1 = min(PH, y0 + h), min(PW, x0 + w)
    a = a[: y1 - y0, : x1 - x0, None]
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a * 0.9) + col[: y1 - y0, : x1 - x0] * a * 0.9
    return img, ((x0 + x1) / 2 / PW, (y0 + y1) / 2 / PH)


def on_cardboard(pimg, eyes_p, note_c):
    """启事摊在纸箱底上，手机斜着拍"""
    TW, TH = 2000, 1500
    rng = np.random.default_rng(3)
    xx = np.arange(TW, dtype=np.float32)
    corr = 0.5 + 0.5 * np.sin(xx / 9.0)                                    # 瓦楞纹
    box = np.array([176, 136, 88], np.float32)[None, None, :] * (0.94 + 0.06 * corr[None, :, None])
    box = box + cv2.GaussianBlur(rng.normal(0, 5, (TH, TW)).astype(np.float32), (0, 0), 2)[..., None]
    src = np.float32([[0, 0], [PW, 0], [PW, PH], [0, PH]])
    dst = np.float32([[560, 150], [1490, 185], [1530, 1420], [500, 1390]])
    Mp = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(pimg.astype(np.float32), Mp, (TW, TH), flags=cv2.INTER_CUBIC)
    mask = cv2.warpPerspective(np.ones((PH, PW), np.float32), Mp, (TW, TH))
    sh = np.roll(np.roll(cv2.GaussianBlur(mask, (0, 0), 14), 10, 0), 8, 1)
    img = box * (1 - 0.45 * sh[..., None])
    img = img * (1 - mask[..., None]) + warped * mask[..., None]
    yy, xx2 = np.mgrid[0:TH, 0:TW].astype(np.float32)
    vig = 1 - 0.4 * (((xx2 - TW * 0.5) / TW) ** 2 + ((yy - TH * 0.45) / TH) ** 2) * 2.2
    img *= vig[..., None] * np.array([1.0, 0.99, 0.95])                     # 台灯偏暖
    img = cv2.GaussianBlur(img, (0, 0), 0.8)
    img += np.random.default_rng(8).normal(0, 3.5, img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    ok, enc = cv2.imencode(".jpg", img[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 82])
    img = np.ascontiguousarray(cv2.imdecode(enc, cv2.IMREAD_COLOR)[..., ::-1])

    def to(x, y):
        v = Mp @ np.array([x * PW, y * PH, 1.0])
        return v[0] / v[2] / TW, v[1] / v[2] / TH
    eyes_t = []
    for (cx, cy, w, h, a) in eyes_p:
        X, Y = to(cx, cy)
        X2, _ = to(cx + w / 2, cy)
        _, Y2 = to(cx, cy + h / 2)
        eyes_t.append((X, Y, abs(X2 - X) * 2, abs(Y2 - Y) * 2, a + 1.5))
    return img, eyes_t, to, Mp


def main():
    s = Seg("s7")
    s.card(["纸箱底下，还压着一张寻人启事。"], hold=2.6)
    pimg, eyes_p, note_c = poster()
    cv2.imwrite(os.path.join(BUILD, "s7_poster.png"), pimg[..., ::-1])
    img, eyes_t, to, _ = on_cardboard(pimg, eyes_p, note_c)
    H, W = img.shape[:2]
    s.sound(sfx.rustle(0.9, 7, 0.25), at=s.t + 0.1)
    s.sound(A.lp(A.pink(int(24 * A.SR), 71), 400) * 0.03, at=s.t)
    title = to(0.5, 0.11)
    photo = to(0.5, 0.3)
    body = to(0.5, 0.56)
    note = to(*note_c)
    moves = [  # (时长, 起始取景, 结束取景)
        (4.5, (0.5, 0.52, 0.86), (0.5, 0.5, 0.8)),
        (5.0, (0.5, 0.5, 0.8), (photo[0], (title[1] + photo[1]) / 2, 0.42)),
        (7.5, (photo[0], (title[1] + photo[1]) / 2, 0.42), (body[0], body[1], 0.45)),
        (3.5, (body[0], body[1], 0.45), (note[0], note[1], 0.5)),
        (3.5, (note[0], note[1], 0.5), (note[0], note[1], 0.46)),      # 手写那一行要整句在画面里
    ]
    k_scale = SRC_W / OUT_SIZE[0]
    for (d, r0, r1) in moves:
        for fr, M in photo_shot(img, s.n(d), r0, r1, with_m=True):
            Msrc = (M * k_scale).astype(np.float64)
            fr = bars(fr.copy(), None, img.shape, Msrc, extra=[e + (False,) for e in eyes_t])
            s.put(fr)
    s.black(0.4)
    # 电线杆上贴满寻人启事（录像带④，摄像机素材）
    V = vhs_cam(72)
    s.sound(A.tape(sfx.wind(6.5, 72, 0.12) + sfx.cicadas(6.5, 73, 0.02), seed=72))
    n = s.n(6.5)
    p2 = AS.image("P2")
    for i, (src, M) in enumerate(shot(p2, n, (0.5, 0.42, 0.7), (0.5, 0.5, 0.5), seed=72, shake=1.0)):
        src = osd(src, "1994  8.23")
        tr = [0.95, 0.7, 0.4, 0.15][i] if i < 4 else 0.0
        s.put(bars(V.process(src, s.fi, tracking=tr), "P2", p2.shape, M))      # 启事上的照片也遮眼睛
    s.snow(0.5, seed=77)
    s.close()


if __name__ == "__main__":
    main()
