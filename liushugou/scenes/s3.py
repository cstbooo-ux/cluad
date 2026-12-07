"""
段3：外景采访集锦（录像带②，节目内容，节目字幕）
素材：S3-1 小周出镜、S3-2 张婆婆、S3-4 年轻村民、S3-5 小卖部老板、S3-3 张婆婆转头（伪人，遮挡条偏）
输出：out/s3.mp4
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.seg import *
from tools import sfx

V = vhs_tv(31)
TVFX = lambda y: A.tv(y, seed=33)     # 人声和环境声一样过电视音质


def village_amb(d, seed=0):
    return A.tv(sfx.wind(d, seed, 0.08) + sfx.cicadas(d, seed + 1, 0.05) + sfx.birds(d, seed + 2), seed=seed)


def shop_amb(d, seed=0):
    return A.tv(sfx.cicadas(d, seed, 0.02) + A.lp(A.pink(int(d * A.SR), seed), 300) * 0.03, seed=seed)


def main():
    s = Seg("s3")

    # 3-1 小周在村口出镜
    s.talk("S3-1", V, [("小周", "观众朋友，我现在是在回音县柳树沟村的村口。今年六月份以来，村里接连有村民反映，"
                               "夜里走田坎的时候，遇到过一些说不清楚的事情。我们先来听听村里的老人怎么说。")],
           on={"小周"}, rect=(0.5, 0.46, 0.95), rect_end=(0.5, 0.44, 0.86), lower=("本台记者", "周勇"),
           seed=1, amb=lambda d: village_amb(d, 1), vo="s3_1_小周", f0=135, voice_fx=TVFX)

    # 3-2 张婆婆
    s.talk("S3-2", V, [("张婆婆", "这个东西啊，老辈子喊讨封。黄鼠狼修到一定年辰，就要找人讨封。"),
                       ("张婆婆", "它晚上站起来，学人走路，拦到你问——你看我像不像人？")],
           on={"张婆婆"}, rect=(0.5, 0.48, 0.95), lower=("柳树沟村村民", "张婆婆"), seed=2,
           amb=lambda d: village_amb(d, 2), tail=0.3, vo="s3_2_张婆婆", f0=190, voice_fx=TVFX)
    s.talk("S3-2", V, [("记者", "那答了会怎么样？"),
                       ("张婆婆", "你说像，它就成人了。你说不像，它几百年的道行就白修了，它要记你一辈子的仇。"),
                       ("记者", "那应该咋个回答呢？"),
                       ("张婆婆", "莫答。一个字都莫答它。"),
                       ("张婆婆", "民国年间，我们这儿就出过这种事。那年秋天，一夜之间，村头多了十几口人……")],
           on={"张婆婆"}, rect=(0.5, 0.4, 0.7), rect_end=(0.5, 0.38, 0.62), seed=3,
           amb=lambda d: village_amb(d, 3), vo="s3_3_张婆婆和记者", f0={"张婆婆": 190, "记者": 135}, voice_fx=TVFX)

    # 3-3 年轻村民
    s.talk("S3-4", V, [("年轻人", "哎呀，迷信得很！哪有啥子黄鼠狼成精嘛。就是有些人晚上喝多了，在田坎上看到个稻草人都要吓一跳。"),
                       ("记者", "那你晚上走田坎怕不怕？"),
                       ("年轻人", "怕啥子嘛……"),
                       ("年轻人", "反正我晚上不出门。")],
           on={"年轻人"}, rect=(0.5, 0.46, 0.92), lower=("柳树沟村村民", "王小军"), seed=4,
           amb=lambda d: village_amb(d, 4), vo="s3_4_王小军和记者", f0={"年轻人": 125, "记者": 135}, voice_fx=TVFX)

    # 3-4 小卖部老板（门外远处有个人一直不动）
    s.talk("S3-5", V, [("老板", "这个事情嘛……我跟你说哈，你莫说是我说的。"),
                       ("老板", "老李家，就是村东头那家，七月份办喜事那家，你晓得不？他屋头最近多了个亲戚。"),
                       ("记者", "什么亲戚？"),
                       ("老板", "我也说不清楚。反正，跟他屋卫东长得一模一样。")],
           on={"老板"}, rect=(0.56, 0.5, 0.88), lower=("小卖部店主", "刘德富"), seed=5,
           amb=lambda d: shop_amb(d, 5), vo="s3_5_刘德富和记者", f0={"老板": 108, "记者": 135}, voice_fx=TVFX)

    # 3-5 回到张婆婆：慢慢转头，问镜头（伪人，遮挡条偏）
    head, turn_dur, pause = 0.4, 1.4, 0.7
    lines = [("记者", "好，谢谢婆婆。"), ("张婆婆", "小伙子……你看我，像不像人？", turn_dur + pause - 0.45)]
    order = AS.mouth_order("S3-3", 6)
    facing = [2, 3, 4, 5]          # 第 0、1 帧还是侧着的

    def turn_seq(timed, n, env):
        """记者说完后头转过来（第 0~3 帧），停一下，再张嘴问"""
        end1, q0 = timed[0][1], timed[1][0]
        t_turn = max(end1, q0 - turn_dur - pause * 0.6)
        ms = mouth_seq(env, [f for f in order if f in facing] or facing, seed=9)
        seq = []
        for i in range(n):
            t = i / FPS
            if t < t_turn:
                seq.append(0)
            elif t < t_turn + turn_dur:
                seq.append(min(3, int((t - t_turn) / turn_dur * 4)))
            else:
                seq.append(ms[i] if t >= q0 else 5)
        return seq

    s.talk("S3-3", V, lines, on={"张婆婆"}, rect=(0.5, 0.4, 0.75), seq=turn_seq, fake=(0,), seed=6, head=head,
           tail=0.25, amb=lambda d: village_amb(d, 6), vo="s3_6_张婆婆转头", f0={"张婆婆": 190, "记者": 135},
           voice_fx=TVFX)
    s.close()


if __name__ == "__main__":
    main()
