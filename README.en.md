[简体中文](README.md)

# WeChat Red Packet Cover

Create a looping GIF from a sequence of still images. The skill uses a video only when you explicitly request it. You can export a silent MP4 for WeChat from the same frames without a video generation model.

[Download the skill](https://github.com/Jacobzhazha/zhazha-red-packet-cover/releases/latest/download/zhazha-red-packet-cover.zip) · [Design prompts](skills/zhazha-red-packet-cover/templates/prompts.md) · [MIT License](LICENSE)

<p align="center"><img src="assets/lantern.gif" width="252" alt="A red lantern swings above the hills"></p>

## Install as a skill

Unzip the download and place the entire `zhazha-red-packet-cover` folder under `~/.agents/skills/` for Codex or `~/.claude/skills/` for Claude Code. Run `python3 -m pip install -r requirements.txt` inside the folder with the Python environment your assistant uses. Start a new session and try this request with a photo attached.

> Make a two-second looping red packet GIF of my cat blinking. Keep the camera still and export an MP4 for WeChat too.

## Try the sample locally

Use Python 3.9+ and a Chinese font such as Noto Sans CJK for previews. The script processes local images and videos. For new artwork, use the prompts in your preferred image or video tool.

```bash
git clone https://github.com/Jacobzhazha/zhazha-red-packet-cover.git
cd zhazha-red-packet-cover
python3 -m pip install -r requirements.txt
SCRIPT=skills/zhazha-red-packet-cover/scripts/pack_cover.py
python3 "$SCRIPT" gif --frames assets/lantern --ping-pong --duration 2 --width 360 --output output/lantern.gif
python3 "$SCRIPT" static --input assets/lamb.png --output output/cover.jpg
python3 "$SCRIPT" preview --input output/cover.jpg --sender "小满" --wish "如意" --output output/preview.png
```

Open `output/lantern.gif` to see 13 images play forward and back over two seconds. Replace the folder with your own numbered files or list images after `--frames` in playback order. Omit `--ping-pong` for one-way motion. Use 1–3 seconds and up to 25 frames per second including the return trip. Add `--wechat-mp4 output/cover.mp4` for a separate upload file.

For a video, select the clip explicitly. The first command compresses 6.3 seconds into a three-second GIF and MP4. The second keeps the full clip for the story.

```bash
python3 "$SCRIPT" gif --video clip.mp4 --start 0.4 --src-duration 6.3 --duration 3 --output output/cover.gif --wechat-mp4 output/cover.mp4
python3 "$SCRIPT" story --input clip.mp4 --duration 8 --output output/story.mp4
```

Run `python3 "$SCRIPT" --help` to see all commands. Use `pendant --help` for ornament sizing and placement.
