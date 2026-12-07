"""
段10：演播室结尾（录像带⑥「结尾 重录」）
T6 标签 -> 蓝屏 -> 雪花 -> H2 何平近景正常播报（节目字幕）-> H3 笑容僵住盯着镜头 8 秒 ->
「观众朋友……你看我……」（嘴不动，字幕是上传者加的）-> 雪花硬切
何平这一段的遮挡条全程偏一点（段2 里是正的）。
没有 H2/H3 时先用段2 的主持人 GIF 推近（见 tools/assets.py 的 FALLBACK）。
配音：assets/audio/s10_何平.*（正常播报两句）、s10_何平_结尾.*（「观众朋友……」「你看我……」）
输出：out/s10.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.seg import *
from tools import sfx

V = vhs_tv(101)
TVFX = lambda y: A.tv(y, seed=101)
RECT = (0.5, 0.37, 0.64)          # 比段2 推得更近
LINES = [
    ("何平", "以上就是本台记者在柳树沟的调查。经过多方走访，我们认为，所谓讨封，不过是一种流传已久的民间传说，"
             "加上夏季夜间田间光线昏暗，村民在紧张情绪下产生的错觉。我们也在这里提醒广大农村观众：相信科学，破除迷信。"),
    ("何平", "感谢收看本期《乡土奇闻》，我们下期再见。"),
]
END_LINES = [("何平", "观众朋友……", 8.0), ("何平", "你看我……", 2.4)]


def studio_tone(d, seed=0):
    t = A.t_axis(d)
    hum = sum(np.sin(2 * np.pi * 50 * k * t) / k for k in (1, 2, 3)) * 0.004
    return A.tv(A.lp(A.pink(int(d * A.SR), seed), 300) * 0.015 + hum.astype(np.float32), seed=seed)


def main():
    s = Seg("s10")
    s.tape_start("T6")
    s.snow(0.6, seed=10)
    s.talk("H2", V, LINES, on={"何平"}, rect=RECT, fake=(0,), sub="tv", head=0.7, tail=0.5, shake=0.12,
           seed=10, amb=lambda d: studio_tone(d, 102), vo="s10_何平", f0=118, voice_fx=TVFX)

    # H3：笑容固定住，一动不动；最后两句话嘴也不动
    frames = AS.frames("H3")
    order = AS.mouth_order("H3", len(frames))
    fi_ = order[1] if len(frames) > 1 else 0          # 借用 GIF 时取一张微微张嘴的
    img = frames[fi_]
    voice, timed, end = voice_track("s10_何平_结尾", END_LINES, start=0.0, babble_seed=104, f0=112)
    dur = end + 0.5
    s.sound(studio_tone(dur, 103))
    s.sound(TVFX(voice))
    n = s.n(dur)
    for i, (src, M) in enumerate(shot(img, n, RECT, seed=11, shake=0.0)):
        out = V.process(src, s.fi)
        out = bars(out, "H3", img.shape, M, fake=(0,), frame=fi_)
        txt, _ = sub_at(timed, i / FPS)
        if txt:
            out = up_sub(out, txt)
        s.put(out)
    s.snow(1.2, seed=105)
    s.close()


if __name__ == "__main__":
    main()
