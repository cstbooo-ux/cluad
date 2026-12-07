"""
从各段脚本里把台词抽出来，生成 台词本.md（按播放顺序 + 按人物）。台词改了以后重新运行：
  python3 tools/script_lines.py
台词以代码为准（自动切句靠句数对齐，所以录音时句子数量要和这里一样）。
"""
import os, sys, ast, importlib.util
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# 代码里的说话人 -> 台词本上显示的名字
SHOW = {"广播": "村干部（广播）", "记者": "小周（记者，不出镜）", "年轻人": "王小军", "老板": "刘德富",
        "两个声音同时": "李卫东（两个一起）", "秀英": "王秀英"}
# 分开录的文件名里用的角色名
FILE_ROLE = {"两个声音同时": "卫东"}
WHO = {"何平": "你", "广播": "你", "村主任": "你或朋友", "田里的声音": "你", "小周": "朋友A", "记者": "朋友A",
       "老刘": "朋友B", "张婆婆": "女声", "秀英": "女声", "李嬢嬢": "女声", "王小军": "朋友", "年轻人": "朋友",
       "老板": "朋友", "两个声音同时": "朋友A 或你", "播音员": "女声（可选）"}


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "scenes", f"{name}.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def talks(name):
    """从段落脚本里找 s.talk(..., [台词], ..., vo="文件名") 调用"""
    tree = ast.parse(open(os.path.join(ROOT, "scenes", f"{name}.py"), encoding="utf-8").read())
    assigns = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.List):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    assigns[t.id] = node.value
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "talk":
            vo = next((k.value.value for k in node.keywords if k.arg == "vo"), None)
            lst = node.args[2]
            if isinstance(lst, ast.Name):
                lst = assigns[lst.id]
            if not isinstance(lst, ast.List):
                continue
            lines = []
            for el in lst.elts:
                if isinstance(el, ast.Tuple):
                    sp, tx = el.elts[0].value, el.elts[1].value
                    pre = el.elts[2].value if len(el.elts) > 2 and isinstance(el.elts[2], ast.Constant) else (
                        1.0 if len(el.elts) > 2 else 0)
                    lines.append((sp, tx, pre))
            out.append((node.lineno, vo, lines))
    return [x[1:] for x in sorted(out)]


def segments():
    """[(段名, 文件名, 说明, [(说话人, 台词, 句前停顿)])]，按播放顺序"""
    S = []
    s00 = load("s00")
    S.append(("段00　冷开场「播出事故」（家庭录像）", "s00_播音员", "可选。女声，90 年代县台播音员的普通话，字正腔圆",
              [(l[0], l[1], 0) for l in s00.ANNOUNCE]))
    S.append(("段00　冷开场「播出事故」（家庭录像）", "s00_主持人",
              "何平，但演播室里没有人。贴着话筒、很慢、很平，和段10 结尾一个语气（第一句「观众朋友们，晚上好……」直接用段2 的录音，不用录）",
              [(l[0], l[1], l[2] if len(l) > 2 else 0) for l in s00.CREEPY]))
    s1 = load("s1")
    S.append(("段1　大喇叭①（录像带①）", "s1_广播", "四川话，村干部用大喇叭通知，有点官腔", [(l[0], l[1], 0) for l in s1.LINES]))
    s2 = load("s2_studio")
    S.append(("段2　《乡土奇闻》演播室", "s2_主持人", "川普（四川普通话），90 年代县电视台主持人的腔调，端正、热情", [(l[0], l[1], 0) for l in s2.LINES]))
    nar = ["柳树沟村位于我县西北部，全村一百二十多户，四面环山。",
           "据不完全统计，今年六月以来，村里已经有至少九位村民声称在夜间遇到过这种情况，地点都集中在村东头的这片水田附近。",
           "根据村民的描述，我们制作了一段电脑动画，对当时的情况进行模拟。",
           "当事人夜里经过田坎的时候，会听到水田里有响动。接着，会有一个人影，从田里头站起来。",
           "据说，它会一直站在那里，等你回答。"]
    S.append(("段2.5　电脑动画模拟", "s25_旁白", "何平的画外音，川普；最后一句前面停顿，压低一点",
              [("何平", t, 1.5 if k == 4 else 0) for k, t in enumerate(nar)]))
    notes3 = {"s3_1_小周": "川普，外景记者出镜，对着镜头说",
              "s3_2_张婆婆": "四川话，80 岁老太太，慢、有点含糊",
              "s3_3_张婆婆和记者": "记者川普；张婆婆四川话，最后一句压低、神秘",
              "s3_4_王小军和记者": "王小军四川话，20 岁，满不在乎；最后一句小声嘀咕",
              "s3_5_刘德富和记者": "刘德富四川话，50 岁，压低声音说闲话",
              "s3_6_张婆婆转头": "张婆婆最后一句：慢、平、不带感情（她可能是伪人）"}
    for vo, lines in talks("s3"):
        S.append(("段3　外景采访", vo, notes3.get(vo, ""), lines))
    S.append(("段5　婚礼录像", "s5_划拳", "几个人一起划拳、劝酒、起哄，四川话，越乱越好，录 30 秒以上（没有固定台词）", []))
    S.append(("段5　婚礼录像", "s5_录像师", "录像师离麦克风最近，大声喊", [("录像师", "新郎官，笑一个！", 0)]))
    S.append(("段5　婚礼录像", "s5_照相", "照相的招呼大家拍合影，大声", [("照相的", "来来来，都看这边——一、二、三！", 0)]))
    s6 = load("s6")
    S.append(("段6　大喇叭②（录像带④）", "s6_广播", "四川话，村干部，比段1 小心、含糊", [(l[0], l[1], 0) for l in s6.LINES]))
    s8 = load("s8")
    S.append(("段8　调解录音（磁带）", "s8_调解", "全部四川话，村委会办公室里；「我是」只录一遍（代码复制成两个人同时说）",
              [(l[0], l[1], l[3]) for l in s8.LINES]))
    s9 = load("s9")
    S.append(("段9　记者夜拍（录像带⑤）", "s9_夜拍", "夜里在田坎上，小声、紧张；田里的声音要很干、很近，故意把一个字的声调说错",
              [(l[0], l[1], l[2] if len(l) > 2 else 0) for l in s9.LINES]))
    S.append(("段9　第二天补拍", "s9_补拍", "小周，川普，对着镜头串场，太正常了反而不对劲", [(s9.DAY_LINE[0], s9.DAY_LINE[1], 0)]))
    s10 = load("s10")
    S.append(("段10　演播室结尾（重录版）", "s10_何平", "何平川普，正常播报", [(l[0], l[1], 0) for l in s10.LINES]))
    S.append(("段10　演播室结尾（重录版）", "s10_何平_结尾", "笑容僵住盯着镜头 8 秒以后才开口（停顿我来加）；很慢、很平，像在模仿人说话，嘴不动也行",
              [(l[0], l[1], l[2]) for l in s10.END_LINES]))
    s11 = load("s11")
    S.append(("段11　大喇叭③", "s11_广播", "村干部，四川话；最后一句「你看我，像不像人？」很慢、不带感情",
              [(l[0], l[1], l[2] if len(l) > 2 and isinstance(l[2], (int, float)) else 0) for l in s11.LINES]))
    return S


def main():
    S = segments()
    L = ["# 台词本", "",
         "> 自动从代码生成（`python3 tools/script_lines.py`），台词和句数以这里为准。录音要求见 `配音指南.md`。",
         "> - **每句之间停 1 秒左右**，按编号顺序录。程序靠停顿切句，所以**句子数量要和这里一样**（一个编号算一句，中间的逗号句号不用停那么久）。",
         "> - 标了 ⏸ 的句子前面剧本要求停很久，**录的时候正常停 1 秒就行，我用代码加长**。",
         "> - 多人对话可以凑一起按顺序录成一个文件，也可以每人只录自己的（看第二部分）。", "",
         "## 第一部分：按播放顺序", ""]
    seg_prev = None
    for seg, vo, note, lines in S:
        if seg != seg_prev:
            L += [f"### {seg}", ""]
            seg_prev = seg
        L.append(f"**文件 `{vo}`**" + (f"　—　{note}" if note else ""))
        L.append("")
        for k, (sp, tx, pre) in enumerate(lines, 1):
            mark = "⏸ " if pre and pre >= 0.8 else ""
            L.append(f"{k}. {mark}**{SHOW.get(sp, sp)}**：{tx}")
        L.append("")
    # 按人物
    L += ["## 第二部分：按人物（每个人只录自己的台词时用）", "",
          "分开录的文件名 = 原文件名 + `_角色名`，例如 `s8_调解_秀英.m4a`。只有一个人说话的文件不用加。", ""]
    order = []
    for _, vo, _, lines in S:
        for sp, _, _ in lines:
            if sp not in order:
                order.append(sp)
    for sp in order:
        who = WHO.get(sp, "")
        L += [f"### {SHOW.get(sp, sp)}" + (f"（建议：{who}）" if who else ""), ""]
        for seg, vo, note, lines in S:
            mine = [(tx, pre) for (s_, tx, pre) in lines if s_ == sp]
            if not mine:
                continue
            multi = len({s_ for (s_, _, _) in lines}) > 1
            fn = f"{vo}_{FILE_ROLE.get(sp, sp)}" if multi else vo
            L.append(f"**文件 `{fn}`**（{seg.split('　')[0]}，{len(mine)} 句）")
            L.append("")
            for k, (tx, pre) in enumerate(mine, 1):
                L.append(f"{k}. {'⏸ ' if pre and pre >= 0.8 else ''}{tx}")
            L.append("")
    out = os.path.join(ROOT, "台词本.md")
    open(out, "w", encoding="utf-8").write("\n".join(L))
    print("写好了：", out, sum(len(x[3]) for x in S), "句")


if __name__ == "__main__":
    main()
