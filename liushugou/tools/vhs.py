"""
录像带做旧流水线。

所有画面先在 768x576（4:3 方像素）的"干净源"上合成，
再经过 VHS 处理（降到单场 720x288 -> 亮度/色度带宽限制 -> 噪声 -> 行抖动 -> 磁头切换噪声），
最后放大到输出分辨率。

用法（作为库）：
    from tools.vhs import VHS
    v = VHS(seed=1)
    out = v.process(src_rgb_uint8, frame_index, tracking=0.0)
"""
import numpy as np
import cv2

SRC_W, SRC_H = 768, 576
FIELD_W, FIELD_H = 720, 288


def _blur_h(img, sigma):
    if sigma <= 0:
        return img
    k = int(sigma * 6) | 1
    return cv2.GaussianBlur(img, (k, 1), sigmaX=sigma, sigmaY=0.001)


def _blur_v(img, sigma):
    if sigma <= 0:
        return img
    k = int(sigma * 6) | 1
    return cv2.GaussianBlur(img, (1, k), sigmaX=0.001, sigmaY=sigma)


def _shift_h(img, dx):
    m = np.float32([[1, 0, dx], [0, 1, 0]])
    return cv2.warpAffine(img, m, (img.shape[1], img.shape[0]),
                          flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


class VHS:
    def __init__(self, seed=0, out_size=(960, 720), noise=1.0, jitter=1.0,
                 chroma=1.0, sat=0.85, head_switch=True, warm=True):
        self.seed = seed
        self.out_size = out_size
        self.noise = noise
        self.jitter = jitter
        self.chroma = chroma
        self.sat = sat
        self.head_switch = head_switch
        self.warm = warm
        ys, xs = np.mgrid[0:FIELD_H, 0:FIELD_W].astype(np.float32)
        self._xs, self._ys = xs, ys

    def process(self, src, fi, tracking=0.0, noise=None, jitter=None):
        """src: HxWx3 uint8 RGB（任意分辨率，按 4:3 处理）；fi: 帧号；tracking: 0~1 跟踪失调强度"""
        rng = np.random.default_rng((self.seed * 1000003 + fi) & 0xFFFFFFFF)
        nz = self.noise if noise is None else noise
        jt = self.jitter if jitter is None else jitter

        x = src.astype(np.float32) / 255.0
        x = cv2.resize(x, (FIELD_W, FIELD_H), interpolation=cv2.INTER_AREA)
        R, G, B = x[..., 0], x[..., 1], x[..., 2]
        Y = 0.299 * R + 0.587 * G + 0.114 * B
        U = -0.14713 * R - 0.28886 * G + 0.436 * B
        V = 0.615 * R - 0.51499 * G - 0.10001 * B

        # --- 亮度：带宽限制 + 边缘增强振铃（VHS 特有的右侧白边）
        Y = _blur_h(Y, 1.5)
        ring = Y - _blur_h(Y, 3.5)
        Y = Y + 0.55 * _shift_h(ring, 1.5)

        # --- 色度：严重模糊、右移、降饱和
        U = _blur_v(_blur_h(U, 7.0 * self.chroma), 0.8)
        V = _blur_v(_blur_h(V, 7.0 * self.chroma), 0.8)
        U = _shift_h(U, 3.0 * self.chroma) * self.sat
        V = _shift_h(V, 3.5 * self.chroma) * self.sat
        # 色度噪声（低频横条）
        cn_w = max(4, FIELD_W // 30)
        cu = cv2.resize(rng.normal(0, 1, (FIELD_H, cn_w)).astype(np.float32), (FIELD_W, FIELD_H))
        cv_ = cv2.resize(rng.normal(0, 1, (FIELD_H, cn_w)).astype(np.float32), (FIELD_W, FIELD_H))
        U += cu * 0.018 * nz
        V += cv_ * 0.018 * nz

        # --- 亮度噪声：横向拉长的颗粒 + 细颗粒
        streak = cv2.resize(rng.normal(0, 1, (FIELD_H, FIELD_W // 3)).astype(np.float32), (FIELD_W, FIELD_H))
        fine = rng.normal(0, 1, (FIELD_H, FIELD_W)).astype(np.float32)
        # 暗部噪声更明显
        dark = 1.0 + 0.8 * (1.0 - np.clip(Y, 0, 1))
        Y += (streak * 0.022 + fine * 0.010) * nz * dark

        # --- 掉磁（白色短横线）
        n_drop = rng.poisson(0.7 * nz)
        for _ in range(n_drop):
            r = rng.integers(0, FIELD_H)
            x0 = rng.integers(0, FIELD_W)
            ln = rng.integers(15, 140)
            x1 = min(FIELD_W, x0 + ln)
            prof = np.linspace(1, 0.2, x1 - x0) * rng.uniform(0.5, 0.9)
            Y[r, x0:x1] = np.maximum(Y[r, x0:x1], prof)

        # --- 影调：抬黑、高光泛光、轻微暖色
        Y = 0.065 + 0.885 * np.clip(Y, -0.05, 1.1)
        bloom = cv2.GaussianBlur(np.clip(Y - 0.72, 0, None), (0, 0), 5)
        Y = Y + bloom * 0.6

        # --- 行抖动（时基误差）
        rows = np.arange(FIELD_H, dtype=np.float32)
        off = 0.45 * np.sin(2 * np.pi * (rows / FIELD_H * 1.7 + fi * 0.021))
        off += 0.35 * np.sin(2 * np.pi * (rows / FIELD_H * 0.4 - fi * 0.007))
        off += rng.normal(0, 0.18, FIELD_H)
        off += rng.normal(0, 0.35)  # 整帧轻微左右晃
        top = np.clip(10 - rows, 0, None)
        off += (top ** 1.6) * 0.35 * (1 + 0.4 * np.sin(fi * 0.3))  # 顶部拖尾
        off *= jt

        extraY = np.zeros_like(Y)
        if self.head_switch:
            hb = 5
            off[-hb:] += 18 + rng.normal(0, 4) + np.arange(hb) * 3
            extraY[-hb:, :] += rng.normal(0, 0.12, (hb, FIELD_W)).astype(np.float32)

        # --- 跟踪失调噪声带
        if tracking > 0:
            band_h = int(10 + 40 * tracking)
            pos = int((fi * (5 + 9 * tracking) + self.seed * 37) % (FIELD_H + band_h)) - band_h
            for r in range(max(0, pos), min(FIELD_H, pos + band_h)):
                d = 1 - abs((r - pos) / band_h * 2 - 1)
                off[r] += rng.normal(0, 22 * tracking * d) + 30 * tracking * d
                extraY[r, :] += (rng.normal(0, 0.35, FIELD_W) * tracking * d).astype(np.float32)
                extraY[r, :] += 0.25 * tracking * d
            if tracking > 0.6:
                # 严重时整帧色度不稳
                U *= rng.uniform(0.3, 1.0)
                V *= rng.uniform(0.3, 1.0)

        Y = Y + extraY
        map_x = (self._xs - off[:, None]).astype(np.float32)
        Y = cv2.remap(Y, map_x, self._ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.03)
        U = cv2.remap(U, map_x, self._ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        V = cv2.remap(V, map_x, self._ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)

        R = Y + 1.13983 * V
        G = Y - 0.39465 * U - 0.58060 * V
        B = Y + 2.03211 * U
        out = np.stack([R, G, B], -1)
        if self.warm:
            out *= np.array([1.03, 1.0, 0.94], np.float32)
        out = np.clip(out, 0, 1)
        out = cv2.resize(out, self.out_size, interpolation=cv2.INTER_LINEAR)
        return (out * 255 + 0.5).astype(np.uint8)


def snow(fi, size=(960, 720), seed=0, level=1.0):
    """无信号雪花"""
    rng = np.random.default_rng(seed * 7919 + fi)
    w, h = FIELD_W, FIELD_H
    n = rng.random((h, w // 2)).astype(np.float32)
    n = cv2.resize(n, (w, h), interpolation=cv2.INTER_LINEAR)
    n = n ** 1.4
    # 滚动的暗带
    rows = np.arange(h, dtype=np.float32)
    band = 0.75 + 0.25 * np.sin(2 * np.pi * (rows / h * 1.0 + fi * 0.09))
    n *= band[:, None] * level
    n = cv2.resize(n, size, interpolation=cv2.INTER_LINEAR)
    out = np.repeat(n[..., None], 3, -1)
    return (np.clip(out, 0, 1) * 255).astype(np.uint8)
