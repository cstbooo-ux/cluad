"""
段6：大喇叭②（录像带④，摄像机素材，1994.8.23 黄昏）
T4 标签 -> 蓝屏 -> B3 黄昏村子远处小人影 -> B1 八仙桌多一副碗筷 -> B2 闩上的木门 -> B4 两件一样的白衬衫
广播配音：assets/audio/s6_广播.*（没有就用占位人声）。镜头长度会按配音自动拉伸。
输出：out/s6.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.seg import *
from tools import sfx

V = vhs_cam(61)
DATE = "1994  8.23"
P = 1.6   # 广播里的"停顿"
LINES = [
    ("广播", "喂，喂——各位村民注意了哈。"),
    ("广播", "……这几天，有些人屋头多了人。", P),
    ("广播", "屋头要是多了人，莫问他是哪个，也莫撵他走。", P),
    ("广播", "该吃饭吃饭，晚上照常给他留一副碗筷。"),
    ("广播", "还有，晚上不管哪个喊门，哪怕是你屋头的人，都莫开。", P),
    ("广播", "等到天亮再说。"),
    ("广播", "……再说一遍，莫答应。", P + 0.6),
]
VO_START = 1.6
# (素材, 基准时长, 起始取景, 结束取景, 室内?)
SHOTS = [
    ("B3", 11.0, (0.5, 0.5, 0.95), (0.6, 0.55, 0.55), False),
    ("B1", 11.0, (0.5, 0.45, 0.9), (0.42, 0.55, 0.6), True),
    ("B2", 9.5, (0.5, 0.5, 0.8), (0.5, 0.5, 0.74), True),
    ("B4", 9.0, (0.45, 0.45, 0.85), (0.55, 0.42, 0.7), False),
]


def main():
    s = Seg("s6")
    s.tape_start("T4")
    vo, timed, vo_end = voice_track("s6_广播", LINES, start=VO_START, babble_seed=6, f0=118)
    base = sum(x[1] for x in SHOTS)
    stretch = max(1.0, (vo_end + 2.0) / base)
    t0 = s.t
    durs = [x[1] * stretch for x in SHOTS]
    total = sum(durs)
    # 声音：广播（室外是大喇叭，室内再闷一点小一点），黄昏的虫鸣和风
    outside = A.loudspeaker(vo, seed=6, distance=1.4)
    inside = A.lp(outside, 1100) * 0.55
    amb_out = sfx.crickets(total, 61, 0.05) + sfx.wind(total, 62, 0.06) + sfx.frogs(total, 63, 3.0) * 0.3
    amb_in = A.lp(amb_out, 900) * 0.5 + A.lp(A.pink(int(total * A.SR), 64), 200) * 0.02
    mix = A.silence(total)
    tt = 0.0
    for (aid, d, r0, r1, indoor), dd in zip(SHOTS, durs):
        a, b = int(tt * A.SR), int((tt + dd) * A.SR)
        seg = (inside if indoor else outside)[a:b]
        seg = A.place(A.silence(dd), seg, 0) + (amb_in if indoor else amb_out)[a:b]
        mix = A.place(mix, A.fade(seg, 0.01, 0.01), tt)
        tt += dd
    s.sound(A.tape(mix, hiss=0.005, seed=61), at=t0)
    for k in range(1, len(SHOTS)):
        s.sound(sfx.handling(0.4), at=t0 + sum(durs[:k]))

    for k, ((aid, d, r0, r1, indoor), dd) in enumerate(zip(SHOTS, durs)):
        img = AS.image(aid)
        n = s.n(dd)
        st = s.t - t0
        for i, (src, M) in enumerate(shot(img, n, r0, r1, seed=60 + k * 7, shake=1.0)):
            src = osd(src, DATE)
            tr = [0.95, 0.7, 0.4, 0.15][i] if i < 4 else 0.0      # 开机跳帧
            out = V.process(src, s.fi, tracking=tr)
            txt, _ = sub_at(timed, st + i / FPS)
            if txt:
                out = up_sub(out, txt)
            s.put(out)
    s.snow(0.7, seed=66)
    s.close()


if __name__ == "__main__":
    main()
