"""
眼部遮挡条（"上传者"在2019年加的隐私遮挡）。
遮挡条画在做旧之后、输出分辨率上，所以边缘是干净锐利的，和模糊的录像画面形成对比。

伪人设定：正常人的遮挡条盖得严严实实；伪人的遮挡条总是偏一点（offset 参数）。
"""
import numpy as np
import cv2


def track(frames, box, search=18):
    """
    frames: list of HxWx3 uint8；box: (x0,y0,x1,y1) 第0帧上眼部区域
    用模板匹配算出每帧相对第0帧的位移，返回 [(dx,dy), ...]
    """
    x0, y0, x1, y1 = box
    g0 = cv2.cvtColor(frames[0], cv2.COLOR_RGB2GRAY)
    tpl = g0[y0:y1, x0:x1]
    res = []
    for f in frames:
        g = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY)
        sx0, sy0 = max(0, x0 - search), max(0, y0 - search)
        area = g[sy0:y1 + search, sx0:x1 + search]
        m = cv2.matchTemplate(area, tpl, cv2.TM_CCOEFF_NORMED)
        _, _, _, loc = cv2.minMaxLoc(m)
        res.append((loc[0] + sx0 - x0, loc[1] + sy0 - y0))
    return res


def draw(frame, cx, cy, w, h, angle_deg=0.0, offset=(0, 0), color=(0, 0, 0)):
    """在输出帧上画一个（可旋转的）实心遮挡条。坐标单位：输出像素。"""
    rect = ((cx + offset[0], cy + offset[1]), (w, h), angle_deg)
    pts = cv2.boxPoints(rect).astype(np.int32)
    out = frame.copy()
    cv2.fillConvexPoly(out, pts, color, lineType=cv2.LINE_AA)
    return out
