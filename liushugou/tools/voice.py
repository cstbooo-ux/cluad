"""
配音的音色处理：按角色变声（男声变女声、变老、压低/抬高一点），设置写在 assets/voices.json：
  {"秀英": {"预设": "男变女"}, "张婆婆": {"预设": "变老"}, "老刘": {"音高": 0.92, "音色": 0.96}}
  音高：基频倍数（1.75 ≈ 男变女）；音色：共振峰倍数（>1 声音变细变年轻，<1 变粗变老）；
  发抖：0~1，老人说话的颤音；气声：0~1，加一点漏气的沙哑。
没写的角色不处理。用 WORLD 声码器（pyworld）把音高和音色分开改，所以不会像简单变调那样变成唐老鸭。
"""
import os, json
import numpy as np
from tools.common import ASSETS
from tools import audio as A

CFG = os.path.join(ASSETS, "voices.json")
PRESETS = {
    "男变女": dict(音高=1.75, 音色=1.17),
    "男变老太太": dict(音高=1.5, 音色=1.12, 发抖=0.6, 气声=0.35),
    "变老": dict(音高=0.93, 音色=0.97, 发抖=0.6, 气声=0.35),
    "变年轻": dict(音高=1.08, 音色=1.05),
    "压低": dict(音高=0.88, 音色=0.95),
}


def role_cfg(role):
    """角色的变声参数；没设置返回 None"""
    if not os.path.exists(CFG):
        return None
    cfg = json.load(open(CFG, encoding="utf-8")).get(role)
    if not cfg:
        return None
    out = dict(PRESETS.get(cfg.get("预设"), {}))
    out.update({k: v for k, v in cfg.items() if k in ("音高", "音色", "发抖", "气声")})
    if all(out.get(k, d) == d for k, d in (("音高", 1), ("音色", 1), ("发抖", 0), ("气声", 0))):
        return None
    return out


def convert(y, 音高=1.0, 音色=1.0, 发抖=0.0, 气声=0.0, sr=A.SR, seed=0):
    """WORLD 分析 -> 改基频、按频率轴拉伸频谱包络（共振峰）、加颤音和气声 -> 合成"""
    import pyworld as pw
    if len(y) < sr * 0.05:
        return y
    x = y.astype(np.float64)
    fp = 5.0
    f0, t = pw.dio(x, sr, frame_period=fp)
    f0 = pw.stonemask(x, f0, t, sr)
    sp = pw.cheaptrick(x, f0, t, sr)
    ap = pw.d4c(x, f0, t, sr)
    f0 = f0 * 音高
    if 发抖:
        rng = np.random.default_rng(seed)
        tt = np.arange(len(f0)) * fp / 1000
        rate = 5.5 + 0.8 * np.sin(tt * 0.7)
        f0 = f0 * (1 + 0.035 * 发抖 * np.sin(2 * np.pi * np.cumsum(rate) * fp / 1000)
                   + 0.012 * 发抖 * rng.normal(0, 1, len(f0)))
    if 音色 != 1.0:
        n = sp.shape[1]
        src = np.clip(np.arange(n) / 音色, 0, n - 1)
        sp = np.stack([np.interp(src, np.arange(n), row) for row in sp])
    if 气声:
        ap = 1 - (1 - ap) * (1 - 0.55 * 气声)
    out = pw.synthesize(f0, np.ascontiguousarray(sp), np.ascontiguousarray(ap), sr, fp)
    out = out[:len(y)] if len(out) >= len(y) else np.pad(out, (0, len(y) - len(out)))
    r0, r1 = np.sqrt(np.mean(x ** 2)) + 1e-9, np.sqrt(np.mean(out ** 2)) + 1e-9
    return (out * r0 / r1).astype(np.float32)


def for_role(role, y, seed=0):
    """整段都是这个角色：按设置变声"""
    c = role_cfg(role)
    return convert(y, **c, seed=seed) if c else y


def by_lines(y, timed, start=0.0):
    """一个文件里有好几个角色：按每句的时间段分别变声，接缝处淡入淡出"""
    out = y.copy()
    fade = int(0.01 * A.SR)
    for k, (a, b, spk, _) in enumerate(timed):
        c = role_cfg(spk)
        if not c:
            continue
        i0, i1 = max(0, int((a - start - 0.06) * A.SR)), min(len(y), int((b - start + 0.12) * A.SR))
        if i1 - i0 < fade * 4:
            continue
        seg = convert(y[i0:i1], **c, seed=k)
        w = np.ones(i1 - i0, np.float32)
        w[:fade] = np.linspace(0, 1, fade)
        w[-fade:] = np.linspace(1, 0, fade)
        out[i0:i1] = out[i0:i1] * (1 - w) + seg * w
    return out
