---
name: zhazha-red-packet-cover
description: 制作微信红包封面、循环 GIF、破框挂件和聊天气泡预览。动态红包默认用多张静态图合成 GIF，用户明确指定视频时才走视频转 GIF。支持静态封面和微信用 MP4 导出。Use for WeChat red packet covers and animated red envelopes.
license: MIT
metadata:
  author: 渣渣的赛博宇宙
  version: "2.1.0"
---

# 微信动态红包封面

- 用户只说“做个动态红包”“让这张图动起来”或“做成 GIF”，默认走多图流程。提供了视频附件但没指定使用它，也不要自动改走视频流程。
- 用户明确说“生成视频再做红包”“用这段视频”或“视频转 GIF”，才走视频流程。用户只要 MP4、静态图、挂件或设计稿时，按指定形式交付。
- 先交付循环 GIF。需要在微信提交时，同时用原始帧导出 MP4，说明 GIF 用于观看分享，MP4 用于提交。只要 GIF 时省略 `--wechat-mp4`。

以下命令以技能目录为基准。实际运行时把脚本路径解析到本技能目录，输入和输出放在用户的工作目录，保留原素材。Python 3.9+，依赖见 [requirements.txt](requirements.txt)。

## 默认流程 · 多张静态图合成 GIF

1. 先用已有图片。只有主题或一张参考图时，使用可用的生图或改图能力逐张生成同一动作的连续画面。没有生图能力时，给出可直接使用的[分帧提示词](templates/prompts.md)，请用户提供缺少的图片。不要自行调用视频模型。
2. 选一个清楚的动作，固定角色、机位、光线、背景和尺寸。以同一张基准图作参考，只改变动作相关部分。建议先画 6–12 张，每张独立保存为 3:4 竖图，按播放顺序命名。已有完整序列直接使用。避免把拼图、预览或无变化的重复图混进去。
3. 上方留出头像和祝福语的位置，焦点放在高度约 40%–60% 处，底部 15% 留给按钮。参考[画布坐标](references/wechat-2026-official-spec.md)。
4. 对照动作选择播放顺序。眨眼、摆动适合往返，首尾已衔接的动作和单向动作按原顺序播放。脚本按序展示原帧，不会自动补画中间动作。跳动明显时补画过渡帧。

```bash
python3 scripts/pack_cover.py gif --frames frames/ --duration 2 --ping-pong --output output/cover.gif
python3 scripts/pack_cover.py gif --frames 01.png 02.png 03.png 04.png --duration 1 --output output/cover.gif --wechat-mp4 output/cover.mp4
```

两条命令择一。目录按文件名数字顺序读取，逐个指定文件时遵照传入顺序。每轮 1–3 秒，默认 3 秒。默认宽 480 px，体积较大时可用 `--width 360`。播放帧数含回程，每秒最多 25 张。打开 GIF 核对动作与循环衔接，确认角色、背景和配色稳定。

## 用户指定视频 · 视频转 GIF

用户指定已有视频时直接取用。用户要求生成视频时，使用其指定的可用视频工具生成原片，再提取画面；缺少必要的视频工具或素材时说明缺口。若需要 9:16 输入，可先对首尾帧分别执行 `extend9x16`。

```bash
python3 scripts/pack_cover.py gif --video clip.mp4 --start 0.4 --src-duration 6.3 --duration 3 --fps 12 --output output/cover.gif --wechat-mp4 output/cover.mp4
```

上例从 0.4 秒开始取 6.3 秒动作，压成 3 秒。按素材调整截取范围。默认取开头一轮的时长。GIF 不含声音，附带的 MP4 也静音。

## 单独导出静态图、视频或封面故事

```bash
python3 scripts/pack_cover.py static --input hero.png --output output/cover.jpg
python3 scripts/pack_cover.py extend9x16 --input start.jpg --output output/start-tall.jpg
python3 scripts/pack_cover.py video --input clip.mp4 --start 0.4 --src-duration 6.3 --duration 3 --output output/cover.mp4
python3 scripts/pack_cover.py story --input clip.mp4 --duration 8 --output output/story.mp4
```

## 挂件和预览

用独立的白底或透明底素材制作挂件。白色主体优先用透明 PNG 配合 `--skip-matte`，避免误删高光。气泡挂件和封面挂件配套导出。

```bash
python3 scripts/pack_cover.py pendant --kind cover --input bow.png --anchor top-right --width 435 --rotate -8 --output output/bow-cover.png
python3 scripts/pack_cover.py pendant --kind bubble --input bow.png --anchor top-right --height 88 --output output/bow-bubble.png
python3 scripts/pack_cover.py preview --input output/cover.jpg --cover-pendant output/bow-cover.png --bubble-pendant output/bow-bubble.png --sender "小满" --wish "如意" --output output/preview.png
python3 scripts/pack_cover.py showcase --inputs first.jpg second.jpg --labels "朱门启春" "鎏金造物" --output output/compare.png
```

没有挂件时省略相应参数。预览使用静态图，动态封面可选取代表帧。打开预览确认祝福语、主体和按钮的位置，再按[提交前检查](references/review-checklist.md)核对实际文件。向用户说明输出文件的位置和用途，区分本地预览与平台审核结果。

## 创作自述

仅在用户需要且确认声明内容属实时使用 `proof`。它会写入原创、素材权属及无偿发放声明，作者、工具、风格与提示词均应由真实创作记录提供。

```bash
python3 scripts/pack_cover.py proof --input output/cover.jpg --author "$AUTHOR" --style "$STYLE" --tool "$TOOL" --prompt "$PROMPT" --output output/record.png
```
