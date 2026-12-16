[简体中文](README.md)

# WeChat Red Packet Cover

Preview how a single illustration fits the opening screen and the narrow chat bubble. Turn a vertical video into a three-second cover and a longer cover story, or add a matching ornament to both views.

[Download the skill](https://github.com/Jacobzhazha/zhazha-red-packet-cover/releases/latest/download/zhazha-red-packet-cover.zip) · [Design prompts](skills/zhazha-red-packet-cover/templates/prompts.md) · [MIT License](LICENSE)

![A lamb illustration with composition guides, opening screen and chat bubble](assets/preview.png)

## Install as a skill

Unzip the download and place the entire `zhazha-red-packet-cover` folder under `~/.agents/skills/` for Codex or `~/.claude/skills/` for Claude Code. Run `python3 -m pip install -r requirements.txt` inside the folder with the Python environment your assistant uses. Start a new session and try this request with a photo attached.

> Make a WeChat red packet cover from this photo of my cat. Show me the opening screen and chat bubble side by side. Keep both eyes visible in each crop.

## Try the sample locally

Use Python 3.9+ and a Chinese font such as Noto Sans CJK for previews. The script processes local images and videos. For new artwork, use the prompts in your preferred image or video tool.

```bash
git clone https://github.com/Jacobzhazha/zhazha-red-packet-cover.git
cd zhazha-red-packet-cover
python3 -m pip install -r requirements.txt
SCRIPT=skills/zhazha-red-packet-cover/scripts/pack_cover.py
python3 "$SCRIPT" static --input assets/lamb.png --output output/cover.jpg
python3 "$SCRIPT" preview --input output/cover.jpg --sender "小满" --wish "如意" --output output/preview.png
```

Open `output/preview.png`. Swap in your own image or try an eight-second vertical clip. The first command below compresses 6.3 seconds of action into three seconds. The second keeps the full clip for the story.

```bash
python3 "$SCRIPT" video --input clip.mp4 --start 0.4 --src-duration 6.3 --duration 3 --output output/cover.mp4
python3 "$SCRIPT" story --input clip.mp4 --duration 8 --output output/story.mp4
```

Run `python3 "$SCRIPT" --help` to see all eight commands. Use `pendant --help` for ornament sizing and placement.
