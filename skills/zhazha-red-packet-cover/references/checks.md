# 命令与交付验收

## 一次制作

从技能根目录执行 `python3 scripts/make.py --help`。所有路径可改用绝对路径。请将 `--out` 指向尚不存在的文件夹。每次新建目录，失败不把未完成的批次当作成品。

| 参数 | 用法 |
|---|---|
| `--demo` | 本地内置双鲤、池面与莲花，含两个挂件。无须联网 |
| `--background / --hero / --foreground / --ornament` | 分层背景、主角、前面遮挡层和局部饰品。koi 自带主角 |
| `--scene path.json` | 按 [分层接口](animation.md) 加载独立场景，不能与命令行的图层输入混用 |
| `--image` | 仅制作静态封面。若需动起来，把主图改传给 B 的 --background |
| `--video` | 处理本地视频。配合 --start 与 --span 选择动作起点和原片区间秒数，压入 3 秒，检查时间段确实存在 |
| `--story 5` | 加做 5 秒封面故事。原片更短时只用实际可用部分；程序模式重新按 3:5 输出 |
| `--pendant` | 单独的透明 PNG 或纯白底素材，输出封面和气泡两个挂件；--pendant-width 调整封面挂件宽度。浅色主体优先透明 PNG |
| `--sender / --wish` | 设置模拟预览中的昵称与祝福语。不要写进主封面 |
| `--poster / --bubble-y` | 静态封面在动态成片中的相位与气泡取景上沿占图高的比例。前者从 0 到小于 1，后者从 0 到 0.725。实际微信后台需手动取景 |
| `--motion-preview` | 额外输出 720×1280 的拆红包模拟视频 |
| `--theme / --author / --tool / --prompt-file` | 选填。署名及 UTF-8 提示词文件均有时生成过程记录，输入指纹对应静态封面。仅填写实际使用的工具和步骤 |
| `--base / --accent / --gold` | 宫门、纸雕或金莲配色，十六进制值加引号。锦鲤只使用 gold 作为水纹金色 |
| `--seed` | 随机纹样种子，默认 23。保持其不变即可复现装饰物的位置 |

## 单项命令

```bash
python3 scripts/pack_cover.py static --input source.png --output cover.jpg
python3 scripts/pack_cover.py extend9x16 --input frame.jpg --output extended.jpg
python3 scripts/pack_cover.py video --input clip.mp4 --output cover.mp4
python3 scripts/pack_cover.py story --input clip.mp4 --output story.mp4 --duration 8
python3 scripts/pack_cover.py pendant --kind cover --input ornament.png --output pendant.png --anchor top-right --width 220
python3 scripts/pack_cover.py pendant --kind bubble --input ornament.png --output bubble.png --anchor top-right --height 86
python3 scripts/pack_cover.py preview --input cover.jpg --cover-pendant pendant.png --bubble-pendant bubble.png --output layout.png
python3 scripts/pack_cover.py showcase --inputs cover.jpg cover2.jpg --output compare.png
python3 scripts/pack_cover.py proof --input cover.jpg --output process.png --author "实际署名" --style "实际主题" --prompt "真实步骤或提示词"
python3 scripts/pack_cover.py inspect --kind video --input cover.mp4
```

`inspect` 的 kind 可选 video、story、static、cover、bubble。单项命令使用不同的输出文件名，不覆盖原始素材。视频默认静音。禁区超标、尺寸错误、帧率异常、超限等按失败处理。视频检查采用完整解码、文件平均码率、时长和实际帧数，尺寸为本包的固定输出预设。

## 交付前必查

1. 看 `report.json` 中每个文件的 `ok`、`errors` 和批次 `warnings`。尺寸与上限见 [模板坐标](wechat-2026-official-spec.md)。只发送实际生成的产物。
2. 查看开场、主体第一次出现、运动最大幅度、最后一帧和重新开始的连接处。跑完整动画时检查是否撕裂、遮脸、突然跳位和字幕遮挡。
3. 以 `preview/layout.png` 核对头像、祝福、開字钮及气泡裁切。没有中文字体时应说明缺项，按需配置字体后再验。气泡挂件中段 216 行非透明像素应为零。挂件素材须干净，无多余白边。
4. `upload/` 装可选的后台物料，主图静态与动态二选一。模拟预览和创作记录独立存放。核对授权和实际作品信息后由用户决定是否提审。
