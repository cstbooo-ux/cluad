"""
段11：大喇叭③和结尾（录像带⑦「莫答应」）
T7 标签 -> 蓝屏 -> E1 天快黑的喇叭电线杆（推到喇叭）：广播③
  前两句正常（大喇叭）-> 电流声 -> 声音变了，语气平静：「李嬢嬢，你听得到不？」「你看我……像不像人？」
  -> 最后一句大喇叭效果突然没了，很干，像贴着摄像机说的：「你看我，像不像人？」
-> E2 村子夜景，摄像机往下掉 -> 黑屏 2 秒 -> 上传者字幕 -> 彩条，台标框里是「你看我像不像人」+ 1kHz -> 嘀声突然停，切黑
屏显：这盘带子的日期不详，摄像机时钟是复位状态（1990 1.1，12:00 一直闪）
配音：assets/audio/s11_广播.*（5 句，按顺序，每句之间停半秒以上；最后一句我会去掉喇叭效果）
没有 E1/E2 时先用段1 的喇叭和村子全景压暗调色（见 tools/assets.py 的 FALLBACK）。
输出：out/s11.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.seg import *
from tools import sfx
from scenes.s0 import ebu_bars

V = vhs_cam(111)
LINES = [
    ("广播", "喂，喂——各位村民注意了哈。再说一遍：夜里头不管哪个问你话，莫答应。"),
    ("广播", "屋头多了人，留副碗筷。喊门莫开。", 0.4),
    ("广播", "村东头老李家的……李嬢嬢，你听得到不？", 5.0),
    ("广播", "你看我……像不像人？", 2.2),
    ("广播", "你看我，像不像人？", 2.6),
]
CARD = [
    "那盘没贴标签的带子，\n录的是1994年9月16日晚上的回音县电视台。",
    "我找到了一位当年在县电视台工作过的人。\n他说，《乡土奇闻》第37期没有通过审核，\n从来没有播出过。",
    "注：转录的时候，自动打码软件在一部分人的脸上，\n没能找到眼睛的位置。",
    "这些画面里的遮挡条，是我后来手动加上的。",
    "我对了很多遍。",
    "它们的眼睛，确实不在那个位置。",
]


def dusk(img):
    """借来的白天图调成天快黑：压暗、偏蓝，天上留一点亮"""
    H, W = img.shape[:2]
    yy = np.linspace(0, 1, H)[:, None, None]
    sky = np.clip(1.0 - yy * 1.6, 0, 1)
    g = img.astype(np.float32) * (0.32 + 0.25 * sky) * np.array([0.82, 0.88, 1.12])
    g += sky * np.array([40, 22, 18])
    return np.clip(g, 0, 255).astype(np.uint8)


def night(img):
    g = img.astype(np.float32) * 0.16 * np.array([0.75, 0.85, 1.2])
    return np.clip(g, 0, 255).astype(np.uint8)


def clock(t):
    return "AM 12:00" if int(t * 2) % 2 == 0 else ""     # 复位的时钟一直闪


def main():
    s = Seg("s11")
    s.tape_start("T7")
    voice, timed, end = voice_track("s11_广播", LINES, start=1.6, babble_seed=110, f0=118)
    # 前四句过大喇叭，最后一句干声（贴着麦克风）
    cut = int((timed[4][0] - 0.25) * A.SR)
    speaker = A.loudspeaker(voice[:cut], seed=11, distance=1.2)
    dry = A.place(A.silence(0), voice[cut:] * 1.25, 0)
    # 第三句开始声音"变了"：更平、更近一点（占位时只是把音量压稳）
    a2 = int((timed[1][1] + 0.6) * A.SR)
    buzz_t = timed[1][1] + 1.2
    t_dry = timed[4][0] - 0.25
    t_drop = timed[4][1] + 0.35
    D_DROP = 2.6
    total = t_drop + D_DROP
    t0 = s.t
    amb = sfx.crickets(t_drop, 111, 0.05) + sfx.wind(t_drop, 112, 0.05)
    mix = A.place(A.silence(total), amb, 0)
    mix = A.place(mix, speaker, 0)
    # 电流声：滋滋
    bt = A.t_axis(2.4)
    buzz = (np.sign(np.sin(2 * np.pi * 100 * bt)) * 0.3 + A.white(len(bt), 113) * 0.5) * \
        (0.5 + 0.5 * (np.random.default_rng(3).random(len(bt)) > 0.6))
    buzz = A.loudspeaker(A.fade(A.bp(buzz.astype(np.float32), 200, 3000) * 0.4, 0.05, 0.2), seed=12, distance=1.2)
    mix = A.place(mix, buzz, buzz_t)
    mix = A.tape(mix, hiss=0.006, seed=111)
    mix[int(t_dry * A.SR):] *= 0.0                               # 最后一句：周围的声音一下子全没了
    mix = A.place(mix, A.tape(dry, hiss=0.003, seed=114), t_dry)
    s.sound(mix, at=t0)
    s.sound(sfx.handling(0.7), at=t0 + t_drop)

    e1 = AS.image("E1")
    if AS.is_fallback("E1"):
        e1 = dusk(e1)
    n = s.n(t_drop)
    rects = []
    for i in range(n):
        t = i / FPS
        k = np.clip(t / (timed[3][1] + 0.5), 0, 1)
        k = k * k * (3 - 2 * k)
        r0, r1 = (0.5, 0.5, 0.95), (0.39, 0.25, 0.42)
        rects.append((r0[0] + (r1[0] - r0[0]) * k, r0[1] + (r1[1] - r0[1]) * k,
                      np.exp(np.log(r0[2]) + (np.log(r1[2]) - np.log(r0[2])) * k)))
    for i, (src, M) in enumerate(shot(e1, n, None, seed=111, shake=1.0, rects=rects)):
        t = i / FPS
        src = osd(src, "1990  1. 1", clock(t))
        tr = [0.95, 0.7, 0.4, 0.15][i] if i < 4 else 0.0
        out = V.process(src, s.fi, tracking=tr)
        txt, _ = sub_at(timed, t)
        if txt:
            out = up_sub(out, txt)
        s.put(out)
    # 村子夜景，摄像机往下掉
    e2 = AS.image("E2")
    if AS.is_fallback("E2"):
        e2 = e2[:930]
    e2 = night(e2) if not AS.is_placeholder("E2") else (e2 * 0.5).astype(np.uint8)
    n = s.n(D_DROP)
    for i, (src, M) in enumerate(shot(e2, n, (0.5, 0.42, 0.8), seed=115, shake=0.6)):
        k = i / n
        if k > 0.35:                                            # 往下掉
            u = (k - 0.35) / 0.65
            Mf = cv2.getRotationMatrix2D((SRC_W / 2, SRC_H / 2), 40 * u ** 2, 1 + 0.6 * u)
            Mf[1, 2] -= 700 * u ** 2
            src = cv2.warpAffine(src, Mf, (SRC_W, SRC_H), borderValue=(0, 0, 0))
            src = cv2.blur(src, (1, 1 + int(50 * u)))
        src = osd(src, "1990  1. 1", clock(t_drop + i / FPS))
        s.put(V.process(src, s.fi, tracking=0.8 if k > 0.9 else 0.0))
    s.black(2.0)
    s.card(CARD, hold=3.6)
    # 彩条：台标框里的字换了
    bars_img = ebu_bars("你看我像不像人")
    vb = vhs_tv(116)
    d = 5.0
    s.sound(A.tape(A.tone(1000, d, 0.32), hiss=0.006, seed=116))
    for i in range(s.n(d)):
        tr = max(0.0, 0.9 - i / 14) if i < 14 else 0.0
        s.put(vb.process(bars_img, s.fi, tracking=tr))
    s.black(1.5)
    s.close()


if __name__ == "__main__":
    main()
