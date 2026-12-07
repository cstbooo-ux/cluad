#!/usr/bin/env bash
# 从头重新渲染全部段落，并拼出全片预览 out/预览_全片.mp4。在 liushugou/ 目录里运行：bash build.sh
# 只重做某几段：bash build.sh s5 s9（然后会重新拼预览）
# 只拼预览不渲染：bash build.sh --join
# 有配音/图片时会自动用上 assets/audio/、assets/img/ 里对应的文件，没有的地方用占位。
set -e
cd "$(dirname "$0")"
mkdir -p build out
A=assets/audio
vo() { ls "$A/$1".* 2>/dev/null | head -1; }     # 配音任意格式

# 共用的素材
[ -f build/glyphs_title.json ] || python3 tools/glyphs.py fonts/MaShanZheng-Regular.ttf 乡土奇闻 build/glyphs_title.json
[ -f build/jingle.wav ] || python3 tools/jingle.py build/jingle.wav
[ -d build/title_frames ] || node tools/render3d.js scenes/title/index.html build/title_frames 300 25
[ -d build/sim_frames ]   || node tools/render3d.js scenes/sim/index.html build/sim_frames 975 25

render() {
  case "$1" in
    s1) python3 scenes/s1.py $(vo s1_广播) ;;
    s2) python3 scenes/s2.py ;;
    s2_studio) python3 scenes/s2_studio.py $(vo s2_主持人) ;;
    *) python3 scenes/$1.py ;;
  esac > "build/$1.log" 2>&1 && echo "  ✓ $1" || { echo "  ✗ $1（看 build/$1.log）"; return 1; }
}
export -f render vo
export A

ALL="s00 s0 s1 s2 s2_studio s25 s3 s4 s5 s6 s7 s8 s9 s10 s11"
TODO="${*:-$ALL}"
if [ "$1" != "--join" ]; then
  echo "渲染：$TODO"
  # 4 核机器同时跑 3 段
  printf "%s\n" $TODO | xargs -P 3 -I{} bash -c 'render {}'
fi

# 拼全片预览（顺序就是播放顺序）
ORDER="s00 s0 s1 s2_title s2_studio s25 s3 s4 s5 s6 s7 s8 s9 s10 s11"
IN=""; FC=""; k=0
for s in $ORDER; do
  IN="$IN -i out/$s.mp4"; FC="$FC[$k:v][$k:a]"; k=$((k+1))
done
ffmpeg -v error -y $IN -filter_complex "${FC}concat=n=$k:v=1:a=1[v][a]" \
  -map "[v]" -map "[a]" -c:v libx264 -crf 26 -preset medium -pix_fmt yuv420p -aspect 4:3 \
  -c:a aac -b:a 160k "out/预览_全片.mp4"
# 发手机看的小版本（640x480）
ffmpeg -v error -y -i "out/预览_全片.mp4" -vf scale=640:480 -c:v libx264 -crf 30 -preset medium -pix_fmt yuv420p \
  -aspect 4:3 -c:a aac -b:a 96k "out/预览_全片_小.mp4"
echo "done: out/预览_全片.mp4（小版本 out/预览_全片_小.mp4）"
