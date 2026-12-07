"""
段9：记者夜拍（录像带⑤「勿播」，摄像机素材）
9-1 夜里 1994.8.29 PM 11:47：N1a 跟着手电走田坎 -> 蛙声突然全停 -> N1b 手电扫到倒伏的稻子 ->
    田里的声音问「像不像人」-> N2 小周回头笑 -> 「像！咋不像！」-> 摄像机掉地上，歪着，完全没声音 -> 雪花
9-2 第二天 1994.8.30 AM 9:15：N3 小周在田坎边补拍串场，说完一直对着镜头笑 8 秒（遮挡条偏）
配音：assets/audio/s9_夜拍.*（9-1 全部台词，按顺序，每句之间停半秒以上）、s9_补拍.*（9-2）
输出：out/s9.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.seg import *
from tools import sfx

V = vhs_cam(91, night=True)
VD = vhs_cam(92)
NIGHT = "1994  8.29"
LINES = [
    ("小周", "老刘，跟紧点哈。你怕啥子嘛。"),
    ("老刘", "我怕啥子，我是怕把机器摔了。"),
    ("小周", "就是这一截田坎。婆婆说的就是这儿。", 0.8),
    ("小周", "……咋个青蛙都不叫了。", 3.2),             # 前面：蛙声停了，大家愣住
    ("田里的声音", "同志。", 4.6),                     # 前面：手电扫向水田，很长的安静
    ("田里的声音", "同志，你看我，像不像人？", 2.2),
    ("小周", "老刘你莫吓我哦！", 1.2),
    ("老刘", "……不是我。", 0.9),
    ("小周", "像！咋不像！", 1.6),
]
F0 = {"小周": 138, "老刘": 108, "田里的声音": 150}
DAY_LINE = ("小周", "观众朋友，昨天晚上，我们在柳树沟的田坎上蹲守了一夜，什么都没有发现。"
                    "所谓讨封，很可能只是村民之间以讹传讹，加上夜间光线昏暗产生的错觉。")


def torch(img, cx, cy, r, amb=0.28, dark=False):
    """手电光：中间亮，四周黑；占位图（灰的）整体再压暗模拟夜里"""
    H, W = img.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - cx) / r) ** 2 + ((yy - cy) / (r * 0.8)) ** 2)
    spot = np.clip(1.15 - d ** 2 * 0.9, 0, 1.15)
    g = amb + (1 - amb) * spot
    out = img.astype(np.float32) * g[..., None]
    if dark:
        out = out * 0.6 * np.array([0.85, 0.9, 1.0])
    out = out * np.array([1.0, 0.97, 0.86])                    # 手电偏黄
    return np.clip(out, 0, 255).astype(np.uint8)


def breathing(dur, seed=0, rate=0.42, amp=0.06):
    rng = np.random.default_rng(seed)
    y = A.silence(dur)
    t = rng.uniform(0, 0.5)
    while t < dur - 0.6:
        L = rng.uniform(0.5, 0.8)
        m = int(L * A.SR)
        e = np.sin(np.pi * np.arange(m) / m) ** 2
        y = A.place(y, A.bp(A.white(m, int(t * 100) + seed), 400, 2200) * e * amp, t)
        t += 1 / rate * rng.uniform(0.8, 1.2) / 2
    return y


def main():
    s = Seg("s9")
    s.tape_start("T5")
    s.snow(0.3, seed=9)

    voice, timed, vend = voice_track("s9_夜拍", LINES, start=1.5, babble_seed=90, f0=F0)
    # 镜头分段：N1a 到「咋个青蛙都不叫了」说完；N1b 到「像不像人」说完；N2 到「像！咋不像！」说完
    t_frog_stop = timed[3][0] - 2.0
    cut_b = timed[3][1] + 1.2
    t_sweep = cut_b + 0.3
    cut_n2 = timed[5][1] + 0.9
    fall = timed[8][1] + 0.15
    D_FALL, D_GROUND = 0.55, 4.0
    total = fall + D_FALL + D_GROUND
    t0 = s.t

    # ---- 声音 ----
    amb = A.silence(total)
    fr = sfx.frogs(t_frog_stop, 91, density=9.0) + sfx.crickets(t_frog_stop, 92, 0.04)
    fr = A.fade(fr, 0.5, 0.02)                                  # 蛙声一下子全停
    amb = A.place(amb, fr, 0)
    amb = A.place(amb, sfx.footsteps(t_frog_stop - 0.3, 93, 0.6) * 0.7, 0.2)
    amb = A.place(amb, breathing(fall, 94), 0)
    amb = A.place(amb, sfx.rustle(1.2, 95, 0.12), t_sweep)
    cam = A.tape(A.place(amb, voice, 0)[: int(fall * A.SR)], hiss=0.008, seed=91)
    s.sound(cam, at=t0)
    s.sound(sfx.thud(0.95, 9), at=t0 + fall + 0.35)
    s.sound(sfx.handling(0.6), at=t0 + fall)
    s.sound(A.hp(A.white(int(D_GROUND * A.SR), 96), 3000) * 0.0015, at=t0 + fall + D_FALL)   # 几乎没有声音

    def osd_t(t):
        return "PM 11:47" if t < 38 else "PM 11:48"

    n1a = AS.image("N1a"); ph_a = AS.is_placeholder("N1a")
    n1b = AS.image("N1b"); ph_b = AS.is_placeholder("N1b")
    n2 = AS.frames("N2")
    n_all = s.n(fall)
    # N2 嘴型：小周的台词才动嘴
    env = audio_env(A.place(A.silence(fall), voice, 0), n_all)
    talking = np.zeros(n_all, bool)
    for (a, b, sp, _) in timed:
        if sp == "小周":
            talking[int(a * FPS):int(b * FPS) + 1] = True
    if AS.is_placeholder("N2"):
        mseq = mouth_seq(env * talking, AS.mouth_order("N2", len(n2)), seed=92)
    else:
        # 真 GIF：第 1、0 帧脸还侧着（回头的过程），说话只用正对镜头的 5（闭嘴笑）、4、2（咧嘴）
        mseq = mouth_seq(env * talking, [5, 4, 2], seed=92)
        i0 = int(cut_n2 * FPS)
        for j, f in enumerate([1] * 8 + [0] * 7 + [4] * 5):
            if i0 + j < n_all:
                mseq[i0 + j] = f

    last = None
    for i in range(n_all):
        t = i / FPS
        if t < cut_b:                                            # N1a：边走边拍
            walking = t < t_frog_stop + 0.4
            k = min(t, t_frog_stop) / max(1, t_frog_stop)
            bob = 0.012 * np.sin(2 * np.pi * t / 1.12) if walking else 0.0
            rect = (0.5, 0.55 - 0.03 * k + bob, 0.8 - 0.2 * k)
            src, M = next(shot(n1a, 1, rect, seed=900 + i, shake=0.0))
            sway = 0.5 + 0.05 * np.sin(t * 1.7) + (0.03 * np.sin(t * 11) if walking else 0)
            src = torch(src, SRC_W * sway, SRC_H * 0.6, 260, amb=0.28 if ph_a else 0.62, dark=ph_a)
        elif t < cut_n2:                                         # N1b：手电扫向右边水田
            u = _ease_np((t - t_sweep) / 1.6)
            jit = 0.006 * np.sin(t * 23) + 0.004 * np.sin(t * 37)
            rect = (0.36 + 0.28 * u + jit, 0.55 + jit, 0.7)
            src, M = next(shot(n1b, 1, rect, seed=900 + i, shake=0.0))
            src = torch(src, SRC_W * (0.5 + 0.03 * np.sin(t * 5)), SRC_H * 0.58, 230 + 30 * u,
                        amb=0.28 if ph_b else 0.62, dark=ph_b)
        else:                                                    # N2：小周回头笑
            src, M = next(shot(n2[mseq[i]], 1, (0.5, 0.42, 0.9), seed=900 + i, shake=0.0))
            ph2 = AS.is_placeholder("N2")
            src = torch(src, SRC_W * 0.5, SRC_H * 0.4, 300, amb=0.35 if ph2 else 0.7, dark=ph2)
        jx, jy = 3 * np.sin(t * 2.3) + 1.5 * np.sin(t * 7.1), 2 * np.sin(t * 1.9 + 1) + 1.2 * np.sin(t * 6.3)
        Mj = np.float32([[1, 0, jx], [0, 1, jy]])
        src = cv2.warpAffine(src, Mj, (SRC_W, SRC_H), borderMode=cv2.BORDER_REFLECT)
        M = np.vstack([Mj, [0, 0, 1]])[:2] @ np.vstack([M, [0, 0, 1]])
        src = osd(src, NIGHT, osd_t(t))
        out = V.process(src, s.fi)
        if t >= cut_n2:
            out = bars(out, "N2", n2[mseq[i]].shape, M, frame=mseq[i])
        txt, spk = sub_at(timed, t)
        if txt:
            out = up_sub(out, f"{spk}：{txt}")
        last = src
        s.put(out)

    # ---- 摄像机掉下去 ----
    nf = s.n(D_FALL)
    for i in range(nf):
        k = (i + 1) / nf
        M = cv2.getRotationMatrix2D((SRC_W / 2, SRC_H / 2), -95 * k ** 2, 1 + 0.5 * k)
        M[1, 2] += 260 * k ** 2
        src = cv2.warpAffine(last, M, (SRC_W, SRC_H), borderMode=cv2.BORDER_REFLECT)
        src = cv2.blur(src, (1 + int(40 * k), 1 + int(14 * k)))
        out = V.process(src, s.fi, tracking=0.9 * k, noise=2.0)
        s.put(out)
    # 歪在地上：稻子特写，手电掉在旁边照着，一动不动
    M = cv2.getRotationMatrix2D((n1b.shape[1] * 0.62, n1b.shape[0] * 0.75), 78, 1.0)
    ground = cv2.warpAffine(n1b, M, (n1b.shape[1], n1b.shape[0]), borderMode=cv2.BORDER_REFLECT)
    gsrc, _ = next(shot(ground, 1, (0.6, 0.6, 0.45), seed=1, shake=0.0))
    gsrc = torch(gsrc, SRC_W * 0.3, SRC_H * 0.7, 330, amb=0.12, dark=ph_b)
    gsrc = cv2.GaussianBlur(gsrc, (0, 0), 1.6)
    gsrc = osd(gsrc, NIGHT, "PM 11:48")
    for i in range(s.n(D_GROUND)):
        s.put(V.process(gsrc, s.fi, tracking=0.5 if i < 3 else 0.0))
    s.snow(1.3, seed=97)
    s.black(0.8)

    # ===== 9-2 第二天白天补拍 =====
    def day_amb(d):
        return A.tape(sfx.birds(d, 98) + sfx.cicadas(d, 99, 0.04) + sfx.wind(d, 100, 0.05), seed=98)

    s.talk("N3", VD, [DAY_LINE], on={"小周"}, rect=(0.5, 0.42, 0.9), fake=(0,), sub="up", prefix=("小周",),
           osd_date="1994  8.30", osd_time="AM 9:15", head=0.8, tail=0.3, extra=8.0, seed=93,
           amb=day_amb, vo="s9_补拍", f0=138, voice_fx=lambda y: A.tape(y, seed=93))
    s.black(1.0)
    s.close()


def _ease_np(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


if __name__ == "__main__":
    main()
