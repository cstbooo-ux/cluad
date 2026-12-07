"""
公共工具：字体、文字绘制、视频编码。
"""
import os
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "fonts")
OUT = os.path.join(ROOT, "out")
ASSETS = os.path.join(ROOT, "assets")
BUILD = os.path.join(ROOT, "build")
for d in (OUT, ASSETS, BUILD):
    os.makedirs(d, exist_ok=True)

FPS = 25
SRC_W, SRC_H = 768, 576

_font_cache = {}


def font(name, size, weight=None):
    """name: sans / serif / calli(马善政毛笔楷) / xing(行书) / zcool(综艺体) / pixel(点阵) / wqy"""
    key = (name, size, weight)
    if key in _font_cache:
        return _font_cache[key]
    path = {
        "sans": os.path.join(FONTS, "NotoSansSC.ttf"),
        "serif": os.path.join(FONTS, "NotoSerifSC.ttf"),
        "calli": os.path.join(FONTS, "MaShanZheng-Regular.ttf"),
        "xing": os.path.join(FONTS, "ZhiMangXing-Regular.ttf"),
        "zcool": os.path.join(FONTS, "ZCOOLQingKeHuangYou-Regular.ttf"),   # 粗黑综艺体（卡拉OK字幕）
        "pixel": "/usr/share/fonts/opentype/unifont/unifont.otf",
        "wqy": "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    }[name]
    f = ImageFont.truetype(path, size)
    if weight is not None and name in ("sans", "serif"):
        f.set_variation_by_axes([weight])
    _font_cache[key] = f
    return f


def text_size(draw, s, f):
    b = draw.textbbox((0, 0), s, font=f)
    return b[2] - b[0], b[3] - b[1], b


def draw_text(img, xy, s, f, fill=(255, 255, 255), anchor="la", stroke=0, stroke_fill=(0, 0, 0),
              shadow=None, spacing=0):
    """在 PIL 图上绘制文字；shadow=(dx,dy,color)"""
    d = ImageDraw.Draw(img)
    if spacing:
        # 逐字绘制以实现字间距
        w_total = sum(text_size(d, ch, f)[0] for ch in s) + spacing * (len(s) - 1)
        x, y = xy
        if anchor[0] == "m":
            x -= w_total / 2
        elif anchor[0] == "r":
            x -= w_total
        for ch in s:
            draw_text(img, (x, y), ch, f, fill, "l" + anchor[1], stroke, stroke_fill, shadow)
            x += text_size(d, ch, f)[0] + spacing
        return
    if shadow:
        dx, dy, sc = shadow
        d.text((xy[0] + dx, xy[1] + dy), s, font=f, fill=sc, anchor=anchor,
               stroke_width=stroke, stroke_fill=sc)
    d.text(xy, s, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)


def pixel_text(img, xy, s, scale=3, fill=(255, 255, 255), shadow=(0, 0, 0)):
    """点阵字（录像机/摄像机屏显）：先用 16px 点阵字画小图，再最近邻放大"""
    f = font("pixel", 16)
    tmp = Image.new("L", (16 * len(s) + 8, 20), 0)
    ImageDraw.Draw(tmp).text((0, 1), s, font=f, fill=255)
    bbox = tmp.getbbox() or (0, 0, 1, 1)
    tmp = tmp.crop((0, 0, bbox[2] + 1, 20))
    big = tmp.resize((tmp.width * scale, tmp.height * scale), Image.NEAREST)
    if shadow is not None:
        sh = Image.new("RGB", big.size, shadow)
        img.paste(sh, (xy[0] + scale, xy[1] + scale), big)
    col = Image.new("RGB", big.size, fill)
    img.paste(col, xy, big)
    return big.width


def to_np(img):
    return np.asarray(img.convert("RGB"))


class Encoder:
    """把 RGB 帧写进 mp4（libx264），可选混入音频 wav"""

    def __init__(self, path, size=(960, 720), fps=FPS):
        self.path = path
        self.tmp = path + ".video.mp4"
        self.size = size
        self.p = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{size[0]}x{size[1]}", "-r", str(fps), "-i", "-",
             "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
             "-aspect", "4:3", self.tmp],
            stdin=subprocess.PIPE)
        self.n = 0

    def write(self, frame):
        assert frame.shape[1] == self.size[0] and frame.shape[0] == self.size[1], frame.shape
        self.p.stdin.write(np.ascontiguousarray(frame, dtype=np.uint8).tobytes())
        self.n += 1

    def close(self, audio_wav=None):
        self.p.stdin.close()
        self.p.wait()
        if audio_wav:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", self.tmp, "-i", audio_wav,
                            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", self.path],
                           check=True)
            os.remove(self.tmp)
        else:
            os.replace(self.tmp, self.path)
        return self.path
