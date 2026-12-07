"""
段4：县志（上传者在县图书馆用手机拍的照片，干净不做旧）
整本书页用代码生成：竖排繁体、界栏、版心、圈点、发黄纸张、虫蛀、水渍，再"拍"成手机照片。
输出：out/s4.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.seg import *
from tools import sfx

INK = (28, 24, 22)
RIGHT_PAGE = [  # (文字, 句读位置[在第几个字后面画圈])
    ("回音縣志卷之十二", []),
    ("\u3000雜記", []),
    ("光緒二十三年夏大水壞田廬無算", [7, 9, 14]),
    ("宣統元年東鄉有牛產犢兩首三日死", [4, 12, 15]),
    ("民國二十六年秋柳樹溝一夕戶增十七口問之皆曰本家人形貌言語無異月餘復減十七口不知所之",
     [17, 24, 30, 32, 37, 41]),
    ("民國二十八年旱", [7]),
    ("民國三十年夏蝗", [7]),
]
LEFT_PAGE = [
    ("民國三十三年秋大疫死者甚眾", [7, 9, 13]),
    ("民國三十五年夏雹大如雞卵壞禾稼", [7, 12, 15]),
    ("民國三十七年冬縣西有虎傷人", [7, 13]),
]
KEY_ENTRY = 4   # RIGHT_PAGE 里"柳树沟"那一条


def paper(w, h, seed):
    rng = np.random.default_rng(seed)
    base = np.array([226, 207, 164], np.float32)
    low = cv2.resize(rng.normal(0, 1, (h // 60, w // 60)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    fib = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 1.2)
    img = base[None, None, :] * (1 + 0.05 * low[..., None]) + 9 * fib[..., None]
    # 边缘更黄更暗
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    edge = np.minimum.reduce([xx, w - xx, yy, h - yy]) / 90
    img *= (0.82 + 0.18 * np.clip(edge, 0, 1))[..., None] * np.array([1.0, 0.97, 0.9])
    # 霉点
    for _ in range(45):
        x, y, r = rng.integers(0, w), rng.integers(0, h), rng.uniform(2, 9)
        cv2.circle(img, (int(x), int(y)), int(r), (196, 168, 120), -1, cv2.LINE_AA)
    img = cv2.GaussianBlur(img, (0, 0), 0.8)
    # 水渍：一圈不规则的深色环
    cx, cy, R = w * 0.72, h * 0.83, w * 0.22
    ring = np.zeros((h, w), np.float32)
    ang = np.linspace(0, 2 * np.pi, 80)
    rr = R * (1 + 0.12 * np.sin(ang * 3 + 1) + 0.06 * rng.normal(0, 1, 80))
    pts = np.stack([cx + rr * np.cos(ang), cy + rr * np.sin(ang)], 1).astype(np.int32)
    cv2.polylines(ring, [pts], True, 1.0, 10, cv2.LINE_AA)
    ring = cv2.GaussianBlur(ring, (0, 0), 6)
    img *= (1 - 0.18 * ring)[..., None]
    return np.clip(img, 0, 255).astype(np.uint8)


def wormholes(img, seed, n=6):
    rng = np.random.default_rng(seed)
    h, w = img.shape[:2]
    for _ in range(n):
        x, y = rng.integers(w * 0.1, w * 0.9), rng.integers(h * 0.1, h * 0.9)
        pts = []
        for _k in range(int(rng.integers(3, 7))):
            pts.append((int(x), int(y)))
            x += rng.normal(0, 7); y += rng.normal(0, 7)
        for p in pts:
            cv2.circle(img, p, int(rng.uniform(3, 6)), (62, 50, 38), -1, cv2.LINE_AA)
    return img


def make_page(cols, seed, ncols=10, chars=21, W=1300, H=1800, layers=False):
    """一个半叶：外框（文武边）+ 界栏 + 竖排文字。每条另起一列，超长自动换列。
    返回图片和 {(条目号, 字号): (x, y)}；layers=True 时不画纸，返回 (墨迹层, 朱笔层) 代替图片"""
    base = None if layers else paper(W, H, seed)
    ink = Image.new("L", (W, H), 0)          # 墨迹层：255 = 全黑
    red = Image.new("L", (W, H), 0)          # 朱笔圈点层
    d, dr = ImageDraw.Draw(ink), ImageDraw.Draw(red)
    x0, y0, x1, y1 = 110, 150, W - 110, H - 170
    d.rectangle([x0 - 14, y0 - 14, x1 + 14, y1 + 14], outline=230, width=9)
    d.rectangle([x0, y0, x1, y1], outline=200, width=2)
    cw = (x1 - x0) / ncols
    for k in range(1, ncols):
        d.line([(x0 + k * cw, y0), (x0 + k * cw, y1)], fill=170, width=2)
    ch = (y1 - y0) / chars
    f = font("serif", int(cw * 0.72), 600)
    pos = {}
    colk = 0
    for c, (text, marks) in enumerate(cols):
        row = 0
        for j, chh in enumerate(text):
            if row >= chars:
                colk += 1
                row = 0
            col_x = x1 - (colk + 0.5) * cw     # 从右往左
            cy = y0 + (row + 0.5) * ch
            if chh != "\u3000":
                d.text((col_x, cy), chh, font=f, fill=255, anchor="mm")
            pos[(c, j)] = (col_x, cy)
            if (j + 1) in marks:
                dr.ellipse([col_x + cw * 0.3, cy + ch * 0.26, col_x + cw * 0.45, cy + ch * 0.41],
                           outline=255, width=3)
            row += 1
        colk += 1
    rng = np.random.default_rng(seed + 9)
    m = np.asarray(ink).astype(np.float32) / 255
    m = cv2.GaussianBlur(m, (0, 0), 0.9) * 0.8 + cv2.GaussianBlur(m, (0, 0), 2.2) * 0.25
    patchy = cv2.resize(rng.uniform(0.78, 1.0, (H // 18, W // 18)).astype(np.float32), (W, H))
    m = np.clip(m * patchy, 0, 0.93)[..., None]
    r = cv2.GaussianBlur(np.asarray(red).astype(np.float32) / 255, (0, 0), 1.0)[..., None] * 0.8
    if layers:
        return (m[..., 0], r[..., 0]), pos, (x0, y0, x1, y1, cw, ch)
    out = base * (1 - m) + np.array(INK, np.float32) * m
    out = out * (1 - r) + np.array([168, 40, 28], np.float32) * r
    out = wormholes(np.clip(out, 0, 255).astype(np.uint8), seed + 3)
    return out, pos, (x0, y0, x1, y1, cw, ch)


# X1 真图（摊开的空白书）上两页的四个角（左上、右上、右下、左下），归一化
X1_LEFT = [(0.077, 0.069), (0.44, 0.067), (0.445, 0.9), (0.05, 0.896)]
X1_RIGHT = [(0.45, 0.063), (0.80, 0.069), (0.85, 0.904), (0.452, 0.904)]


def book_photo_x1():
    """有 X1 真图时：把墨迹和朱笔圈点按透视"印"到照片里的两页纸上"""
    photo = AS.image("X1")
    photo = cv2.resize(photo, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC).astype(np.float32)   # 推近时字还清楚
    TH, TW = photo.shape[:2]
    PW, PH = 1060, 1800                                   # 照片里的页面比较瘦长
    out = photo
    shade = cv2.GaussianBlur(photo.mean(2), (0, 0), 25) / 200.0     # 纸面明暗，墨色跟着变
    key = None
    for cols, seed, quad in ((LEFT_PAGE, 12, X1_LEFT), (RIGHT_PAGE, 11, X1_RIGHT)):
        (m, r), pos, _ = make_page(cols, seed, W=PW, H=PH, layers=True)
        src = np.float32([[0, 0], [PW, 0], [PW, PH], [0, PH]])
        dst = np.float32([[x * TW, y * TH] for x, y in quad])
        Mp = cv2.getPerspectiveTransform(src, dst)
        mw = cv2.warpPerspective(m, Mp, (TW, TH), flags=cv2.INTER_AREA)[..., None]
        rw = cv2.warpPerspective(r, Mp, (TW, TH), flags=cv2.INTER_AREA)[..., None]
        ink = np.array(INK, np.float32) * np.clip(shade, 0.6, 1.3)[..., None]
        out = out * (1 - mw * 0.95) + ink * mw * 0.95
        out = out * (1 - rw) + np.array([168, 40, 28], np.float32) * np.clip(shade, 0.6, 1.2)[..., None] * rw
        if cols is RIGHT_PAGE:
            def to_photo(x, y, Mp=Mp):
                v = Mp @ np.array([x, y, 1.0])
                return v[0] / v[2] / TW, v[1] / v[2] / TH
            key = [to_photo(*pos[(KEY_ENTRY, j)]) for j in range(len(RIGHT_PAGE[KEY_ENTRY][0]))]
    out = cv2.GaussianBlur(out, (0, 0), 0.7)
    out += np.random.default_rng(7).normal(0, 2.5, out.shape)
    img = np.clip(out, 0, 255).astype(np.uint8)
    ok, enc = cv2.imencode(".jpg", img[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 85])
    return np.ascontiguousarray(cv2.imdecode(enc, cv2.IMREAD_COLOR)[..., ::-1]), key


def book_photo():
    """左右两个半叶摊开在图书馆木桌上，用手机斜着拍"""
    if not AS.is_placeholder("X1"):
        return book_photo_x1()
    right, pos, geo = make_page(RIGHT_PAGE, 11)
    left, _, _ = make_page(LEFT_PAGE, 12)
    PH, PW = 1150, int(1150 * 1300 / 1800)
    right = cv2.resize(right, (PW, PH), interpolation=cv2.INTER_AREA)
    left = cv2.resize(left, (PW, PH), interpolation=cv2.INTER_AREA)
    book = np.concatenate([left, right], 1).astype(np.float32)
    # 书缝阴影
    xx = np.arange(book.shape[1], dtype=np.float32)
    gut = np.exp(-((xx - PW) / 45) ** 2)
    book *= (1 - 0.45 * gut)[None, :, None]
    # 桌面
    TW, TH = 2400, 1800
    rng = np.random.default_rng(5)
    grain = cv2.resize(rng.normal(0, 1, (TH // 2, 30)).astype(np.float32), (TW, TH), interpolation=cv2.INTER_CUBIC)
    table = np.array([92, 58, 34], np.float32)[None, None, :] * (1 + 0.12 * grain[..., None])
    table += cv2.GaussianBlur(rng.normal(0, 6, (TH, TW)).astype(np.float32), (0, 0), 1.5)[..., None]
    # 书放到桌上，透视（近大远小，略微旋转）
    bh, bw = book.shape[:2]
    src = np.float32([[0, 0], [bw, 0], [bw, bh], [0, bh]])
    dst = np.float32([[400, 260], [2050, 300], [2160, 1640], [300, 1600]])
    Mp = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(book, Mp, (TW, TH), flags=cv2.INTER_CUBIC)
    mask = cv2.warpPerspective(np.ones((bh, bw), np.float32), Mp, (TW, TH))
    shadow = cv2.GaussianBlur(cv2.warpPerspective(np.ones((bh, bw), np.float32), Mp, (TW, TH)), (0, 0), 25)
    shadow = np.roll(np.roll(shadow, 18, 0), 14, 1)
    img = table * (1 - 0.5 * shadow[..., None])
    img = img * (1 - mask[..., None]) + warped * mask[..., None]
    # 日光灯从上方照，四角暗
    yy, xx = np.mgrid[0:TH, 0:TW].astype(np.float32)
    vig = 1 - 0.35 * (((xx - TW * 0.5) / TW) ** 2 + ((yy - TH * 0.4) / TH) ** 2) * 2.2
    img *= vig[..., None] * np.array([1.0, 1.0, 1.04])
    # 手机拍照：轻微模糊 + 噪点 + JPEG
    img = cv2.GaussianBlur(img, (0, 0), 0.9)
    img += np.random.default_rng(7).normal(0, 3.5, img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    ok, enc = cv2.imencode(".jpg", img[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 82])
    img = cv2.imdecode(enc, cv2.IMREAD_COLOR)[..., ::-1]

    # "柳树沟"那条的位置换算到照片坐标
    def to_photo(x, y):
        x, y = x * PW / 1300 + PW, y * PH / 1800
        v = Mp @ np.array([x, y, 1.0])
        return v[0] / v[2] / TW, v[1] / v[2] / TH
    key = [to_photo(*pos[(KEY_ENTRY, j)]) for j in range(len(RIGHT_PAGE[KEY_ENTRY][0]))]
    return np.ascontiguousarray(img), key


def main():
    img, key = book_photo()
    cv2.imwrite(os.path.join(BUILD, "s4_book.jpg"), img[..., ::-1])
    s = Seg("s4")
    room = A.lp(A.pink(int(30 * A.SR), 3), 400) * 0.04 + A.tone(100, 30, 0.004)
    s.sound(room)
    s.sound(sfx.rustle(0.8, 4, 0.2), at=0.2)
    # 1) 整本书，上传者字幕
    n1 = s.n(4.5)
    for i, fr in enumerate(photo_shot(img, n1, (0.5, 0.5, 0.92), (0.52, 0.5, 0.84))):
        a = min(1, i / 10)
        fr = (fr * a).astype(np.uint8)
        if i > 8:
            fr = up_sub(fr, "我在县图书馆查到了这一条。")
        s.put(fr)
    # 2) 慢慢推到"柳树沟"那条（两列）
    kx = np.mean([k[0] for k in key]); ky = np.mean([k[1] for k in key])
    n2 = s.n(9.0)
    for fr in photo_shot(img, n2, (0.52, 0.5, 0.84), (kx, ky, 0.3)):
        s.put(fr)
    # 3) 停在"復減十七口不知所之"上
    tail = key[-9:]   # 復減十七口不知所之
    tx = np.mean([k[0] for k in tail]); ty = np.mean([k[1] for k in tail])
    n3 = s.n(4.0)
    for fr in photo_shot(img, n3, (kx, ky, 0.3), (tx, ty, 0.2)):
        s.put(fr)
    n4 = s.n(3.0)
    for fr in photo_shot(img, n4, (tx, ty, 0.2), (tx, ty, 0.19)):
        s.put(fr)
    s.close()


if __name__ == "__main__":
    main()
