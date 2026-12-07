"""
代码合成的环境声和音效（全部原创）。返回 float32 单声道 @ audio.SR
"""
import numpy as np
from tools import audio as A

SR = A.SR


def wind(dur, seed=0, amp=0.12):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = A.lp(A.pink(n, seed), 500)
    am = 0.5 + 0.5 * np.clip(np.sin(2 * np.pi * t / 5.7 + seed) + 0.3 * np.sin(2 * np.pi * t / 1.9), 0, None)
    return (x * am * amp).astype(np.float32)


def cicadas(dur, seed=0, amp=0.06):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = A.bp(A.white(n, seed), 4200, 7500)
    am = 0.55 + 0.45 * np.sin(2 * np.pi * 140 * t)
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * t / 7.3 + seed) * np.sin(2 * np.pi * t / 3.1)
    return (x * am * swell * amp).astype(np.float32)


def birds(dur, seed=0):
    rng = np.random.default_rng(seed)
    y = A.silence(dur)
    at = rng.uniform(0.3, 1.5)
    while at < dur - 0.5:
        f0 = rng.uniform(2600, 4200)
        for k in range(int(rng.integers(2, 6))):
            m = int(0.07 * SR)
            tt = np.arange(m) / SR
            f = f0 * (1 + 0.35 * np.sin(np.pi * tt / tt[-1]))
            ch = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / tt[-1]) ** 2
            y = A.place(y, ch.astype(np.float32), at + k * 0.11, rng.uniform(0.03, 0.08))
        at += rng.uniform(1.0, 3.5)
    return y[: int(dur * SR)]


def crickets(dur, seed=0, amp=0.05):
    rng = np.random.default_rng(seed)
    y = A.silence(dur)
    for c in range(3):
        f = rng.uniform(4200, 5200)
        per = rng.uniform(0.45, 0.7)
        at = rng.uniform(0, per)
        while at < dur - 0.2:
            for k in range(3):
                m = int(0.018 * SR)
                t = np.arange(m) / SR
                ch = np.sin(2 * np.pi * f * t) * np.sin(np.pi * t / t[-1])
                y = A.place(y, ch.astype(np.float32), at + k * 0.03, amp)
            at += per * rng.uniform(0.9, 1.1)
    return y[: int(dur * SR)]


def frog_croak(seed, pitch=650, pulses=5):
    rng = np.random.default_rng(seed)
    out = np.zeros(int(0.03 * SR * pulses + 0.1 * SR), np.float32)
    for k in range(pulses):
        m = int(0.022 * SR)
        t = np.arange(m) / SR
        f = pitch * rng.uniform(0.95, 1.05)
        p = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t) + 0.3 * rng.normal(0, 1, m)) * np.exp(-t * 90)
        i = int(k * 0.028 * SR)
        out[i:i + m] += p
    return A.bp(out, 300, 2500) * 0.5


def frogs(dur, seed=0, density=7.0):
    rng = np.random.default_rng(seed)
    y = A.silence(dur)
    for k in range(int(dur * density)):
        at = rng.uniform(0, max(0.01, dur - 0.3))
        dist = rng.uniform(0.15, 1.0)
        c = A.lp(frog_croak(seed * 100 + k, rng.uniform(450, 900), int(rng.integers(3, 8))), 1200 + 3000 * dist)
        y = A.place(y, c, at, dist * 0.5)
    return y[: int(dur * SR)]


def footstep(seed, amp=0.6):
    m = int(0.12 * SR)
    t = np.arange(m) / SR
    x = A.white(m, seed) * np.exp(-t * 35)
    return ((A.lp(x, 500) * 1.2 + A.bp(x, 1500, 5000) * 0.25) * amp).astype(np.float32)


def footsteps(dur, seed=0, period=0.56):
    y = A.silence(dur)
    t, k = 0.2, 0
    while t < dur - 0.15:
        y = A.place(y, footstep(seed * 50 + k), t, 0.9 if k % 2 else 0.75)
        t += period
        k += 1
    return y[: int(dur * SR)]


def rustle(dur, seed=0, amp=0.25):
    m = int(dur * SR)
    x = A.bp(A.white(m, seed), 1200, 7000)
    rng = np.random.default_rng(seed)
    grains = np.repeat(rng.random(int(dur * 60) + 1) ** 3, int(SR / 60) + 1)[:m]
    env = np.sin(np.pi * np.arange(m) / m)
    return (x * grains * env * amp).astype(np.float32)


def handling(amp=0.5):
    m = int(0.15 * SR)
    t = np.arange(m) / SR
    return (A.lp(A.white(m, 5), 300) * np.exp(-t * 30) * amp).astype(np.float32)


def thud(amp=0.9, seed=0):
    """摄像机摔到地上"""
    m = int(0.6 * SR)
    t = np.arange(m) / SR
    x = A.lp(A.white(m, seed), 250) * np.exp(-t * 9) * 2.0
    x += A.bp(A.white(m, seed + 1), 800, 4000) * np.exp(-t * 40) * 0.6
    x += np.sin(2 * np.pi * 55 * t) * np.exp(-t * 12)
    return (A.normalize(x, amp)).astype(np.float32)


def firecrackers(dur, seed=0):
    """一挂鞭炮"""
    rng = np.random.default_rng(seed)
    y = A.silence(dur)
    t = 0.0
    while t < dur - 0.1:
        m = int(0.05 * SR)
        tt = np.arange(m) / SR
        pop = A.white(m, int(t * 1000) + seed) * np.exp(-tt * rng.uniform(60, 140))
        y = A.place(y, A.hp(pop, 200), t, rng.uniform(0.3, 1.0))
        t += rng.exponential(0.045)
    return A.normalize(y, 0.8)


def crowd(dur, seed=0, amp=0.25):
    """嘈杂人声（占位：用滤波噪声模拟，等真的划拳录音来替换）"""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    y = A.bp(A.pink(n, seed), 250, 2500) * 0.4
    t = 0.0
    while t < dur - 0.4:
        L = rng.uniform(0.15, 0.5)
        m = int(L * SR)
        f0 = rng.uniform(140, 320)
        tt = np.arange(m) / SR
        ph = 2 * np.pi * np.cumsum(f0 * (1 + 0.15 * np.sin(2 * np.pi * rng.uniform(2, 6) * tt))) / SR
        v = sum(np.sin(k * ph) / k for k in range(1, 8)) * np.sin(np.pi * tt / L)
        y = A.place(y, A.bp(v.astype(np.float32), 300, 3000), t, rng.uniform(0.05, 0.2))
        t += rng.exponential(0.08)
    return (A.normalize(y[:n], 1.0) * amp).astype(np.float32)


def clink(seed=0, amp=0.15):
    rng = np.random.default_rng(seed)
    t = A.t_axis(0.5)
    y = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, d in
            [(rng.uniform(2800, 3400), 9), (rng.uniform(4300, 5200), 12), (rng.uniform(6500, 7500), 18)])
    return (y / 3 * amp).astype(np.float32)


def shutter():
    t = A.t_axis(0.12)
    y = A.bp(A.white(len(t), 9), 1500, 6000) * (np.exp(-t * 80) + 0.6 * np.exp(-np.abs(t - 0.06) * 120))
    return (y * 0.5).astype(np.float32)


def click():
    t = A.t_axis(0.05)
    return (A.bp(A.white(len(t), 4), 800, 5000) * np.exp(-t * 150) * 0.6).astype(np.float32)


def drone(dur, f=41.0, amp=0.35):
    tt = A.t_axis(dur)
    y = 0.5 * np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * f * 2.01 * tt) \
        + 0.04 * np.sin(2 * np.pi * 440 * tt) + 0.04 * np.sin(2 * np.pi * 446.5 * tt)
    return (y * (tt / tt[-1]) ** 1.5 * amp).astype(np.float32)
