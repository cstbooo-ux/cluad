#!/usr/bin/env bash
# 新环境一键安装：Python 依赖、three.js、字体。在 liushugou/ 目录里运行：bash setup.sh
set -e
cd "$(dirname "$0")"
command -v ffmpeg >/dev/null || (apt-get update && apt-get install -y ffmpeg)
pip install -q numpy pillow opencv-python-headless scipy fonttools brotli pyworld
npm install --silent
mkdir -p fonts
GF=https://raw.githubusercontent.com/google/fonts/main/ofl
dl() { [ -s "fonts/$2" ] || curl -sSL --max-time 180 -o "fonts/$2" "$GF/$1"; }
dl "mashanzheng/MaShanZheng-Regular.ttf" MaShanZheng-Regular.ttf
dl "zhimangxing/ZhiMangXing-Regular.ttf" ZhiMangXing-Regular.ttf
dl "zcoolqingkehuangyou/ZCOOLQingKeHuangYou-Regular.ttf" ZCOOLQingKeHuangYou-Regular.ttf
dl "notosanssc/NotoSansSC%5Bwght%5D.ttf" NotoSansSC.ttf
dl "notoserifsc/NotoSerifSC%5Bwght%5D.ttf" NotoSerifSC.ttf
# 人脸检测模型（tools/auto_meta.py 自动标眼睛位置用）
mkdir -p build/models
[ -s build/models/yunet.onnx ] || curl -sSL --max-time 120 -o build/models/yunet.onnx \
  "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx" || true
# 点阵字（录像机屏显）用系统的 unifont；没有就装
[ -f /usr/share/fonts/opentype/unifont/unifont.otf ] || apt-get install -y fonts-unifont || true
echo "setup done"
