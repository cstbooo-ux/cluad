"""
县电视台的垫乐（原创，代码合成）：
  weather(dur)  天气预报背景音乐：90 年代轻音乐味道，电钢琴和弦 + 贝斯 + 鼓机 + 长笛似的旋律
  waiting(dur)  「技术原因 节目暂时中断」时放的等待音乐：慢的八音盒琶音 + 铺底，磁带有点走音
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from tools import audio as A
from tools.jingle import mf, env_adsr, pad, bass

SR = A.SR


def epiano(m, dur, amp=0.2):
    """FM 电钢琴"""
    t = A.t_axis(dur)
    f = mf(m)
    idx = 1.6 * np.exp(-t * 4.0) + 0.25
    y = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t)) * np.exp(-t * 1.3)
    y += 0.12 * np.sin(2 * np.pi * f * 14 * t) * np.exp(-t * 30)       # 敲击的"叮"
    return A.fade(y.astype(np.float32) * amp, 0.003, 0.08)


def flute(m, dur, amp=0.16):
    t = A.t_axis(dur)
    f = mf(m)
    vib = np.clip((t - 0.2) / 0.3, 0, 1) * 0.006 * np.sin(2 * np.pi * 5.2 * t)
    ph = 2 * np.pi * f * np.cumsum(1 + vib) / SR
    y = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.05 * np.sin(3 * ph)
    y += A.bp(A.white(len(t), int(m * 7)), f * 0.8, f * 2.5) * 0.08     # 气声
    y *= env_adsr(len(t), a=0.06, d=0.1, s=0.85, r=min(0.25, dur * 0.4))
    return (y * amp).astype(np.float32)


def kick(amp=0.5):
    t = A.t_axis(0.25)
    f = 50 + 70 * np.exp(-t * 30)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14)
    return (y * amp).astype(np.float32)


def hat(seed, amp=0.06):
    n = int(0.06 * SR)
    y = A.hp(A.white(n, seed), 7000) * np.exp(-np.arange(n) / SR * 60)
    return (y * amp).astype(np.float32)


def weather(dur, seed=0):
    """Fmaj7 - Em7 - Dm7 - G7sus，每小节 2.5 秒（96 拍/分）"""
    bar = 2.5
    beat = bar / 4
    chords = [(65, 69, 72, 76), (64, 67, 71, 74), (62, 65, 69, 72), (67, 72, 74, 77)]
    roots = [41, 40, 38, 43]
    # 旋律（原创）：每小节 (拍位置, 音, 长度拍数)
    mel = [[(0, 81, 1.5), (1.5, 79, 0.5), (2, 76, 2)],
           [(0, 79, 1), (1, 76, 1), (2, 74, 1.5), (3.5, 71, 0.5)],
           [(0, 72, 1.5), (1.5, 74, 0.5), (2, 77, 1), (3, 76, 1)],
           [(0, 74, 3), (3, 72, 1)]]
    y = A.silence(dur + 3)
    nb = int(np.ceil(dur / bar))
    for b in range(nb):
        t0 = b * bar
        k = b % 4
        for i, m in enumerate(chords[k]):                      # 和弦分两下弹
            for st in (0, 2.5):
                y = A.place(y, epiano(m, beat * 1.6, 0.075), t0 + st * beat + i * 0.012)
        y = A.place(y, A.lp(bass(roots[k], beat * 1.8, 0.22), 900), t0)
        y = A.place(y, A.lp(bass(roots[k] + 7, beat * 0.9, 0.16), 900), t0 + 2.5 * beat)
        for q in range(4):
            y = A.place(y, kick(0.22), t0 + q * beat) if q in (0, 2) else y
            for h in (0, 0.5):
                y = A.place(y, hat(seed + b * 8 + q * 2 + int(h * 2), 0.035 if h else 0.05), t0 + (q + h) * beat)
        for (p, m, ln) in mel[k]:
            y = A.place(y, flute(m, ln * beat * 0.95), t0 + p * beat)
    y = y[:int(dur * SR)]
    return A.normalize(y, 0.5)


def waiting(dur, seed=0):
    """慢的八音盒：Am - Dm/F - E 循环，每小节 3.2 秒，磁带有点走音"""
    bar = 3.2
    seq = [(57, [69, 72, 76, 72, 81, 76]), (53, [65, 69, 74, 69, 77, 74]),
           (52, [64, 68, 71, 68, 76, 71]), (57, [69, 72, 76, 79, 81, 76])]
    y = A.silence(dur + 4)
    nb = int(np.ceil(dur / bar))
    for b in range(nb):
        root, arp = seq[b % 4]
        t0 = b * bar
        y = A.place(y, pad([root, root + 7, root + 12], bar + 0.6, 0.05), t0)
        for i, m in enumerate(arp):
            t = A.t_axis(1.4)
            f = mf(m + 12)
            box = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t * 6)) * np.exp(-t * 3)
            y = A.place(y, A.fade(box.astype(np.float32) * 0.13, 0.002, 0.05), t0 + i * bar / 6)
    y = A.wow_flutter(y[:int(dur * SR)], wow=0.006, flutter=0.0012, seed=seed)
    return A.normalize(A.lp(y, 5000), 0.45)


if __name__ == "__main__":
    import sys
    A.save(sys.argv[1] if len(sys.argv) > 1 else "build/weather.wav",
           np.concatenate([weather(10.0), A.silence(0.5), waiting(10.0)]))
