"""
《乡土奇闻》片头曲（原创，代码合成）。约 12 秒，和 scenes/title 的画面节点对齐：
  0.8/1.4/2.0/2.6 每个字飞入（呼啸声），落定时一声铃；3.6 冲击（铜管+定音鼓+镲）
  4.3 高光扫过（铃声琶音）；之后小调旋律 Am-F-G-E-Am，10.6 起淡出
python3 tools/jingle.py build/jingle.wav
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from scipy import signal
from tools import audio as A

SR = A.SR
TOTAL = 12.0


def mf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env_adsr(n, a=0.01, d=0.1, s=0.7, r=0.2):
    t = np.arange(n) / SR
    dur = n / SR
    e = np.where(t < a, t / a, np.where(t < a + d, 1 - (1 - s) * (t - a) / d, s))
    rel = np.clip((dur - t) / r, 0, 1)
    return (e * rel).astype(np.float32)


def saw(f, dur, detune=0.0, nh=24):
    t = A.t_axis(dur)
    y = np.zeros_like(t)
    for k in range(1, nh + 1):
        if f * k > SR / 2 * 0.9:
            break
        y += np.sin(2 * np.pi * f * (1 + detune) * k * t) / k
    return y.astype(np.float32)


def square(f, dur, vib=0.0):
    t = A.t_axis(dur)
    ph = 2 * np.pi * f * t
    if vib:
        vibenv = np.clip((t - 0.15) / 0.2, 0, 1)
        ph += vib * vibenv * np.sin(2 * np.pi * 5.5 * t) / 5.5 * f * 0.012 * 2 * np.pi
    y = np.zeros_like(t)
    for k in range(1, 16, 2):
        if f * k > SR / 2 * 0.9:
            break
        y += np.sin(k * ph) / k
    return y.astype(np.float32)


def bell(f, dur=2.2, amp=0.5):
    t = A.t_axis(dur)
    idx = 5.5 * np.exp(-t * 3.0)
    mod = np.sin(2 * np.pi * f * 3.5 * t)
    y = np.sin(2 * np.pi * f * t + idx * mod) * np.exp(-t * 2.2)
    y += 0.3 * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t * 4)
    return A.fade(y.astype(np.float32) * amp, 0.002, 0.05)


def pad(notes, dur, amp=0.18):
    y = np.zeros(int(dur * SR), np.float32)
    for m in notes:
        for dt in (-0.004, 0.0, 0.005):
            y += saw(mf(m), dur, dt, nh=18)
    y = A.lp(y, 1800, 2)
    y *= env_adsr(len(y), a=0.35, d=0.3, s=0.85, r=0.5)
    return y / (np.abs(y).max() + 1e-9) * amp


def brass(notes, dur, amp=0.45):
    y = np.zeros(int(dur * SR), np.float32)
    for m in notes:
        y += saw(mf(m), dur, 0.002) + saw(mf(m), dur, -0.003)
    # 滤波包络：先亮后暗
    n = len(y)
    out = np.zeros_like(y)
    blk = 480
    zi = None
    for i in range(0, n, blk):
        tt = i / SR
        fc = 700 + 4200 * np.exp(-tt * 3.5)
        sos = signal.butter(2, fc, fs=SR, output="sos")
        if zi is None:
            zi = signal.sosfilt_zi(sos) * 0
        seg, zi = signal.sosfilt(sos, y[i:i + blk], zi=zi)
        out[i:i + blk] = seg
    out *= env_adsr(n, a=0.02, d=0.25, s=0.6, r=0.4)
    return out / (np.abs(out).max() + 1e-9) * amp


def lead(m, dur, amp=0.22):
    y = square(mf(m), dur, vib=1.0)
    y = A.lp(y, 3500, 2)
    y *= env_adsr(len(y), a=0.02, d=0.15, s=0.75, r=min(0.15, dur * 0.4))
    return y / (np.abs(y).max() + 1e-9) * amp


def bass(m, dur, amp=0.35):
    t = A.t_axis(dur)
    f = mf(m)
    y = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t)
    y *= env_adsr(len(y), a=0.01, d=0.2, s=0.8, r=0.1)
    return (y * amp).astype(np.float32)


def whoosh(dur=1.1, amp=0.35, seed=0):
    n = int(dur * SR)
    x = A.white(n, seed)
    out = np.zeros_like(x)
    blk = 480
    zi = None
    for i in range(0, n, blk):
        k = i / n
        fc = 250 * (18 ** k)
        sos = signal.butter(2, [fc * 0.7, min(fc * 1.5, SR / 2 - 100)], btype="bandpass", fs=SR, output="sos")
        if zi is None:
            zi = signal.sosfilt_zi(sos) * 0
        seg, zi = signal.sosfilt(sos, x[i:i + blk], zi=zi)
        out[i:i + blk] = seg
    t = np.arange(n) / n
    e = np.sin(np.pi * t ** 1.4) ** 2
    return (out * e / (np.abs(out).max() + 1e-9) * amp).astype(np.float32)


def boom(amp=0.8):
    t = A.t_axis(1.8)
    f = 48 + 60 * np.exp(-t * 18)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t * 2.6)
    y += A.lp(A.white(len(t), 3), 900) * np.exp(-t * 25) * 0.6
    return (y * amp).astype(np.float32)


def crash(amp=0.25):
    t = A.t_axis(3.0)
    y = A.hp(A.white(len(t), 4), 5000, 2) * np.exp(-t * 1.6)
    return (y * amp).astype(np.float32)


def snare_roll(dur, amp=0.18):
    n = int(dur * SR)
    y = np.zeros(n, np.float32)
    rate = 22
    for k in range(int(dur * rate)):
        i = int(k / rate * SR)
        hit = A.bp(A.white(int(0.05 * SR), 10 + k), 900, 6000) * np.exp(-np.arange(int(0.05 * SR)) / SR * 60)
        g = (k / (dur * rate)) ** 2
        y[i:i + len(hit)] += hit[: max(0, min(len(hit), n - i))] * g
    return y * amp


def main(out):
    mix = A.silence(TOTAL + 2)
    P = lambda x, at, g=1.0: A.place(mix, x, at, g)

    # 开头：低音铺垫
    mix = P(pad([45, 52, 57, 59], 3.7, 0.12), 0.0)
    mix = P(bass(33, 3.6, 0.25), 0.0)

    # 四个字飞入
    for i, s in enumerate([0.8, 1.4, 2.0, 2.6]):
        mix = P(whoosh(1.05, 0.3, seed=20 + i), s)
        mix = P(bell(mf([69, 72, 76, 81][i]), 1.8, 0.28), s + 1.0)
    mix = P(snare_roll(1.0, 0.2), 2.6)

    # 冲击
    IMP = 3.6
    mix = P(boom(0.85), IMP)
    mix = P(crash(0.22), IMP)
    mix = P(brass([57, 60, 64, 69], 1.6, 0.42), IMP)

    # 高光扫过：铃声琶音
    for k, m in enumerate([81, 84, 88, 93, 96]):
        mix = P(bell(mf(m), 1.6, 0.12), 4.3 + k * 0.09)

    # 和声进行 + 旋律
    chords = [(3.6, [45, 52, 57, 60, 64], 33), (5.4, [41, 48, 53, 57, 60], 29),
              (7.2, [43, 50, 55, 59, 62], 31), (8.4, [40, 47, 52, 56, 59], 28),
              (9.6, [45, 52, 57, 60, 64], 33)]
    for i, (st, notes, b) in enumerate(chords):
        en = chords[i + 1][0] if i + 1 < len(chords) else TOTAL
        mix = P(pad(notes, en - st + 0.4, 0.16), st)
        mix = P(bass(b, en - st, 0.28), st)
    q = 0.45
    melody = [  # (开始, 音, 时值)
        (4.05, 76, q), (4.5, 81, q), (4.95, 84, q * 1.5), (5.62, 83, q * 0.5 + 0.1),
        (5.85, 81, q), (6.3, 77, q), (6.75, 72, q),
        (7.2, 74, q), (7.65, 79, q), (8.1, 83, q * 0.65),
        (8.4, 80, q), (8.85, 83, q), (9.3, 76, q * 0.6),
        (9.6, 81, 1.9),
    ]
    for st, m, d in melody:
        mix = P(lead(m, d, 0.2), st)
        mix = P(lead(m - 12, d, 0.07), st)
    mix = P(bell(mf(81), 2.4, 0.25), 9.6)
    mix = P(boom(0.4), 9.6)

    mix = mix[: int(TOTAL * SR)]
    # 混响
    wet = signal.fftconvolve(mix, A.room_ir(2.2, 7, 0.02))[: len(mix)]
    mix = A.normalize(mix) * 0.8 + A.normalize(wet) * 0.3
    # 淡出
    t = np.arange(len(mix)) / SR
    mix *= np.clip((11.7 - t) / 1.1, 0, 1)
    mix = A.normalize(mix, 0.85)
    mix = A.tv(mix, seed=5)
    A.save(out, mix)
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "build/jingle.wav")
