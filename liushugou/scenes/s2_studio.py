"""
段2（演播室部分）：主持人何平中近景，人名条「主持人 何平」，节目字幕。此时遮挡条是正的。
素材：assets/img/host.gif（6 帧嘴型，眼睛位置在 assets/meta.json 的 "host"）
配音：assets/audio/s2_主持人.*（6 句，每句之间停半秒以上；没有就用占位人声）
输出：out/s2_studio.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.seg import *

V = vhs_tv(13)
TVFX = lambda y: A.tv(y, seed=13)
RECT = (0.5, 0.4626, 1.0)          # 中近景（段10 会推得更近）
LINES = [
    ("何平", "观众朋友们，晚上好，欢迎收看《乡土奇闻》，我是何平。"),
    ("何平", "在我县西北部的山区，有一个叫柳树沟的小村子。"),
    ("何平", "今年夏天以来，村子里流传着一种说法：夜里走田坎，会碰到东西拦路问话。"),
    ("何平", "它问的，只有一句话。", 1.2),
    ("何平", "村里的老人说，这叫讨封。不管你怎么回答，都要出事。", 0.3),
    ("何平", "这究竟是封建迷信，还是另有隐情？本台记者小周，前往柳树沟进行了实地调查。"),
]


def studio_tone(d, seed=0):
    t = A.t_axis(d)
    hum = sum(np.sin(2 * np.pi * 50 * k * t) / k for k in (1, 2, 3)) * 0.004
    return A.tv(A.lp(A.pink(int(d * A.SR), seed), 300) * 0.015 + hum.astype(np.float32), seed=seed)


def main():
    s = Seg("s2_studio")
    s.talk("host", V, LINES, on={"何平"}, rect=RECT, lower=("主持人", "何平"), lower_range=(1.2, 6.5),
           sub="tv", head=0.8, tail=1.0, shake=0.12, seed=13, amb=lambda d: studio_tone(d, 14),
           vo="s2_主持人", f0=118, voice_fx=TVFX)
    s.close()


if __name__ == "__main__":
    main()     # 配音自动从 assets/audio/ 找；命令行参数（旧用法）忽略
