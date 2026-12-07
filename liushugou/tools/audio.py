"""
音频工具：生成测试音、做旧（磁带/电视/大喇叭）滤镜。
所有函数输入输出都是 float32 单声道 numpy 数组，采样率 SR。
"""
import numpy as np
from scipy import signal
import subprocess
import wave

SR = 48000


def t_axis(dur):
    return np.arange(int(dur * SR)) / SR


def silence(dur):
    return np.zeros(int(dur * SR), np.float32)


def tone(freq=1000.0, dur=1.0, amp=0.25):
    return (amp * np.sin(2 * np.pi * freq * t_axis(dur))).astype(np.float32)


def fade(x, fin=0.005, fout=0.005):
    x = x.copy()
    a, b = int(fin * SR), int(fout * SR)
    if a:
        x[:a] *= np.linspace(0, 1, a)
    if b:
        x[-b:] *= np.linspace(1, 0, b)
    return x


def _sos(kind, f, order=4):
    return signal.butter(order, f, btype=kind, fs=SR, output="sos")


def hp(x, f, order=2):
    return signal.sosfilt(_sos("highpass", f, order), x).astype(np.float32)


def lp(x, f, order=2):
    return signal.sosfilt(_sos("lowpass", f, order), x).astype(np.float32)


def bp(x, f1, f2, order=2):
    return signal.sosfilt(_sos("bandpass", [f1, f2], order), x).astype(np.float32)


def pink(n, seed=0):
    rng = np.random.default_rng(seed)
    w = rng.normal(0, 1, n)
    b = [0.049922035, -0.095993537, 0.050612699, -0.004408786]
    a = [1, -2.494956002, 2.017265875, -0.522189400]
    p = signal.lfilter(b, a, w)
    return (p / (np.abs(p).max() + 1e-9)).astype(np.float32)


def white(n, seed=0):
    return np.random.default_rng(seed).uniform(-1, 1, n).astype(np.float32)


def wow_flutter(x, wow=0.0025, flutter=0.0006, seed=0):
    """磁带走带不稳：用时变延迟模拟音高轻微摇摆"""
    n = len(x)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    ph1, ph2 = rng.uniform(0, 6.28, 2)
    d = wow * np.sin(2 * np.pi * 0.55 * t + ph1) + flutter * np.sin(2 * np.pi * 9.0 * t + ph2)
    # d 是相对速度偏差，积分得到延迟（秒）
    delay = np.cumsum(d) / SR
    delay -= delay.min()
    idx = np.arange(n) - delay * SR
    return np.interp(idx, np.arange(n), x).astype(np.float32)


def tape(x, hiss=0.006, seed=0, wow=True):
    """录像带音轨：限带 + 轻微饱和 + 嘶嘶声 + 走带不稳"""
    y = hp(x, 70)
    y = lp(y, 9000, 4)
    y = np.tanh(y * 1.3) / 1.3
    if wow:
        y = wow_flutter(y, seed=seed)
    h = hp(white(len(y), seed + 1), 2500) * hiss + pink(len(y), seed + 2) * hiss * 0.6
    return (y + h).astype(np.float32)


def tv(x, seed=0):
    """电视节目音：压缩 + 限带 + 磁带"""
    y = hp(x, 90)
    y = lp(y, 11000, 2)
    y = compress(y, thresh=0.25, ratio=3.0)
    return tape(y, hiss=0.004, seed=seed)


def compress(x, thresh=0.3, ratio=3.0, att=0.005, rel=0.12):
    env = np.abs(x)
    a_att = np.exp(-1 / (att * SR))
    a_rel = np.exp(-1 / (rel * SR))
    e = signal.lfilter([1 - a_rel], [1, -a_rel], env)  # 近似包络
    gain = np.ones_like(e)
    over = e > thresh
    gain[over] = (thresh + (e[over] - thresh) / ratio) / e[over]
    y = x * gain
    return normalize(y, 0.9)


def room_ir(rt=1.2, seed=0, predelay=0.0):
    n = int(rt * SR)
    t = np.arange(n) / SR
    ir = white(n, seed) * np.exp(-6.9 * t / rt)
    ir = lp(ir, 5000)
    pd = np.zeros(int(predelay * SR), np.float32)
    ir = np.concatenate([pd, ir])
    ir[0] = 1.0
    return ir.astype(np.float32)


def loudspeaker(x, seed=0, distance=1.0):
    """
    村口大喇叭：铁皮号筒的窄频 + 共振 + 失真，
    再加上山谷里其他喇叭的回声和室外混响。
    distance: 越大越远（更多回声，更少直达声）
    """
    y = hp(x, 380, 4)
    y = lp(y, 4200, 4)
    # 号筒共振峰
    y = y + 0.9 * bp(y, 1300, 2100, 2) + 0.4 * bp(y, 2800, 3300, 2)
    y = y / (np.abs(y).max() + 1e-9)
    y = np.tanh(y * 3.2) * 0.8
    y = lp(y, 5000, 2)
    # 远处的其他喇叭：延迟回声
    out = np.copy(y) * (1.0 / distance)
    for dly, g in [(0.19, 0.42), (0.37, 0.28), (0.61, 0.17), (0.93, 0.09)]:
        k = int(dly * SR)
        e = np.zeros_like(y)
        e[k:] = y[:-k] * g
        out += lp(e, 2800)
    out = np.concatenate([out, np.zeros(int(1.5 * SR), np.float32)])
    wet = signal.fftconvolve(out, room_ir(1.6, seed, 0.03))[: len(out)]
    wet = wet / (np.abs(wet).max() + 1e-9)
    out = out / (np.abs(out).max() + 1e-9)
    mix = out * 0.75 + wet * 0.35
    return (mix / (np.abs(mix).max() + 1e-9) * 0.8).astype(np.float32)


def normalize(x, peak=0.9):
    return (x / (np.abs(x).max() + 1e-9) * peak).astype(np.float32)


def place(dst, src, at, gain=1.0):
    """把 src 混入 dst 的 at 秒处（自动加长）"""
    i = int(at * SR)
    need = i + len(src)
    if need > len(dst):
        dst = np.concatenate([dst, np.zeros(need - len(dst), np.float32)])
    dst[i:i + len(src)] += src * gain
    return dst


def load(path):
    """任意音频 -> 单声道 float32 @SR（用 ffmpeg 解码）"""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1",
                          "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def save(path, x):
    x = np.clip(x, -1, 1)
    pcm = (x * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
