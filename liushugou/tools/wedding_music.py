"""
婚庆录像里的电子琴《婚礼进行曲》（瓦格纳《罗恩格林》婚礼合唱的旋律，1850 年作品，公版）。
音色、伴奏、编配全部代码合成：方波风琴 + 自动伴奏（低音、和弦、鼓机），再过一遍磁带。

    from tools.wedding_music import march
    x = march(dur=30, part="full")    # 从头开始，到 dur 秒淡出
    y = march(part="ending")         # 只要最后一句和收尾和弦
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from tools import audio as A
from tools.jingle import mf, env_adsr, saw

SR = A.SR
BPM = 84

# 旋律：(起始拍, 时值拍, MIDI)
G4, A4, B4, C5, D5, E5, F5, G5 = 67, 69, 71, 72, 74, 76, 77, 79
PHRASES = [
    [(1, G4), (1.5, C5), (0.5, C5), (3, C5)],
    [(1, G4), (1.5, D5), (0.5, B4), (3, C5)],
    [(1, G4), (1.5, C5), (0.5, F5), (2, F5), (1, E5), (1, D5), (1, C5), (1, B4), (1, C5), (3, D5)],
    [(1, G4), (1.5, C5), (0.5, G5), (2, G5), (1, E5), (1, C5), (1, A4), (1, C5), (1, B4), (3, C5)],
]
# 和弦：(起始拍, 结束拍, [音])，按整首（38 拍）排
C, F, G7, G, Am, Csus = [48, 52, 55], [53, 57, 60], [43, 47, 50, 53], [43, 47, 50], [45, 48, 52], [48, 53, 55]
CHORDS = [(1, 6, C), (6, 7, C), (7, 9, G7), (9, 12, C), (12, 13, C), (13, 17, F), (17, 19, C), (19, 21, G7),
          (21, 22, C), (22, 25, G), (25, 26, G7), (26, 30, C), (30, 31, C), (31, 32, Am), (32, 33, F),
          (33, 34, G), (34, 35, G7), (35, 38, C)]


def _melody():
    out, b = [], 0.0
    for ph in PHRASES:
        for (d, m) in ph:
            out.append((b, d, m))
            b += d
    return out, b


def organ(m, dur, amp=0.2):
    """电子琴音色：方波 + 一点锯齿，带颤音"""
    f = mf(m)
    t = A.t_axis(dur)
    vib = 1 + 0.006 * np.clip((t - 0.2) / 0.25, 0, 1) * np.sin(2 * np.pi * 5.2 * t)   # 轻微颤音
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    y = sum(np.sin(k * ph) / k for k in range(1, 16, 2) if f * k < SR * 0.45) * 0.7
    y = y + sum(np.sin(2 * k * ph) / k for k in range(1, 8)) * 0.12
    y = A.lp(y, 3800)
    return (y * env_adsr(len(y), 0.012, 0.15, 0.75, 0.08) * amp).astype(np.float32)


def strings(notes, dur, amp=0.06):
    y = sum(saw(mf(m + 12), dur, detune=dt, nh=14) for m in notes for dt in (-0.003, 0.003))
    y = A.lp(y, 2500)
    return (y / (np.abs(y).max() + 1e-9) * env_adsr(len(y), 0.15, 0.2, 0.8, 0.2) * amp).astype(np.float32)


def bassnote(m, dur, amp=0.28):
    t = A.t_axis(dur)
    y = np.sin(2 * np.pi * mf(m) * t) + 0.25 * np.sin(4 * np.pi * mf(m) * t)
    return (y * env_adsr(len(y), 0.005, 0.2, 0.5, 0.05) * amp).astype(np.float32)


def kick(amp=0.45):
    t = A.t_axis(0.25)
    f = 50 + 90 * np.exp(-t * 30)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14) * amp).astype(np.float32)


def hat(seed, amp=0.05):
    t = A.t_axis(0.05)
    return (A.hp(A.white(len(t), seed), 7000) * np.exp(-t * 90) * amp).astype(np.float32)


def render(beat0=0.0, beat1=None):
    """把第 beat0 拍到 beat1 拍渲染出来（不加磁带效果）"""
    mel, total = _melody()
    beat1 = total if beat1 is None else beat1
    spb = 60.0 / BPM
    dur = (beat1 - beat0) * spb + 1.5
    y = A.silence(dur)
    for (b, d, m) in mel:
        if beat0 <= b < beat1:
            y = A.place(y, organ(m, d * spb * 0.95), (b - beat0) * spb)
            y = A.place(y, organ(m - 12, d * spb * 0.95, 0.07), (b - beat0) * spb)
    for (b0, b1, notes) in CHORDS:
        if b1 <= beat0 or b0 >= beat1:
            continue
        s0, s1 = max(b0, beat0), min(b1, beat1)
        y = A.place(y, strings(notes, (s1 - s0) * spb + (0.6 if s1 >= total else 0.05)), (s0 - beat0) * spb)
        bb = s0
        while bb < s1 - 1e-6:           # 自动伴奏：每拍一下，低音根音/五音交替，反拍和弦
            k = int(round(bb))
            root = notes[0] - 12
            y = A.place(y, bassnote(root if k % 2 else root + 7, spb * 0.9), (bb - beat0) * spb)
            y = A.place(y, kick(0.4 if k % 2 else 0.25), (bb - beat0) * spb)
            ch = sum(organ(m, spb * 0.35, 0.05) for m in notes)
            y = A.place(y, ch, (bb + 0.5 - beat0) * spb)
            y = A.place(y, hat(k), (bb + 0.5 - beat0) * spb)
            bb += 1
    return y


def march(dur=None, part="full", seed=3):
    """part="full"：从头开始；"ending"：只要最后一句。dur 给了就截到这么长并淡出"""
    _, total = _melody()
    if part == "ending":
        y = render(25, total)
    else:
        y = render(0, total)
    if dur is not None:
        y = y[: int(dur * SR)]
        y = A.fade(y, 0.01, 1.5)
    y = A.normalize(y, 0.55)
    return A.tape(y, hiss=0.004, seed=seed)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(__file__)), "build", "march.wav")
    A.save(out, march())
    print("wrote", out)
