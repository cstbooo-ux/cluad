"""
自动标注真图的眼睛位置和嘴型顺序，写进 assets/meta.json。
  python3 tools/auto_meta.py            # 只标 meta.json 里还没有 eyes 的素材
  python3 tools/auto_meta.py S3-2 W6    # 重新标指定的素材（覆盖它们的 eyes/eyes_frames/mouth_order）
  python3 tools/auto_meta.py --sheet    # 另外画一张核对图 build/check/meta_*.png

用 OpenCV 自带的 YuNet 人脸检测（模型 build/models/yunet.onnx，setup.sh 会下载）。
- 每帧检测 -> 跨帧跟踪同一个人 -> 个别帧没检到的用相邻帧补上，遮挡条就不会闪
- 人按从左到右排序（W1/W3 新郎在左；有特殊顺序的在 RULES 里写）
- 遮挡条：宽 = 2.1 倍两眼距离，高 = 0.55 倍，角度跟着两眼连线
- 嘴型：嘴角之间那块区域里暗的像素越多 = 嘴张得越大
自动标完以后人工改的键（fg、double 等）不会被覆盖。
"""
import os, sys, json
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import assets as AS
from tools.common import ROOT

MODEL = os.path.join(ROOT, "build", "models", "yunet.onnx")
MODEL_URL = ("https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
             "face_detection_yunet/face_detection_yunet_2023mar.onnx")

# 有人的素材
PEOPLE = ["S3-1", "S3-2", "S3-3", "S3-4", "S3-5", "W1", "W2", "W3", "W5", "W6", "W7", "W8", "W9",
          "P1", "P2", "N2", "N3", "H2", "H3"]
# 每个素材的特殊规则：
#   drop: 这些框里的脸不要（归一化 [x0, y0, x1, y1]），例如墙上年画里的娃娃
#   min_score: 低于这个分数的脸不要；talk: 是说话的 GIF，要算嘴型顺序
RULES = {
    "S3-1": dict(talk=True), "S3-2": dict(talk=True), "S3-3": dict(talk=True), "S3-4": dict(talk=True),
    "S3-5": dict(talk=True, drop=[[0.4, 0.0, 0.6, 0.3]], min_score=0.6),
    "N2": dict(talk=True), "N3": dict(talk=True), "H2": dict(talk=True),
    "P2": dict(min_score=0.85),       # 只要寻人启事上的照片，街上背对着的人不要
}


def ensure_model():
    if not os.path.exists(MODEL):
        os.makedirs(os.path.dirname(MODEL), exist_ok=True)
        os.system(f'curl -sSL --max-time 120 -o "{MODEL}" "{MODEL_URL}"')
    return MODEL


def detect(img, thr=0.55):
    """返回 [{box, pts(5x2), score}]，坐标归一化"""
    H, W = img.shape[:2]
    s = 2.0 if max(H, W) < 1000 else 1.0
    im = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    if s != 1.0:
        im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
    h, w = im.shape[:2]
    det = cv2.FaceDetectorYN.create(ensure_model(), "", (w, h), thr, 0.3, 5000)
    _, faces = det.detect(im)
    out = []
    for f in (faces if faces is not None else []):
        f = f.astype(float)
        out.append(dict(box=np.array([f[0] / w, f[1] / h, f[2] / w, f[3] / h]),
                        pts=np.array(f[4:14]).reshape(5, 2) / [w, h], score=f[14]))
    return out


def _center(d):
    b = d["box"]
    return np.array([b[0] + b[2] / 2, b[1] + b[3] / 2])


def track(per_frame, min_frac=0.5, min_score=0.7):
    """把每帧的脸连成轨迹；出现帧数太少或平均分太低的去掉；缺的帧用最近的一帧补"""
    n = len(per_frame)
    tracks = []
    for k, dets in enumerate(per_frame):
        used = set()
        for d in sorted(dets, key=lambda d: -d["score"]):
            best, bd = None, 1e9
            for ti, t in enumerate(tracks):
                if ti in used or k in t:
                    continue
                last = t[max(t)]
                dist = np.linalg.norm(_center(d) - _center(last)) / max(last["box"][2], 1e-3)
                if dist < 0.6 and dist < bd:
                    best, bd = ti, dist
            if best is None:
                tracks.append({k: d})
                used.add(len(tracks) - 1)
            else:
                tracks[best][k] = d
                used.add(best)
    keep = []
    for t in tracks:
        if len(t) < max(1, int(np.ceil(n * min_frac))):
            continue
        if np.mean([d["score"] for d in t.values()]) < min_score:
            continue
        full = [t[min(t, key=lambda j: abs(j - k))] for k in range(n)]
        keep.append(full)
    keep.sort(key=lambda tr: np.mean([_center(d)[0] for d in tr]))
    return keep


def bar(d, W, H):
    (rx, ry), (lx, ly) = d["pts"][0], d["pts"][1]
    dx, dy = (lx - rx) * W, (ly - ry) * H
    dist = np.hypot(dx, dy)
    bx, by, bwn, bhn = d["box"]
    cx, cy, ang = (rx + lx) / 2, (ry + ly) / 2, np.degrees(np.arctan2(dy, dx))
    if dist < 0.3 * bwn * W:          # 侧脸：眼睛关键点不准，改按脸框算（眼睛大约在脸框 37% 高度）
        cx = float(np.clip(cx, bx + bwn * 0.3, bx + bwn * 0.7))
        cy, ang = by + bhn * 0.37, float(np.clip(ang, -12, 12))
    bw = max(2.1 * dist, 0.85 * bwn * W)       # 侧脸时两眼距离变短，按脸框宽兜底
    bh = max(0.55 * dist, 0.2 * bhn * H)
    return [round(float(cx), 4), round(float(cy), 4),
            round(float(bw / W), 4), round(float(bh / H), 4), round(float(ang), 1)]


def openness(img, d):
    """嘴张开的程度：两个嘴角之间、上下各留一点的区域里，比脸暗很多的像素占比"""
    H, W = img.shape[:2]
    (mrx, mry), (mlx, mly) = d["pts"][3] * [W, H], d["pts"][4] * [W, H]
    eye_d = np.linalg.norm((d["pts"][1] - d["pts"][0]) * [W, H])
    cx, cy = (mrx + mlx) / 2, (mry + mly) / 2
    hw = max(abs(mlx - mrx) / 2 * 0.8, eye_d * 0.25)
    y0, y1 = int(cy - eye_d * 0.25), int(cy + eye_d * 0.45)
    x0, x1 = int(cx - hw), int(cx + hw)
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)
    reg = g[max(0, y0):y1, max(0, x0):x1]
    b = d["box"]
    face = g[int((b[1] + b[3] * 0.45) * H):int((b[1] + b[3] * 0.65) * H), int((b[0] + b[2] * 0.2) * W):int((b[0] + b[2] * 0.8) * W)]
    if reg.size == 0 or face.size == 0:
        return 0.0
    return float((reg < np.median(face) * 0.55).mean())


def annotate(aid):
    frames = AS.frames(aid)
    H, W = frames[0].shape[:2]
    rule = RULES.get(aid, {})
    per = []
    for f in frames:
        ds = [d for d in detect(f) if d["score"] >= rule.get("min_score", 0.6)]
        for (x0, y0, x1, y1) in rule.get("drop", []):
            ds = [d for d in ds if not (x0 <= _center(d)[0] <= x1 and y0 <= _center(d)[1] <= y1)]
        per.append(ds)
    trs = track(per, min_score=rule.get("min_score", 0.7))
    m = {"eyes": [bar(tr[0], W, H) for tr in trs]}
    if len(frames) > 1:
        m["eyes_frames"] = [[bar(tr[k], W, H) for tr in trs] for k in range(len(frames))]
    if rule.get("talk") and trs:
        op = [openness(frames[k], trs[0][k]) for k in range(len(frames))]
        m["mouth_order"] = [int(k) for k in np.argsort(op)]
        m["_张嘴"] = [round(o, 3) for o in op]
    print(f"  {aid}: {len(trs)} 人" + (f"，嘴型顺序 {m['mouth_order']}" if "mouth_order" in m else ""))
    return m


def sheet(aid, out):
    """核对图：每帧画上遮挡条框和序号"""
    frames = AS.frames(aid)
    tiles = []
    for k, f in enumerate(frames):
        img = f.copy()
        H, W = img.shape[:2]
        for j, (cx, cy, w, h, a) in enumerate(AS.eyes(aid, k if len(frames) > 1 else None)):
            pts = cv2.boxPoints(((cx * W, cy * H), (w * W, h * H), a)).astype(np.int32)
            cv2.fillConvexPoly(img, pts, (0, 0, 0))
            cv2.putText(img, str(j), (int(cx * W - w * W / 2), int(cy * H - h * H)), 0, max(0.4, W / 1600), (255, 255, 0),
                        max(1, W // 700))
        s = 480 / W
        tiles.append(cv2.resize(img, (480, int(H * s)), interpolation=cv2.INTER_AREA))
    hh = max(t.shape[0] for t in tiles)
    tiles = [np.pad(t, ((0, hh - t.shape[0]), (0, 0), (0, 0))) for t in tiles]
    rows = [np.hstack(tiles[i:i + 3] + [np.zeros_like(tiles[0])] * (3 - len(tiles[i:i + 3]))) for i in range(0, len(tiles), 3)]
    cv2.imwrite(out, cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    meta = AS._meta()
    todo = args or [a for a in PEOPLE if AS._find_own(a) and "eyes" not in meta.get(a, {})]
    print("自动标注：", " ".join(todo) or "（没有要标的）")
    for aid in todo:
        if not AS._find_own(aid):
            print(f"  {aid}: 没有图，跳过")
            continue
        m = meta.setdefault(aid, {})
        for k in ("eyes", "eyes_frames", "mouth_order", "_张嘴"):
            m.pop(k, None)
        m.update(annotate(aid))
    json.dump(meta, open(AS.META_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if "--sheet" in sys.argv:
        os.makedirs(os.path.join(ROOT, "build", "check"), exist_ok=True)
        for aid in todo:
            sheet(aid, os.path.join(ROOT, "build", "check", f"meta_{aid}.png"))


if __name__ == "__main__":
    main()
