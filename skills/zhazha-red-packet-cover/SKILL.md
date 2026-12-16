---
name: zhazha-red-packet-cover
description: 设计和制作微信红包封面。用于构思首尾帧、裁切静态图、把竖屏视频剪成动态封面或封面故事、制作破框挂件与气泡挂件，以及预览拆红包页和聊天气泡。Use for WeChat red packet covers, video covers, ornaments and chat previews.
license: MIT
metadata:
  author: 渣渣的赛博宇宙
  version: "2.0.0"
---

# 微信动态红包封面高定设计

根据已有素材和交付目标选择步骤。用户有照片就从静态封面开始，有视频就直接剪辑。只做设计时，提供构图与提示词即可。

使用 Python 3.9+，依赖见 [requirements.txt](requirements.txt)。以下示例以技能目录为基准，实际运行时把脚本路径解析到本技能目录，输入与输出放在用户的工作目录。保留原始素材。视频编码优先使用 `FFMPEG_BIN`，其次是 imageio-ffmpeg 和系统 FFmpeg。

## 设计主画面

参考[设计提示词](templates/prompts.md)和[画布坐标](references/wechat-2026-official-spec.md)。用 3:4 竖图，给上方头像和祝福语留出干净背景，把主角的眼睛或其他焦点放在画面高度约 40%–60% 的位置，底部 15% 避开重要细节。

动态设计先确定最后一帧，再保持机位、光线与背景不变，回推起始帧。例如先画小羊站在敞开的朱门前，再去掉小羊、合上门扇。三秒内安排一个清楚的动作。

若视频工具需要 9:16 输入，分别为首尾帧上下补边。视频生成需使用用户选定的工具。只有静态图时，不把预览当成视频交付。

```bash
python3 scripts/pack_cover.py extend9x16 --input start.jpg --output output/start-tall.jpg
python3 scripts/pack_cover.py extend9x16 --input end.jpg --output output/end-tall.jpg
```

## 静态图与视频

```bash
python3 scripts/pack_cover.py static --input hero.png --output output/cover.jpg
python3 scripts/pack_cover.py video --input clip.mp4 --start 0.4 --src-duration 6.3 --duration 3 --crop-y-ratio 0.125 --output output/cover.mp4
python3 scripts/pack_cover.py story --input clip.mp4 --duration 8 --output output/story.mp4
```

根据原片选择起点与片段长度。上例从 0.4 秒开始，截取 6.3 秒压到 3 秒。封面故事单独从原片导出。默认静音。静态图过长时可用 `--y-bias` 调整取景，0 靠上、1 靠下。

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
