<div align="center">
  <img src="assets/skill-icon-512x512.png" alt="" width="88">
  <h1>微信动态红包封面</h1>
  <p>用几张静态图做循环 GIF，有生图工具就能做动态红包。</p>
  <p><a href="https://github.com/Jacobzhazha/zhazha-red-packet-cover/releases/latest/download/zhazha-red-packet-cover.zip"><strong>下载 Skill</strong></a>　·　<a href="#安装">安装</a>　·　<a href="#用示例图试一遍">运行示例</a>　·　<a href="skills/zhazha-red-packet-cover/templates/prompts.md">设计提示词</a>　·　<a href="README.en.md">English</a></p>
</div>

<p align="center">
  <img src="assets/lantern.gif" width="252" alt="红灯笼在金色山峦上方来回摆动">
</p>
<p align="center"><a href="assets/lantern">13 张静态图</a> · 往返播放 · 2 秒循环</p>

**默认用图片做动图。** 给助手一个主题、一张参考图或一组连续画面，它会优先用静态图合成 GIF。明确说“用这段视频”或“先生成视频”时，再从视频提取画面。

GIF 可以直接看、发给朋友。要提交微信红包封面时，可以同时导出静音 MP4。多图方案全程无需视频生成模型。

## 安装

下载 [zhazha-red-packet-cover.zip](https://github.com/Jacobzhazha/zhazha-red-packet-cover/releases/latest/download/zhazha-red-packet-cover.zip)，解压后把整个 `zhazha-red-packet-cover` 文件夹放进助手的技能目录。打开文件夹就能看到 `SKILL.md`。

| 使用方式 | 放置位置 |
| --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `~/.agents/skills/zhazha-red-packet-cover/` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/zhazha-red-packet-cover/` |
| 直接运行 Python | 任意工作目录，见下方示例 |

在技能文件夹里用助手所用的 Python 环境安装依赖，然后重新打开会话。需要 Python 3.9 或更高版本。

```bash
python3 -m pip install -r requirements.txt
```

## 可以这样说

**从一句话开始**

> 做一个红灯笼轻轻摆动的动态红包。背景用深红色，底下是金边的层层山峦。给我一张两秒循环的 GIF，再导出微信用的 MP4。

**用自己的照片做红包**

> 用这张橘猫照片做一款微信红包封面，祝福语写「好事发生」。先给我看拆红包页和聊天气泡，两个地方都要能看到猫的眼睛。

**把一段视频用两次**

> 这段竖屏视频有 8 秒。把第 0.4 秒到第 6.7 秒的开门动作做成 3 秒循环 GIF，完整的 8 秒另存为封面故事。

**让装饰探出红包边缘**

> 用这张白底蝴蝶结做一对挂件。拆红包时挂在右上角，聊天气泡上只露出一个小蝴蝶结。把两种效果放在一起给我看。

还没有素材？从[灯笼摆动、小猫眨眼、推门见羊等提示词](skills/zhazha-red-packet-cover/templates/prompts.md)里选一个构图。新画面由助手可用的生图工具生成，也可以自己准备图片。合成在本地完成。

## 用示例图试一遍

在终端运行下面的命令，生成上面的灯笼动图。也可以[下载源码](https://github.com/Jacobzhazha/zhazha-red-packet-cover/archive/refs/heads/main.zip)，解压后从安装依赖开始。

```bash
git clone https://github.com/Jacobzhazha/zhazha-red-packet-cover.git
cd zhazha-red-packet-cover
python3 -m pip install -r requirements.txt

SCRIPT=skills/zhazha-red-packet-cover/scripts/pack_cover.py
python3 "$SCRIPT" gif --frames assets/lantern --ping-pong --duration 2 --width 360 --output output/lantern.gif
```

用自己的图片时，把 `assets/lantern` 换成图片文件夹。文件按数字顺序读取，如 `1.png`、`2.png`、`10.png`。也可以在 `--frames` 后逐张列出文件，按指定顺序播放。

- **眨眼、摆动**可以加 `--ping-pong`，自动沿原路返回。门打开、小羊跑出来等单向动作直接顺序播放。
- **速度**由图片数量和每轮时长决定。脚本不补画中间动作。想更流畅，可以多画几张过渡图。每轮 1–3 秒，每秒最多 25 张，往返时计入回程。
- **微信用文件**加 `--wechat-mp4 output/cover.mp4` 即可同时导出。只做图片转 GIF 时，安装 Pillow 和 NumPy 即可。

## 静态封面与取景

![小羊红包封面的构图、拆红包页与聊天气泡预览](assets/preview.png)

```bash
python3 "$SCRIPT" static --input assets/lamb.png --output output/cover.jpg
python3 "$SCRIPT" preview --input output/cover.jpg --sender "小满" --wish "如意" --output output/preview.png
```

打开 `output/preview.png` 查看效果。把 `assets/lamb.png` 换成自己的照片就能重做。Linux 下渲染中文可安装 Noto Sans CJK。

## 指定视频和挂件

以下命令沿用上面的 `SCRIPT`，把 `clip.mp4` 和 `bow.png` 换成自己的文件。

```bash
python3 "$SCRIPT" gif --video clip.mp4 --start 0.4 --src-duration 6.3 --duration 3 --output output/cover.gif --wechat-mp4 output/cover.mp4
python3 "$SCRIPT" story --input clip.mp4 --duration 8 --output output/story.mp4

python3 "$SCRIPT" pendant --kind cover --input bow.png --anchor top-right --width 435 --output output/bow-cover.png
python3 "$SCRIPT" pendant --kind bubble --input bow.png --anchor top-right --height 88 --output output/bow-bubble.png
python3 "$SCRIPT" preview --input output/cover.jpg --cover-pendant output/bow-cover.png --bubble-pendant output/bow-bubble.png --output output/pair.png
```

| 命令 | 用途 | 默认输出 |
| --- | --- | --- |
| `gif` | 多张静态图或指定视频合成循环动图 | 480 × 640 GIF，3 秒 |
| `static` | 裁切并压缩静态封面 | 957 × 1278 JPG |
| `extend9x16` | 给首尾帧上下补边，保留画面两侧 | 960 × 1706 JPG |
| `video` | 截取动作、变速、裁回竖版封面 | 960 × 1280 MP4，3 秒 |
| `story` | 从原片另存封面故事 | 720 × 1200 MP4，8 秒 |
| `pendant` | 从白底或透明素材制作挂件 | 1053 × 1746 或 480 × 384 PNG |
| `preview` | 对照构图、拆红包页和聊天气泡 | 三栏预览图 |
| `showcase` | 横向比较多款封面 | 对比图 |
| `proof` | 记录作者、创作工具、提示词和文件指纹 | 创作自述图 |

[尺寸与坐标](skills/zhazha-red-packet-cover/references/wechat-2026-official-spec.md) · [提交前检查](skills/zhazha-red-packet-cover/references/review-checklist.md) · [微信红包封面开放平台](https://cover.weixin.qq.com/)

[渣渣的赛博宇宙](https://github.com/Jacobzhazha) · [MIT License](LICENSE)
