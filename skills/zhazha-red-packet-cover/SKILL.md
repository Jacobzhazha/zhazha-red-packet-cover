---
name: zhazha-red-packet-cover
description: 制作或处理微信红包封面。用于把主题、图片、透明挂件或已有视频制成静态 JPG、3 秒动态 MP4、3:5 封面故事、破框双挂件与模拟预览。支持无视频模型的本地分层动画、双鲤游动和纯代码金莲，也可接收宿主生成的原片。用于红包视觉素材，不处理支付或发红包。
license: MIT
metadata:
  version: "3.0.0"
  author: 渣渣的赛博宇宙
---

# 微信动态红包封面

用户说出主题或给出素材后，优先直接交付可查看的文件。只在主题缺失、权限或投入会改变结果时提问。用户指定静态时只做静态。以当前技能目录为根解析所有相对路径。输出到用户工程里的**新目录**，保留输入和旧版结果。

## 先判断可用能力

从当前宿主的工具列表核对图片生成、视频生成、可执行命令及文件读写。宿主自带的工具与这个包里的脚本分开判断。不要探测密钥、假设已订阅或自行启用付费服务。用户有指定工具时沿用，任何需要新增费用、上传私人素材或切换到其他外部模型的动作先确认。

在已授权的命令环境运行 `python3 scripts/make.py --doctor`，Windows 可换成 `py -3`。Python 3.9+，Pillow 9.2+、NumPy、imageio-ffmpeg。优先使用现成环境，缺包时依照宿主权限在项目隔离环境安装 `python3 -m pip install "Pillow>=9.2" numpy imageio-ffmpeg`。另可用 `FFMPEG_BIN` 指向本机带 libx264 的 FFmpeg。中文预览优先使用系统中的 MiSans，缺字时设置 `COVER_FONT` 指向可用的中文字体。字体不可用时检查报告中的跳过项。

| 情况 | 选择和动作 |
|---|---|
| 已有视频、只需处理主图或制作挂件 | D。优先复用用户素材，只有照片且要求动画转 B |
| 复杂角色表演、跑动或视角变化，已有允许使用的视频工具 | A。按下文生成并拿到本地原片后再封装 |
| 无视频工具，有画面素材或可以生图，或明确要求程序动画 | B。按主体选择合适的运动方式，生成分层素材后本地渲染 |
| 没有生图工具，但能跑代码 | 可用 B 自带的锦鲤场景，或用 C 绘制金线莲花。若不符合主题，设计新的程序场景或索取必要素材，不能擅自换题 |
| 只能对话，不能执行脚本 | 交付分层设计、可复制的素材提示词和对应本地命令，标出缺的工具和文件。不能声称已生成成片 |

## B · 图像与程序动画

先读 [舞台与素材分工](references/stage.md)，按需选 [12 种风格](templates/styles.md)。形象、颜色和场景由用户主题决定。先让主要动作成立，再加光影。避免整图缩放、晃动或飘粒子冒充主体表演。

- `koi` 用空水面作背景，程序以连续脊柱、鳞面法线、胸鳍和双叶尾鳍生成一红白一金两条鱼。图片中不要预先画鱼。可选 `--ornament` 独立透明花朵和 `--foreground` 全幅透明近景。内置例可直接运行。
- `portal` 适合有完整场景的竖图或门后展示的物件。门板随转轴开合，有实际透视与遮挡。
- `theatre` 适合透明角色从纸雕布景后升起。用 `--hero` 放主体，`--background` 放不含重复角色的环境。若无合适透明角色，可改用整图配宫门。
- 主体要自行眨眼、走动或说话时，转 A 或准备对应关节及逐帧动作。不要把单张照片强行拉变形。
- `layers` 可把其他主题拆成透明关节部件，按 [分层动画接口](references/animation.md) 编写本地 JSON。用 `--scene 场景.json` 运行，支持父子关节、转轴、层级和相位。先检查关键帧和首尾衔接。

```bash
python3 scripts/make.py --demo --story 5 --motion-preview --out koi-sample
python3 scripts/make.py --mode B --preset koi --background pond.jpg --ornament lotus.png --pendant lotus.png --out pond-set
python3 scripts/make.py --scene templates/duet.json --out duet-set
python3 scripts/make.py --preset portal --background scene.jpg --out door-set
python3 scripts/make.py --preset theatre --hero cat.png --foreground branches.png --out stage-set
```

## A · 用宿主工具生成视频

参考 [生图和动作示例](templates/prompts.md)。优先设计最终亮相帧，再用相同机位和光源准备起始帧。支持首尾帧时同时传入，支持单图时只提供起始帧和明确运动方向。若模型仅支持 9:16 输入，用 `scripts/pack_cover.py extend9x16` 分别扩边。拿到原片后看实际时间轴，选择完整动作段，不照搬示例时间。无工具或授权时换 B 或接收用户提供的原片。本包不含第三方模型 API。

```bash
python3 scripts/make.py --mode A --video original-8s.mp4 --start 0.4 --span 6.3 --story 8 --out video-set
```

## C · 纯代码动画

`bloom` 让三层共 30 片花瓣依次舒展、回收，金线和珠饰随相位变化。配色可独立调整。

```bash
python3 scripts/make.py --mode C --preset bloom --base "#082B33" --gold "#FFE1A1" --accent "#129987" --out jade-set
```

## D · 素材加工与交付

```bash
python3 scripts/make.py --mode D --video clip.mp4 --story 3 --out clip-set
python3 scripts/make.py --image photo.jpg --pendant bow.png --out still-set
```

未指定时间段时用源片前 3 秒。故事取原片开头至指定长度，B/C 独立渲染一整轮。其他参数、单项处理和批次自查见 [命令与验收](references/checks.md)。尺寸和区域见 [模板坐标](references/wechat-2026-official-spec.md)。

交付时把 `upload` 中的封面原件与 `preview` 模拟展示分开，预览按钮、祝福语、人物名不能烧入原片。查看报告和实际图像，重点看运动中是否遮脸、是否闪跳、聊天气泡取景是否合适。对用户说明采用的模式、产物与未完成项。实际创作过程可按输入生成记录，不能捏造来源、版权或过审结果。用户未授权操作微信后台时止于文件交付。
