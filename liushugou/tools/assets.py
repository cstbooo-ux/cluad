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

MOUTH_OPEN = [0.04, 0.14, 0.24, 0.32, 0.2, 0.09]   # 占位 GIF 每帧的张嘴程度
TURN_IDS = {"S3-3"}                               # 占位时做成"转头"的 GIF


def _turn(i):
    return (1 - min(1, i / 3)) * -1.2
PH_SIZE = (1200, 900)


def find(aid):
    for ext in ("gif", "png", "jpg", "jpeg", "webp"):
        hits = sorted(glob.glob(os.path.join(IMG_DIR, f"{aid}_*.{ext}")) +
                      glob.glob(os.path.join(IMG_DIR, f"{aid}.{ext}")))
        if hits:
            return hits[0]
    return None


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
        d.rounded_rectangle([x - R * 2.1, y + R * 1.2, x + R * 2.1, y + R * 6], radius=R * 0.8, fill=(118, 122, 130))
        d.ellipse([x - R, y - R, x + R, y + R * 1.05], fill=(150, 150, 156))
        for sx in (-1, 1):
            ex = x + sx * R * 0.38 + turn * R * 0.25
            d.ellipse([ex - R * 0.13, y - R * 0.2, ex + R * 0.13, y - R * 0.02], fill=(40, 40, 44))
        mh = max(1.5, mouth * R)
        d.ellipse([x - R * 0.28 + turn * R * 0.2, y + R * 0.48 - mh / 2, x + R * 0.28 + turn * R * 0.2,
                   y + R * 0.48 + mh / 2], fill=(70, 40, 44))
    f_big, f = font("sans", 84, 800), font("sans", 36, 500)
    tag = f"占位 {aid}" + ("（GIF）" if kind == "gif" else "")
    for (yy, txt, ff, col) in [(0.13, tag, f_big, (255, 214, 60)), (0.87, desc, f, (235, 235, 235))]:
        bb = d.textbbox((W / 2, yy * H), txt, font=ff, anchor="mm")
        d.rectangle([bb[0] - 24, bb[1] - 14, bb[2] + 24, bb[3] + 14], fill=(28, 30, 36))
        d.text((W / 2, yy * H), txt, font=ff, fill=col, anchor="mm")
    return np.asarray(im)


def is_placeholder(aid):
    return find(aid) is None


def image(aid):
    """单张图（GIF 取第一帧），RGB uint8"""
    p = find(aid)
    if p is None:
        return _placeholder(aid)
    im = Image.open(p)
    return np.asarray(im.convert("RGB"))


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
    m = _meta().get(aid)
    if find(aid) is not None:
        if m and frame is not None and "eyes_frames" in m:
            return [tuple(e) for e in m["eyes_frames"][frame]]
        if not m or "eyes" not in m:
            print(f"  ! {aid} 是真图但 meta.json 里还没有眼睛位置，先不加遮挡条")
            return []
        return [tuple(e) for e in m["eyes"]]
    W, H = PH_SIZE
    out = []
    tr = _turn(frame) if (aid in TURN_IDS and frame is not None) else 0.0
    for (cx, ty, r) in REG.get(aid, ("", "", []))[2]:
        R = r * H
        out.append(((cx * W + tr * R * 0.85) / W, (ty * H + R - R * 0.11) / H, R * 1.45 / W, R * 0.42 / H, 0.0))
    return out


def mouth_order(aid, n):
    """帧号按嘴张开程度从小到大排列"""
    m = _meta().get(aid, {})
    if find(aid) is not None:
        return m.get("mouth_order", list(range(n)))
    return list(np.argsort(MOUTH_OPEN[:n]))
