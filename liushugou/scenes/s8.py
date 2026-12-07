"""
段8：调解录音（磁带，村委会调解李家的事，1994.8.10）
K1 磁带照片 -> 黑屏，只有上传者加的字幕（四川话一行，下面一行小字普通话）
配音：assets/audio/s8_调解.*（每句之间停半秒以上，最后「我是」只录一遍，代码复制成两个声音叠在一起）
输出：out/s8.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.seg import *
from tools import sfx

# (说话人, 四川话, 普通话[和四川话一样就写 None], 句前额外停顿)
LINES = [
    ("村主任", "好，录到起了哈。今天是八月十号，村委会调解李家的事情。秀英，你先说。",
     "好，在录了。今天是八月十号，村委会调解李家的事情。秀英，你先说。", 0),
    ("秀英", "我……我也不晓得咋个说。七月份办酒那天开始，屋头就有两个卫东。两个都说自己是卫东。",
     "我……我也不知道怎么说。七月份办酒席那天开始，家里就有两个卫东。两个都说自己是卫东。", 0.4),
    ("村主任", "你认不出来？", None, 0),
    ("秀英", "认不出来……娘也认不出来。我问他们小时候的事，两个都答得上。有一个……答得比卫东还清楚。卫东自己都记不得的事，他都记得。",
     "认不出来……妈也认不出来。我问他们小时候的事，两个都答得上。有一个……答得比卫东还清楚。卫东自己都不记得的事，他都记得。", 0.3),
    ("村主任", "那……另外那个，平时有啥子不一样没得？", "那……另外那个，平时有什么不一样吗？", 0.3),
    ("秀英", "……吃饭不用筷子。", None, 0.8),
    ("秀英", "晚上不睡觉，就坐在床边边上，看到我。", "晚上不睡觉，就坐在床边上，看着我。", 1.4),
    ("李嬢嬢", "秀英，莫说了……", "秀英，别说了……", 0.6),
    ("村主任", "李嬢嬢，你说呢？你自己的儿，你总认得到噻？", "李阿姨，你说呢？你自己的儿子，你总认得出来吧？", 0.4),
    ("李嬢嬢", "……我认得到。", "……我认得出来。", 2.6),
    ("李嬢嬢", "两个都是。", None, 1.5),
    ("村主任", "那这样，今天两个卫东都来了的。我问一句——哪个是卫东？", "那这样，今天两个卫东都来了。我问一句——哪个是卫东？", 1.2),
    ("两个声音同时", "我是。", None, 1.0),
]
F0 = {"村主任": 112, "秀英": 215, "李嬢嬢": 185, "两个声音同时": 128}
SILENCE_AFTER = 5.0


def two_line_sub(out, spk, d_txt, m_txt):
    h = out.shape[0]
    out = up_sub(out, f"{spk}：{d_txt}", y=h // 2 - 14, size=30)
    if m_txt and m_txt != d_txt:
        im = Image.fromarray(out)
        ImageDraw.Draw(im).text((out.shape[1] / 2, h // 2 + 30), m_txt, font=font("sans", 21, 400),
                                fill=(150, 150, 150), anchor="mm")
        out = np.asarray(im)
    return out


def main():
    s = Seg("s8")
    s.label("K1")
    lines = [(spk, d, pre) for (spk, d, m, pre) in LINES]
    vo, timed, end = voice_track("s8_调解", lines, start=1.2, babble_seed=80, f0=F0)
    # 最后一句「我是」：复制一份错开几毫秒叠上去，像两个人同时说
    a, b = timed[-1][0], timed[-1][1]
    seg = vo[int(a * A.SR):int((b + 0.2) * A.SR)].copy()
    vo = A.place(vo, seg * 0.9, a + 0.011)
    # 村委会办公室的混响 + 磁带
    room = np.convolve(vo, A.room_ir(0.45, seed=8), "full")[:len(vo)] * 0.25
    total = end + SILENCE_AFTER
    tape = A.place(A.silence(total), A.lp(vo + room, 5500), 0)
    tape = A.tape(tape, hiss=0.012, seed=81)
    t0 = s.t
    s.sound(sfx.click(), at=t0 + 0.05)                          # 按下放音键
    s.sound(A.lp(A.white(int(0.4 * A.SR), 82), 200) * 0.05, at=t0 + 0.1)
    s.sound(tape, at=t0 + 0.4)
    trans = {spk + d: m for (spk, d, m, pre) in LINES}
    n = s.n(total + 0.4)
    for i in range(n):
        t = i / FPS - 0.4
        out = np.zeros((s.size[1], s.size[0], 3), np.uint8)
        txt, spk = sub_at(timed, t)
        if txt:
            full = next(d for (a_, b_, sp, d) in timed if sp == spk and a_ <= t < b_ + 0.15)
            m_full = trans.get(spk + full)
            m_txt = None
            if m_full:                                  # 普通话按同样的标点切，取对应的一段
                dc = [c.rstrip("，") for c in chunks(full)]
                mc = [c.rstrip("，") for c in chunks(m_full)]
                idx = dc.index(txt) if txt in dc else 0
                m_txt = mc[min(idx, len(mc) - 1)] if len(mc) == len(dc) else m_full
            out = two_line_sub(out, spk, txt, m_txt)
        s.put(out)
    s.sound(sfx.click() * 1.6, at=s.t)                         # 咔哒，录音结束
    s.sound(sfx.handling(0.3), at=s.t + 0.02)
    s.black(2.0)
    s.close()


if __name__ == "__main__":
    main()
