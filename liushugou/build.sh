#!/usr/bin/env bash
# 从头重新渲染所有已完成的段落，并拼出预览。在 liushugou/ 目录里运行：bash build.sh
# 有配音时会自动用上 assets/audio/ 里对应的文件。
set -e
cd "$(dirname "$0")"
mkdir -p build out
python3 tools/glyphs.py fonts/MaShanZheng-Regular.ttf 乡土奇闻 build/glyphs_title.json
python3 tools/jingle.py build/jingle.wav
[ -d build/title_frames ] || node tools/render3d.js scenes/title/index.html build/title_frames 300 25
[ -d build/sim_frames ]   || node tools/render3d.js scenes/sim/index.html build/sim_frames 975 25
python3 scenes/s0.py
A=assets/audio
python3 scenes/s1.py $( [ -f $A/s1_广播.wav ] && echo $A/s1_广播.wav )
python3 scenes/s2.py
python3 scenes/s2_studio.py $( [ -f $A/s2_主持人.wav ] && echo $A/s2_主持人.wav )
python3 scenes/s25.py
ffmpeg -v error -y -i out/s0.mp4 -i out/s1.mp4 -i out/s2_title.mp4 -i out/s2_studio.mp4 -i out/s25.mp4 \
  -filter_complex "[0:v][0:a][1:v][1:a][2:v][2:a][3:v][3:a][4:v][4:a]concat=n=5:v=1:a=1[v][a]" \
  -map "[v]" -map "[a]" -c:v libx264 -crf 26 -preset medium -pix_fmt yuv420p -aspect 4:3 \
  -c:a aac -b:a 160k "out/预览_段0-2.5.mp4"
echo "done: out/预览_段0-2.5.mp4"
