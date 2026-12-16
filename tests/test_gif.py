import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageSequence

SCRIPT = Path(__file__).resolve().parents[1] / "skills/zhazha-red-packet-cover/scripts/pack_cover.py"


class CoverGifTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.gif = self.root / "test.gif"
        for name, rgb in [("1", "red"), ("2", "green"), ("10", "blue")]:
            Image.new("RGB", (72, 96), rgb).save(self.root / (name + ".png"))

    def render(self, *args, success=True, env=None):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "gif", "--output", "test.gif", "--width", "240", *args],
            cwd=self.root, env=env, capture_output=True, text=True)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)

    def colors(self):
        with Image.open(self.gif) as gif:
            self.assertEqual(gif.size, (240, 320))
            self.assertEqual(gif.info["loop"], 0)
            result = []
            for frame in ImageSequence.Iterator(gif):
                rgb = frame.convert("RGB").getpixel((120, 160))
                result.append(rgb.index(max(rgb)))
            return result

    def test_natural_order_and_ping_pong_without_ffmpeg(self):
        env = dict(os.environ, FFMPEG_BIN=sys.executable)
        info = self.render("--frames", ".", "--duration", "1.75", "--ping-pong", env=env)
        self.assertEqual(info["duration_s"], 1.75)
        self.assertEqual(self.colors(), [0, 1, 2, 1])

    def test_manual_order(self):
        self.render("--frames", "10.png", "2.png", "1.png")
        self.assertEqual(self.colors(), [2, 1, 0])

    def test_invalid_sources_and_times(self):
        for args in [("--frames", "1.png"), ("--frames", "1.png", "1.png"),
                     ("--frames", ".", "--video", "clip.mp4"),
                     ("--frames", ".", "--duration", "4"),
                     ("--video", "clip.mp4", "--start", "-1")]:
            with self.subTest(args=args):
                self.render(*args, success=False)
                self.assertFalse(self.gif.exists())

    def test_video_round_trip(self):
        info = self.render("--frames", ".", "--duration", "2", "--wechat-mp4", "clip.mp4")
        self.assertTrue(info["mp4"]["wechat_dynamic_compliant"])
        video = self.render("--video", "clip.mp4", "--src-duration", "2", "--duration", "1")
        self.assertEqual(video["source"], "video")
        self.assertEqual(video["duration_s"], 1)
        colors = self.colors()
        self.assertEqual((colors[0], colors[-1]), (0, 2))
        self.assertIn(1, colors)


if __name__ == "__main__":
    unittest.main()
