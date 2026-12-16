<div align="center">
  <h1>微信动态红包封面</h1>
  <p>让锦鲤绕着莲花游，让朱门为一张全家福打开。<br>用自带素材或自己的照片，在本地做出 3 秒动态红包。</p>
  <p><a href="https://github.com/Jacobzhazha/zhazha-red-packet-cover/releases/latest/download/zhazha-red-packet-cover.zip"><strong>下载 Skill</strong></a>　·　<a href="#先做一套锦鲤游莲">快速开始</a>　·　<a href="skills/zhazha-red-packet-cover/templates/styles.md">12 种设计方向</a>　·　<a href="README.en.md">English</a></p>
</div>

<p align="center">
  <img src="assets/portal-preview.gif" width="31%" alt="朱门打开，露出一朵粉莲">
  <img src="assets/koi-preview.gif" width="31%" alt="红白锦鲤与金鲤绕莲游动">
  <img src="assets/bloom-preview.gif" width="31%" alt="青绿底色上，金线勾勒的花瓣逐层展开">
</p>
<p align="center"><strong>开门见喜　 · 　锦鲤游莲　 · 　金莲绽放</strong></p>

三款都可以在电脑上直接生成，无需视频模型或 API Key。上图展示拆红包时的效果。导出的封面原片里没有昵称、祝福语和「開」按钮。

## 先做一套锦鲤游莲

### 在 AI 助手里使用

1. 下载 [Skill 安装包](https://github.com/Jacobzhazha/zhazha-red-packet-cover/releases/latest/download/zhazha-red-packet-cover.zip)，解压后把整个 `zhazha-red-packet-cover` 文件夹放到助手的技能目录。Codex 可放在 `~/.agents/skills/`，Claude Code 可放在 `~/.claude/skills/`。
2. 在技能文件夹中，用助手能运行的 Python 环境执行 `python3 -m pip install -r requirements.txt`。需要 Python 3.9 或更高版本，Windows 可用 `py -3` 替代 `python3`。
3. 在能读写文件和运行 Python 的助手里新开会话，试试这句话。

> 用自带的锦鲤和莲花做一套动态红包，祝福语写“年年有余，岁岁安康”。给我看拆红包和聊天气泡的效果，再配一段 5 秒的封面故事。

### 在终端里运行

[下载源码](https://github.com/Jacobzhazha/zhazha-red-packet-cover/archive/refs/heads/main.zip)并解压，在仓库根目录运行以下命令。

```bash
python3 -m pip install -r requirements.txt
python3 skills/zhazha-red-packet-cover/scripts/make.py --doctor
python3 skills/zhazha-red-packet-cover/scripts/make.py --demo --story 5 --motion-preview --sender "渣渣的赛博宇宙" --wish "年年有余，岁岁安康" --out koi-sample
```

打开 `koi-sample/preview/wechat.mp4` 看动画，再用 [布局预览](assets/koi-layout.png) 对照祝福语、按钮和气泡的取景。每次运行请给 `--out` 换一个新目录，之前的作品会保留。

## 换成自己的素材

| 你手里有 | 可以这样做 | 入口 |
| --- | --- | --- |
| 全家福、旅行照 | 两扇朱门向内打开，露出整张照片 | `--preset portal` |
| 抠好背景的宠物 PNG | 让宠物从纸雕戏台升起，再做一对同款挂件 | `--preset theatre` |
| 池塘背景 | 在空水面上加两条锦鲤和水纹 | `--preset koi` |
| 一组透明图层 | 分别设置转轴、动作和遮挡顺序 | [分层动画](skills/zhazha-red-packet-cover/references/animation.md) |
| 喜欢的三种颜色 | 自定义金莲的底色、描边和花瓣 | `--preset bloom` |
| 现成的照片或视频 | 裁切静态封面或截取一段动作 | `--image` 或 `--video` |

<details>
<summary><strong>用全家福做开门动画</strong></summary>

将照片命名为 `family.jpg`，放在仓库根目录。门板和开合动作由程序绘制，照片里无需提前画门。

```bash
python3 skills/zhazha-red-packet-cover/scripts/make.py --preset portal --background family.jpg --motion-preview --out family-cover
```
</details>

<details>
<summary><strong>让小猫登台，顺手做两个挂件</strong></summary>

准备一张透明背景的 `cat.png`。同一张图既是舞台主角，也会出现在封面和聊天气泡的边缘。

```bash
python3 skills/zhazha-red-packet-cover/scripts/make.py --preset theatre --hero cat.png --pendant cat.png --motion-preview --out cat-cover
```
</details>

<details>
<summary><strong>复现首页的朱门和金莲</strong></summary>

```bash
python3 skills/zhazha-red-packet-cover/scripts/make.py --preset portal --background skills/zhazha-red-packet-cover/templates/pond.jpg --hero skills/zhazha-red-packet-cover/templates/lotus.png --sender "渣渣的赛博宇宙" --wish "开门见喜，福气盈门" --motion-preview --out portal
python3 skills/zhazha-red-packet-cover/scripts/make.py --preset bloom --base "#082B33" --gold "#FFE1A1" --accent "#129987" --sender "渣渣的赛博宇宙" --wish "花开富贵，喜乐常安" --motion-preview --out bloom
```
</details>

## 哪些文件用来提交

| 在输出目录中找到 | 用途 |
| --- | --- |
| `upload/cover.mp4` | 3 秒动态主封面，960 × 1280，25 fps，H.264，静音 |
| `upload/cover.jpg` | 957 × 1278 静态主封面，与动态版二选一 |
| `upload/pendant-cover.png` 和 `upload/pendant-bubble.png` | 拆红包页和聊天气泡的透明挂件 |
| `upload/story.mp4` | 用 `--story` 指定时长后生成的封面故事 |
| `preview/layout.png` 和 `preview/wechat.mp4` | 查看布局和动态效果，动态预览需加 `--motion-preview` |

中文预览缺字时，可将 `COVER_FONT` 指向中文字体文件。编码器不可用时，可将 `FFMPEG_BIN` 指向支持 libx264 的 FFmpeg。

[技能说明](skills/zhazha-red-packet-cover/SKILL.md) · [素材与动作提示词](skills/zhazha-red-packet-cover/templates/prompts.md) · [命令参数](skills/zhazha-red-packet-cover/references/checks.md) · [尺寸与坐标](skills/zhazha-red-packet-cover/references/wechat-2026-official-spec.md)

[渣渣的赛博宇宙](https://github.com/Jacobzhazha) · [MIT License](LICENSE)
