# 给接手这个项目的 Claude

这是用户的四川民俗伪纪录片（模拟恐怖风格）项目《讨封》。用户会在不同的对话之间切换，所以**所有上下文都在这个文件夹里**。

## 开工前先读
1. `进度.md`：做到哪了、等用户提供什么、下一步做什么、已经确定不能随便改的决定
2. `剧本.md`：完整剧本，包括世界观、时间线、人物、每段的画面和台词
3. `生图清单.md`：给用户的生图和 GIF 提示词，按编号命名

## 工作约定
- **用中文和用户交流**。用户是四川人，自己配音、用 GPT 生图（也能生成简单的 GIF）。
- **每完成一小步就提交并推送**：仓库 `cstbooo-ux/cluad`，分支 `claude/liushugou`，项目目录 `liushugou/`。推送前同时更新 `进度.md` 的状态表和更新记录。
- 视频、渲染帧、字体、node_modules 都不进仓库（见 `.gitignore`），用脚本重新生成。
- 用户发来的图片存到 `assets/img/`，配音存到 `assets/audio/`，用 `生图清单.md` 里的编号命名（例如 `S3-2_张婆婆_说话.gif`），然后提交。
- 渲染好的视频用 SendUserFile 发给用户看。预览视频用 crf 26 压小一点再发。

## 新环境准备
```bash
cd liushugou
bash setup.sh     # 安装 Python 依赖、three.js 和字体
bash build.sh     # 重新渲染已完成的段落，拼出预览
```

## 技术约定
- **干净源画面**：768x576（4:3 方像素），所有合成都在这上面做
- **做旧**：`tools/vhs.py` 里的 `VHS.process()`，先降到单场 720x288，再放大到输出分辨率（预览用 960x720，成片用 1440x1080），25fps
  - 摄像机原始素材：`noise=0.9, jitter=0.9`
  - 节目送审带（一代拷贝）：`noise=0.75, jitter=0.7`
  - 录像机蓝屏：`noise=0.12, jitter=0.08, head_switch=False`
- **遮挡条**：`tools/eyebar.py`，**在做旧之后**以输出分辨率画；伪人用 `offset` 参数让它偏一点
- **摄像机屏显日期**：`tools/common.py` 里的 `pixel_text()`，用 unifont 点阵字，画在做旧之前
- **音频**：`tools/audio.py`。大喇叭用 `loudspeaker()`，电视节目用 `tv()`，磁带用 `tape()`。采样率 48k，单声道
- **三维场景**：`scenes/*/index.html` 是 three.js 页面，暴露 `window.ready` 和 `window.renderAt(t)`，用 `tools/render3d.js` 逐帧渲染成 PNG
- **GIF 人物对口型**：参考 `scenes/s2_studio.py`，按配音音量在不同嘴型帧之间切换，每两帧换一次
- 片头曲、音效都是代码合成的原创内容，不用任何有版权的音乐
