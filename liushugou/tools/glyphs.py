"""
从字体里取出若干汉字的轮廓，导出成 SVG path（字体坐标，y 向上），给 three.js 做三维挤出字用。
python3 tools/glyphs.py fonts/MaShanZheng-Regular.ttf 乡土奇闻 build/glyphs_title.json
"""
import sys, json
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen

font_path, text, out = sys.argv[1], sys.argv[2], sys.argv[3]
f = TTFont(font_path)
gs = f.getGlyphSet()
cmap = f.getBestCmap()
upm = f["head"].unitsPerEm
res = {"upm": upm, "glyphs": {}}
for ch in dict.fromkeys(text):
    name = cmap[ord(ch)]
    pen = SVGPathPen(gs)
    gs[name].draw(pen)
    res["glyphs"][ch] = {"d": pen.getCommands(), "adv": gs[name].width}
json.dump(res, open(out, "w"), ensure_ascii=False)
print("wrote", out, list(res["glyphs"].keys()), "upm", upm)
