<div align="center">
  <h1>WeChat Red Packet Cover</h1>
  <p>Make a three-second animated cover from a photo, a transparent illustration or the built-in artwork.</p>
  <p><a href="https://github.com/Jacobzhazha/zhazha-red-packet-cover/releases/latest/download/zhazha-red-packet-cover.zip"><strong>Download the skill</strong></a> · <a href="README.md">简体中文</a> · <a href="LICENSE">MIT License</a></p>
</div>

<p align="center">
  <img src="assets/portal-preview.gif" width="31%" alt="Red doors open to reveal a lotus">
  <img src="assets/koi-preview.gif" width="31%" alt="Two koi circle a pond">
  <img src="assets/bloom-preview.gif" width="31%" alt="A gold and jade flower unfolds">
</p>

All three animations render locally without a video model or API key. The previews simulate the opening screen. The exported artwork leaves the sender, greeting and button to WeChat.

## Install as a skill

Unzip the [skill package](https://github.com/Jacobzhazha/zhazha-red-packet-cover/releases/latest/download/zhazha-red-packet-cover.zip) and put the whole `zhazha-red-packet-cover` folder in `~/.agents/skills/` for Codex or `~/.claude/skills/` for Claude Code. Run `python3 -m pip install -r requirements.txt` inside the skill folder using the Python environment your assistant can access. Start a new session with file and terminal access and try this request.

> Make a red packet cover with the built-in koi and lotus. Show me the opening animation and chat bubble. Include a five-second cover story and both ornaments.

## Run the koi example locally

Download the [source code](https://github.com/Jacobzhazha/zhazha-red-packet-cover/archive/refs/heads/main.zip). Run these commands from the repository root with Python 3.9 or later. On Windows you can use `py -3` in place of `python3`.

```bash
python3 -m pip install -r requirements.txt
python3 skills/zhazha-red-packet-cover/scripts/make.py --doctor
python3 skills/zhazha-red-packet-cover/scripts/make.py --demo --story 5 --motion-preview --sender "渣渣的赛博宇宙" --wish "年年有余，岁岁安康" --out koi-sample
```

Open `koi-sample/preview/wechat.mp4` to see the animation and `preview/layout.png` to check the [chat bubble crop](assets/koi-layout.png). Choose either `upload/cover.mp4` or `upload/cover.jpg` for the main cover. The story and ornaments are in the same folder. Choose a new output directory for each run.

## Use your own artwork

| Input | Option | Result |
| --- | --- | --- |
| Family portrait | `--preset portal --background family.jpg` | Doors open onto the photo |
| Transparent pet portrait | `--preset theatre --hero cat.png --pendant cat.png` | A stage entrance and two ornaments |
| Layered illustrations | `--scene skills/zhazha-red-packet-cover/templates/duet.json` | A sample with independent motion paths |
| Colors | `--preset bloom --base "#082B33" --gold "#FFE1A1" --accent "#129987"` | A flower opens and closes |
| Existing video | `--video clip.mp4 --start 0.4 --span 6.3` | A 6.3-second excerpt compressed to three seconds |

Replace `--demo --story 5` in the example with one of these options. Set `COVER_FONT` to a Chinese font file if needed, or `FFMPEG_BIN` to an FFmpeg executable with libx264 support.

[Skill guide](skills/zhazha-red-packet-cover/SKILL.md) · [Layer animation](skills/zhazha-red-packet-cover/references/animation.md) · [Design ideas](skills/zhazha-red-packet-cover/templates/styles.md)
