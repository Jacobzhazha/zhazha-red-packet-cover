#!/usr/bin/env python3
"""
zhazha-red-packet-cover v3.0.0
微信动态红包封面封装、本地检查与模拟预览

内置 9 个子命令（零本机私有路径依赖，macOS / Linux / Windows 通用）：
1. static      : 智能 等比裁切至精确 957×1278 并压缩至 ≤500KB JPG
2. extend9x16  : 将 3:4 关键帧上下延展为近似 9:16（960×1706），供 AI 视频工具使用不裁边
3. video       : 从 9:16 或 3:4 视频精准裁切/变速压制微信 1–3 秒合规动态 MP4（H.264 / YUV420 / ≤2400kbps）
4. story       : 压制微信官方「封面故事」3:5 满屏视频（720×1200 / ≤15s / ≤1450kbps / ≤10MB）
5. pendant     : 按微信 2026 官方 PSD 坐标自动抠白底并生成破框「封面挂件 1053×1746」与「气泡挂件 480×384」（中段 216px 硬清零）
6. preview     : 按微信 2026 官方 PSD 坐标渲染三视图（安全区校验 + 拆红包页含破框封面挂件 + 聊天气泡含破框气泡挂件）
7. showcase    : 多款成品横向套壳对比拼图
8. proof       : 记录实际输入的 SHA-256、创作者、工具和提示词
9. inspect     : 本地检查视频、图片或挂件。本地通过不能代替平台审核。
"""

import argparse
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

__version__ = "3.0.0"

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

OFFICIAL_W = 957
OFFICIAL_H = 1278
MAX_STATIC_BYTES = 500 * 1024  # 500 KB
MAX_PENDANT_BYTES = 300 * 1024  # 300 KB

# 2026 微信红包封面开放平台官方 PSD 精准像素坐标
PSD_COVER_CANVAS = (1053, 1746)
PSD_COVER_RECT = (48, 114, 1005, 1392)      # 957×1278 主封面位置
PSD_FLAP_RECT = (48, 1264, 1005, 1698)      # 957×434 底部凹弧红包腰封
PSD_WISH_RECT = (189, 363, 863, 602)        # 头像 + 昵称 + 祝福语区
PSD_COIN_RECT = (371, 1215, 683, 1527)      # 312×312 金色「開」钮

PSD_BUBBLE_CANVAS = (735, 384)
PSD_BUBBLE_BODY = (15, 60, 735, 324)        # 720×264 聊天气泡本体
PSD_BUBBLE_PENDANT_POS = (243, 0)           # 480×384 气泡挂件贴合起点
BUBBLE_NON_EDITABLE_Y = (96, 312)           # 顶部 96px 可编辑 / 中段 216px 严禁非透明 / 底部 72px 可编辑

SYSTEM_FONTS = {
    "bold": [
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/simhei.ttf",
    ],
    "regular": [
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simsun.ttc",
    ],
}


def resolve_ffmpeg() -> str:
    """Resolve and execute a version probe even if the PATH binary is for another CPU."""
    candidates = []
    override = os.environ.get("FFMPEG_BIN")
    if override:
        candidates.append(override)
    try:
        import imageio_ffmpeg
        candidates.append(imageio_ffmpeg.get_ffmpeg_exe())
    except (ImportError, RuntimeError, OSError):
        pass
    candidates.append(shutil.which("ffmpeg"))
    for path in dict.fromkeys(candidates):
        if not path:
            continue
        try:
            proc = subprocess.run([path, "-version"], capture_output=True, timeout=10)
            if proc.returncode == 0 and b"ffmpeg version" in proc.stdout:
                return path
        except (OSError, subprocess.TimeoutExpired):
            pass
    raise RuntimeError("找不到可执行的 FFmpeg，请安装 imageio-ffmpeg 或设置 FFMPEG_BIN 指向适配当前系统的版本")


@lru_cache(maxsize=64)
def load_font(weight: str, size: int, custom_font: str = "") -> ImageFont.FreeTypeFont:
    name = "MiSans-Bold.ttf" if weight == "bold" else "MiSans-Regular.ttf"
    candidates = [custom_font, os.environ.get("COVER_FONT"), str(Path.home() / "Library/Fonts" / name),
                  name, "MiSans-Regular.ttf"] + SYSTEM_FONTS.get(weight, SYSTEM_FONTS["regular"])
    for path in candidates:
        if path:
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    raise RuntimeError("未找到中文字体。请安装 MiSans 或设置 COVER_FONT 为本机中文字体路径，再生成预览或过程记录。")


def _duration(header):
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", header)
    return int(match[1])*3600 + int(match[2])*60 + float(match[3]) if match else 0


def _stream_header(header):
    streams = re.findall(r"^\s*Stream #0:\d+[^\n]*?: Video: (.*)$", header, re.M)
    if len(streams) != 1:
        raise ValueError("需要恰好一条可识别的视频轨")
    return streams[0]


def probe_mp4_with_ffmpeg(ffmpeg_exe: str, mp4_path: Path, keep_audio=False) -> dict:
    """Decode the full video and check the local delivery profile. No ffprobe dependency."""
    path = Path(mp4_path)
    with path.open("rb") as f:
        brand = f.read(12)
    if brand[4:8] != b"ftyp" or brand[8:12] == b"qt  ":
        raise ValueError("需要 MP4 文件")
    cmd = [ffmpeg_exe, "-nostdin", "-hide_banner", "-nostats", "-xerror",
           "-i", str(path.resolve()), "-progress", "pipe:1", "-map", "0:v:0"]
    sink = ["-f", "null", "-"]
    result = subprocess.run(cmd + ["-fps_mode", "passthrough"] + sink, capture_output=True, timeout=180)
    if result.returncode and b"Unrecognized option 'fps_mode'" in result.stderr:
        result = subprocess.run(cmd + ["-vsync", "0"] + sink, capture_output=True, timeout=180)
    err = result.stderr.decode("utf-8", "replace")
    stats = result.stdout.decode("ascii", "replace")
    if result.returncode or "progress=end" not in stats:
        raise ValueError("视频解码未完成 " + err[-450:])
    header = err.split("Stream mapping:")[0]
    video = _stream_header(header)
    pixels = re.search(r",\s*([a-z0-9_]+)(?:\([^)]*\))?,\s*(\d{1,6})x(\d{1,6})\b", video)
    rate = re.search(r"\b([\d.]+) fps", video)
    sar = re.search(r"\bSAR (\d+):(\d+)", video)
    duration = _duration(header)
    frames = re.findall(r"^frame=(\d+)", stats, re.M)
    if not (pixels and rate and duration and frames):
        raise ValueError("无法读取视频的尺寸、像素格式、时长、帧数或帧率")
    fmt, width, height = pixels[1], int(pixels[2]), int(pixels[3])
    codec, fps, count = video.split()[0], float(rate[1]), int(frames[-1])
    size = path.stat().st_size
    audio = bool(re.search(r"^\s*Stream #0:\d+[^\n]*?: Audio:", header, re.M))
    rotation = re.search(r"rotation of ([-.\d]+) degrees", header)
    bitrate = size * 8 / duration / 1000
    common = []
    if codec != "h264" or fmt != "yuv420p":
        common.append("需要 H.264 / yuv420p")
    if sar and (sar[1] != sar[2] or not int(sar[1])):
        common.append("需要正方形像素")
    if rotation and float(rotation[1]) % 360:
        common.append("需要消除旋转元数据")
    if not (0 < fps <= 30 and 0 < count and abs(count-duration*fps) < 1.05):
        common.append("帧率超限或解码帧数与时长不一致")
    if audio and not keep_audio:
        common.append("默认交付规格应无音轨")
    checks = {}
    for kind, (w, h, lo, hi, kb, mb) in {
        "video": (960, 1280, 1, 3, 3000, 20), "story": (720, 1200, 0.01, 15, 1600, 10)
    }.items():
        errors = common[:]
        if (width, height) != (w, h):
            errors.append(f"当前输出预设要求 {w}×{h}")
        if not lo <= duration <= hi:
            errors.append(f"时长须在 {lo} 至 {hi} 秒之间")
        if bitrate > kb:
            errors.append(f"文件平均码率超过 {kb} kbps")
        if size > mb*1024*1024:
            errors.append(f"超过 {mb} MB")
        checks[kind] = errors
    return dict(codec=codec, pix_fmt=fmt, width=width, height=height, fps=fps,
                frames=count, sar=sar[1]+":"+sar[2] if sar else "unspecified",
                has_audio=audio, duration_s=duration, bitrate_kbps=round(bitrate, 2),
                size_kb=round(size/1024, 1), size_mb=round(size/1048576, 2),
                wechat_dynamic_compliant=not checks["video"],
                wechat_story_compliant=not checks["story"], checks=checks)


def inspect_file(path, kind, keep_audio=False):
    path = Path(path)
    info = dict(kind=kind, file=str(path))
    errors = []
    if kind in ("video", "story"):
        info.update(probe_mp4_with_ffmpeg(resolve_ffmpeg(), path, keep_audio))
        errors = info.pop("checks")[kind]
    else:
        with Image.open(path) as img:
            img.load()
            size = path.stat().st_size
            info.update(format=img.format, width=img.width, height=img.height,
                        size_kb=round(size/1024, 1))
            dims = {"static": (957, 1278), "cover": (1053, 1746), "bubble": (480, 384)}
            if img.size != dims[kind] or getattr(img, "n_frames", 1) != 1:
                errors.append(f"需要单帧图，尺寸 {dims[kind]}")
            if kind == "static":
                if img.format not in ("JPEG", "PNG") or size > MAX_STATIC_BYTES:
                    errors.append("需要 500 KB 以内的 JPG 或 PNG")
                info["compliant"] = not errors
            else:
                if img.format != "PNG" or size > MAX_PENDANT_BYTES:
                    errors.append("挂件应为不超过 300 KB 的 PNG")
                alpha = img.convert("RGBA").getchannel("A")
                if alpha.getextrema()[0] != 0 or not alpha.getbbox():
                    errors.append("挂件须有透明背景及可见内容")
                if kind == "bubble":
                    count = int(np.count_nonzero(np.asarray(alpha)[96:312]))
                    info["non_editable_nonzero_pixels"] = count
                    if count:
                        errors.append(f"气泡禁区内有 {count} 个非透明像素")
                info["compliant_300kb"] = size <= MAX_PENDANT_BYTES
    return dict(info, ok=not errors, errors=errors)


def cmd_inspect(args):
    info = inspect_file(args.input, args.kind, args.keep_audio)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    if not info["ok"]:
        sys.exit(1)


def smart_crop_3x4(img: Image.Image, y_bias: float = 0.5) -> Image.Image:
    """按静态图的实际像素比例裁切并缩放至 957×1278。"""
    img = ImageOps.exif_transpose(img).convert("RGB")
    return ImageOps.fit(img, (OFFICIAL_W, OFFICIAL_H), Image.Resampling.LANCZOS,
                        centering=(0.5, max(0., min(1., y_bias))))


def save_static_under_500kb(img: Image.Image, output_path: Path) -> dict:
    """循环优化 JPEG 质量，确保最终体积 ≤500KB 且画质最高。"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    best_bytes = None
    used_quality = 95
    for q in [95, 92, 90, 88, 86, 84, 82, 80, 78, 75, 72, 68, 64, 58, 52, 46, 40, 36]:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=q, optimize=True, progressive=False, subsampling=2)
        data = buf.getvalue()
        best_bytes = data
        used_quality = q
        if len(data) <= MAX_STATIC_BYTES:
            break

    if len(best_bytes) > MAX_STATIC_BYTES:
        raise ValueError("压缩后仍超过 500 KB，请简化纹理")
    output_path.write_bytes(best_bytes)
    return {
        "output": str(output_path),
        "width": img.width,
        "height": img.height,
        "quality": used_quality,
        "size_kb": round(len(best_bytes) / 1024, 1),
        "compliant": img.width == OFFICIAL_W and img.height == OFFICIAL_H and len(best_bytes) <= MAX_STATIC_BYTES,
    }


def save_png_under_300kb(img_rgba: Image.Image, output_path: Path) -> dict:
    """保存透明 PNG 且自动确保体积 ≤300KB。"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    img_rgba.save(buf, format="PNG", optimize=True, compress_level=9)
    sz = buf.tell()
    mode_used = "RGBA-32bit"
    if sz > MAX_PENDANT_BYTES:
        for colors in [255, 224, 192, 160, 128, 96, 64]:
            quantized = img_rgba.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
            # Reserve an exact zero-alpha entry so quantization never fills the centre band.
            idx = np.asarray(quantized).copy()
            idx[np.asarray(img_rgba)[:, :, 3] == 0] = 255
            q = Image.frombytes("P", img_rgba.size, idx.tobytes())
            palette = bytearray(quantized.getpalette("RGBA"))
            palette.extend(bytes(1024-len(palette)))
            palette[1020:] = bytes(4)
            q.putpalette(bytes(palette), rawmode="RGBA")
            buf = io.BytesIO()
            q.save(buf, format="PNG", optimize=True, compress_level=9)
            sz = buf.tell()
            mode_used = f"PNG8-alpha-{colors}c"
            if sz <= MAX_PENDANT_BYTES:
                break
    if sz > MAX_PENDANT_BYTES:
        raise ValueError("挂件压缩后仍超过 300 KB，请减小挂件或简化纹理")
    with Image.open(io.BytesIO(buf.getvalue())) as check:
        alpha = check.convert("RGBA").getchannel("A")
        if not alpha.getbbox() or alpha.getextrema()[0] != 0:
            raise ValueError("挂件被裁空或缺少透明背景")
        if check.size == (480, 384) and alpha.crop((0, 96, 480, 312)).getbbox():
            raise ValueError("气泡挂件禁区未完全透明")
    output_path.write_bytes(buf.getvalue())
    return {
        "output": str(output_path),
        "width": img_rgba.width,
        "height": img_rgba.height,
        "size_kb": round(sz / 1024, 1),
        "mode": mode_used,
        "compliant_300kb": sz <= MAX_PENDANT_BYTES,
    }


def matte_white_bg_clean(img: Image.Image, lo: float = 12.0, hi: float = 40.0) -> Image.Image:
    """将纯白底 (#FFFFFF) 挂件图去白边抠转为干净透明通道 RGBA（含边缘反白溢色净化）。"""
    if img.mode == "RGBA":
        a = np.asarray(img)[:, :, 3]
        if (a < 255).any():
            return img
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    diff = 255.0 - arr
    dist = np.sqrt((diff ** 2).mean(axis=2)) * 1.15 + diff.max(axis=2) * 0.45
    alpha = np.clip((dist - lo) / max(1.0, hi - lo), 0.0, 1.0)
    safe_a = np.maximum(alpha, 0.06)[..., None]
    dehalo = np.where(
        (alpha[..., None] > 0.02) & (alpha[..., None] < 0.98),
        (arr - (1.0 - alpha[..., None]) * 255.0) / safe_a,
        arr,
    )
    rgba = np.dstack([np.clip(dehalo, 0, 255), alpha * 255.0]).astype(np.uint8)
    return Image.fromarray(rgba)


def draw_rounded_rect_mask(size: tuple, radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0], size[1]), radius=radius, fill=255)
    return mask


# =========================================================
# 2026 官方 PSD 精准预览渲染器
# =========================================================
def render_official_2026_open_card(
    cover_img: Image.Image,
    pendant_img: Image.Image = None,
    sender: str = "创作者",
    wish: str = "新年快乐，万事胜意",
) -> Image.Image:
    """严格对齐微信 2026 官方 PSD（1053×1746）拆红包页坐标，可选叠入破框封面挂件。"""
    W, H = PSD_COVER_CANVAS
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cov = smart_crop_3x4(cover_img).convert("RGBA")

    card_w, card_h = 957, 1584
    card = Image.new("RGBA", (card_w, card_h), (235, 84, 66, 255))
    card.paste(cov, (0, 0))

    # 顶部轻度暗角渐变，还原微信真实文字可读性保护
    top_luma = np.asarray(cov.crop((0, 150, 957, 480)).convert("L")).mean()
    max_a = 115 if top_luma > 150 else 72
    grad = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(420):
        a = int(max_a * ((1.0 - y / 420.0) ** 1.4))
        gd.line([(0, y), (card_w, y)], fill=(20, 10, 8, a))
    card = Image.alpha_composite(card, grad)

    # 底部官方凹弧红包腰封（四角 y=1150，正中下凹至 y=1268）
    flap = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(flap)
    pts = [(x, 1268 - 118 * (((x - card_w / 2.0) / (card_w / 2.0)) ** 2)) for x in range(0, card_w + 1, 8)]
    fd.polygon([(x, y - 6) for (x, y) in pts] + [(card_w, card_h), (0, card_h)], fill=(95, 16, 12, 68))
    fd.polygon(pts + [(card_w, card_h), (0, card_h)], fill=(235, 84, 66, 255))
    fd.line(pts, fill=(214, 64, 48, 220), width=4)
    card = Image.alpha_composite(card, flap)

    mask = draw_rounded_rect_mask((card_w, card_h), 34)
    card_rounded = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    card_rounded.paste(card, (0, 0), mask)
    canvas.alpha_composite(card_rounded, (48, 114))

    # 图层 03：封面挂件（1053×1746）位于主封面和腰封上方、文字与金币下方
    if pendant_img is not None:
        pend = pendant_img.convert("RGBA")
        if pend.size != (W, H):
            pend = pend.resize((W, H), Image.Resampling.LANCZOS)
        canvas = Image.alpha_composite(canvas, pend)

    # 图层 07–08：祝福语与金色「開」钮（严格 2026 PSD 坐标）
    ui = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ud = ImageDraw.Draw(ui)
    av_sz = 64
    sfont = load_font("bold", 42)
    wfont = load_font("bold", 58)
    stxt = f"{sender}发出的红包"
    sb = ud.textbbox((0, 0), stxt, font=sfont)
    sw = sb[2] - sb[0]
    gap = 18
    rx = (W - (av_sz + gap + sw)) // 2
    ry = 372
    ud.rounded_rectangle((rx, ry, rx + av_sz, ry + av_sz), radius=12, fill=(246, 229, 198, 255))
    af = load_font("bold", 34)
    badge_ch = sender[0] if sender else "红"
    ab = ud.textbbox((0, 0), badge_ch, font=af)
    ud.text((rx + (av_sz - (ab[2] - ab[0])) / 2 - ab[0], ry + (av_sz - (ab[3] - ab[1])) / 2 - ab[1]), badge_ch, font=af, fill=(146, 36, 32, 255))

    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.text((rx + av_sz + gap, ry + (av_sz - (sb[3] - sb[1])) / 2 - sb[1] + 2), stxt, font=sfont, fill=(60, 22, 12, 170))
    wb = ud.textbbox((0, 0), wish, font=wfont)
    ww = wb[2] - wb[0]
    wy = 492
    sd.text(((W - ww) / 2 - wb[0], wy - wb[1] + 3), wish, font=wfont, fill=(60, 22, 12, 180))
    sh = sh.filter(ImageFilter.GaussianBlur(7))
    ui = Image.alpha_composite(ui, sh)
    ud = ImageDraw.Draw(ui)
    ud.text((rx + av_sz + gap, ry + (av_sz - (sb[3] - sb[1])) / 2 - sb[1]), stxt, font=sfont, fill=(252, 232, 192, 255))
    ud.text(((W - ww) / 2 - wb[0], wy - wb[1]), wish, font=wfont, fill=(253, 234, 194, 255))

    cx, cy, r = 527, 1371, 156
    c_sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(c_sh).ellipse((cx - r, cy - r + 8, cx + r, cy + r + 8), fill=(110, 24, 16, 110))
    c_sh = c_sh.filter(ImageFilter.GaussianBlur(12))
    ui = Image.alpha_composite(ui, c_sh)
    ud = ImageDraw.Draw(ui)
    ud.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(235, 205, 154, 255), outline=(247, 226, 188, 255), width=4)
    kf = load_font("bold", 150)
    kb = ud.textbbox((0, 0), "開", font=kf)
    ud.text((cx - (kb[2] - kb[0]) / 2 - kb[0], cy - (kb[3] - kb[1]) / 2 - kb[1] - 4), "開", font=kf, fill=(56, 44, 28, 255))

    return Image.alpha_composite(canvas, ui)


def render_official_2026_bubble(
    cover_img: Image.Image,
    bubble_pendant_img: Image.Image = None,
    sender: str = "创作者",
    wish: str = "新年快乐，万事胜意",
    crop_y_ratio: float = 0.3625,
) -> Image.Image:
    """严格对齐微信 2026 官方气泡 PSD（735×384，挂件贴合于 x=243, y=0）。"""
    W, H = PSD_BUBBLE_CANVAS
    bg = Image.new("RGBA", (W, H), (237, 237, 237, 255))
    bw, bh = 720, 264
    cov = smart_crop_3x4(cover_img)
    cw, ch = cov.size
    crop_h = int(cw * (bh / float(bw)))
    crop_top = max(0, min(ch - crop_h, int(ch * crop_y_ratio)))
    strip = cov.crop((0, crop_top, cw, crop_top + crop_h)).resize((bw, bh), Image.Resampling.LANCZOS).convert("RGBA")

    grad = np.zeros((bh, bw, 4), dtype=np.uint8)
    for x in range(bw):
        t = x / float(bw - 1)
        a = int(235 * max(0.28, (1.0 - t) ** 0.85))
        grad[:, x] = [245, 146, 54, a]
    bub = Image.alpha_composite(strip, Image.fromarray(grad))

    bd = ImageDraw.Draw(bub)
    bd.line([(28, bh - 62), (bw - 28, bh - 62)], fill=(255, 255, 255, 65), width=2)
    bd.rounded_rectangle((42, 34, 138, 152), radius=12, fill=(235, 78, 62, 255))
    bd.ellipse((70, 68, 110, 108), fill=(252, 212, 118, 255))
    yf = load_font("bold", 26)
    yb = bd.textbbox((0, 0), "¥", font=yf)
    bd.text((90 - (yb[2] - yb[0]) / 2 - yb[0], 88 - (yb[3] - yb[1]) / 2 - yb[1]), "¥", font=yf, fill=(224, 72, 56, 255))

    bd.text((168, 74), wish, font=load_font("bold", 38), fill=(255, 255, 255, 255))
    bd.text((42, bh - 48), "微信红包", font=load_font("regular", 28), fill=(255, 240, 224, 235))
    sf = load_font("regular", 26)
    sb = bd.textbbox((0, 0), sender, font=sf)
    bd.text((bw - 36 - (sb[2] - sb[0]), bh - 46), sender, font=sf, fill=(255, 240, 224, 220))

    bg.paste(bub, (15, 60), draw_rounded_rect_mask((bw, bh), 18))
    ImageDraw.Draw(bg).polygon([(0, 112), (16, 98), (16, 126)], fill=(245, 146, 54, 255))

    if bubble_pendant_img is not None:
        bp = bubble_pendant_img.convert("RGBA")
        if bp.size != (480, 384):
            bp = bp.resize((480, 384), Image.Resampling.LANCZOS)
        bg.alpha_composite(bp, PSD_BUBBLE_PENDANT_POS)
    return bg


def render_safezone_card(cover_img: Image.Image, card_w: int) -> Image.Image:
    """渲染 2026 官方安全区标注图（含祝福语区与底部凹弧「開」钮区）。"""
    scale = 2
    cw = card_w * scale
    ch = int(round(card_w * (1278 / 957) * scale))
    base = smart_crop_3x4(cover_img).resize((cw, ch), Image.Resampling.LANCZOS).convert("RGBA")
    ov = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # 2026 PSD: 祝福语在 957×1278 里的 y=248..488 (19.4%..38.2%)；底部腰封与開钮从 y=1101 (86.1%) 起
    top_h = int(ch * (PSD_WISH_RECT[3] - PSD_COVER_RECT[1]) / OFFICIAL_H)
    bot_y = int(ch * (PSD_COIN_RECT[1] - PSD_COVER_RECT[1]) / OFFICIAL_H)
    d.rectangle((0, 0, cw, top_h), fill=(15, 23, 42, 68))
    d.rectangle((0, bot_y, cw, ch), fill=(15, 23, 42, 82))
    dash = 14 * scale
    for x in range(0, cw, dash * 2):
        d.line([(x, top_h), (min(cw, x + dash), top_h)], fill=(255, 240, 120, 235), width=int(2.5 * scale))
        d.line([(x, bot_y), (min(cw, x + dash), bot_y)], fill=(255, 240, 120, 235), width=int(2.5 * scale))

    f = load_font("bold", int(cw * 0.04))
    for txt, ly in [
        ("顶部 0%–38%  头像与祝福语", int(top_h * 0.44)),
        ("中段 38%–86%  主画面", int(ch * 0.40)),
        ("底部 86%–100%  腰封与開钮", int(ch * 0.91)),
    ]:
        bb = d.textbbox((0, 0), txt, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        px, py = 12 * scale, 6 * scale
        bx = (cw - tw) // 2 - px
        d.rounded_rectangle((bx, ly - py, bx + tw + px * 2, ly + th + py), radius=10 * scale, fill=(15, 23, 42, 185))
        d.text((bx + px - bb[0], ly - bb[1]), txt, font=f, fill=(255, 255, 255, 255))

    base = Image.alpha_composite(base, ov)
    out = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    out.paste(base, (0, 0), draw_rounded_rect_mask((cw, ch), 24 * scale))
    return out.resize((card_w, int(round(card_w * (1278 / 957)))), Image.Resampling.LANCZOS)


# =========================================================
# CLI 子命令实现
# =========================================================
def cmd_static(args):
    cropped = smart_crop_3x4(Image.open(args.input), y_bias=args.y_bias)
    info = save_static_under_500kb(cropped, Path(args.output))
    info.update(ok=info["compliant"], errors=[] if info["compliant"] else ["静态图检查未通过"])
    print(json.dumps(info, ensure_ascii=False, indent=2))
    if not info["compliant"]:
        sys.exit(1)


def cmd_extend9x16(args):
    """将 3:4 封面图上下延展为近似 9:16（960×1706），防止 9:16 视频模型裁坏左右主体。"""
    image = ImageOps.exif_transpose(Image.open(args.input)).convert("RGB")
    img = ImageOps.fit(image, (960, 1280), Image.Resampling.LANCZOS, centering=(0.5, args.y_bias))
    arr = np.asarray(img, dtype=np.float32)
    pad_t, pad_b = 213, 213  # 1280 + 426 = 1706
    top_strip = arr[:pad_t, :, :][::-1].copy()
    bot_strip = arr[-pad_b:, :, :][::-1].copy()
    top_col = arr[:16, :, :].mean(axis=0, keepdims=True)
    bot_col = arr[-16:, :, :].mean(axis=0, keepdims=True)
    wt = np.linspace(1.0, 0.0, pad_t)[:, None, None] ** 0.45
    wb = np.linspace(0.0, 1.0, pad_b)[:, None, None] ** 0.45
    top_img = Image.fromarray(np.clip(top_strip * (1.0 - wt) + top_col * wt, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))
    bot_img = Image.fromarray(np.clip(bot_strip * (1.0 - wb) + bot_col * wb, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))

    out = Image.new("RGB", (960, 1706))
    out.paste(top_img, (0, 0))
    out.paste(img, (0, pad_t))
    out.paste(bot_img, (0, pad_t + 1280))
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_path, format="JPEG", quality=95, subsampling=0)
    print(json.dumps({"ok": True, "errors": [], "output": str(out_path), "width": 960, "height": 1706, "inner_3x4_y": [213, 1493]}, ensure_ascii=False, indent=2))


def _audio_chain(speed):
    filters = ["asetpts=PTS-STARTPTS"]
    while speed > 2 or speed < 0.5:
        factor = 2 if speed > 2 else 0.5
        filters.append(f"atempo={factor}")
        speed /= factor
    filters.append(f"atempo={speed:.9f}")
    return ",".join(filters)


def _encode(args, kind):
    ff = resolve_ffmpeg()
    path, out = Path(args.input).resolve(), Path(args.output)
    if not path.is_file():
        raise FileNotFoundError(path)
    is_story = kind == "story"
    w, h = (720, 1200) if is_story else (960, 1280)
    if not (0.04 if is_story else 1) <= args.duration <= (15 if is_story else 3):
        raise ValueError("目标时长超出范围")
    meta = subprocess.run([ff, "-hide_banner", "-nostdin", "-i", str(path)],
                          capture_output=True, timeout=30).stderr.decode("utf-8", "replace")
    length = _duration(meta)
    if not 0 <= args.start < length:
        raise ValueError("源文件时长不可读或起点超出了视频时长")
    available = length - args.start
    requested = getattr(args, "src_duration", 0.)
    if not 0 <= requested <= available + 0.006:
        raise ValueError("截取区间超出源文件，检查 --start 和 --src-duration")
    src = min(available, requested or args.duration)
    nframes = round((src if is_story else args.duration) * 25)
    if nframes < 1 or src < 0.02:
        raise ValueError("所选区间不足一帧")
    duration = nframes / 25
    speed = src / duration
    bias = getattr(args, "crop_y_ratio", None)
    if bias is not None and not 0 <= bias <= 1:
        raise ValueError("--crop-y-ratio 必须在 0 到 1 之间")
    # 按显示比例确定缩放系数，转为正方形像素后再裁切。
    y = "(ih-oh)/2" if bias is None else f"min(ih-oh,ih*{bias:.8f})"
    vf = (f"trim=duration={src:.6f},settb=AVTB,setpts=(PTS-STARTPTS)/{speed:.10f},"
          f"fps=25:round=near,tpad=stop_mode=clone:stop_duration=0.08,trim=end_frame={nframes},"
          f"scale=w='max({w},ceil({h}*dar/2)*2)':h='max({h},ceil({w}/dar/2)*2)':flags=lanczos,"
          f"setsar=1,crop={w}:{h}:(iw-ow)/2:'{y}',format=yuv420p")
    bitrate = getattr(args, "bitrate", 1250)
    if not 100 <= bitrate <= 2700:
        raise ValueError("--bitrate 应在 100 到 2700 kbps 之间")
    out.parent.mkdir(parents=True, exist_ok=True)
    # 在目标卷中暂存并完整解码，避免覆盖上一份可用成品。
    with tempfile.TemporaryDirectory(dir=str(out.parent)) as td:
        staged = Path(td) / "render.mp4"
        for attempt in range(2):
            peak = min(1450 if is_story else 2700, bitrate+250)
            cmd = [ff, "-nostdin", "-loglevel", "error", "-xerror", "-y",
                   "-ss", f"{args.start:.6f}", "-t", f"{src:.6f}", "-i", str(path),
                   "-map", "0:v:0", "-map_metadata", "-1", "-map_chapters", "-1", "-vf", vf,
                   "-t", f"{duration:.6f}", "-c:v", "libx264", "-profile:v", "high",
                   "-level", "4.0", "-pix_fmt", "yuv420p", "-b:v", f"{bitrate}k",
                   "-maxrate", f"{peak}k", "-bufsize", f"{2*bitrate}k", "-movflags", "+faststart"]
            if args.keep_audio:
                cmd += ["-map", "0:a:0?", "-af", _audio_chain(speed), "-c:a", "aac", "-b:a", "128k"]
            else:
                cmd.append("-an")
            result = subprocess.run(cmd+[str(staged)], capture_output=True, timeout=600)
            if result.returncode:
                raise ValueError("转码失败 " + result.stderr.decode("utf-8", "replace")[-600:])
            info = inspect_file(staged, kind, args.keep_audio)
            if info["frames"] != nframes or abs(info["duration_s"] - duration) > 0.005:
                raise ValueError(f'预期 {nframes} 帧、{duration:.2f}s，实际 {info["frames"]} 帧、{info["duration_s"]}s')
            if info["ok"]:
                break
            if attempt or not any("码率" in e for e in info["errors"]):
                raise ValueError("，".join(info["errors"]))
            bitrate = int(bitrate*0.75)
        os.replace(staged, out)
    info.update(file=str(out), output=str(out), speed_factor=round(speed, 5))
    print(json.dumps(info, ensure_ascii=False, indent=2))


def cmd_video(args):
    _encode(args, "video")


def cmd_story(args):
    _encode(args, "story")


def cmd_pendant(args):
    """按微信 2026 官方 PSD 坐标生成破框「封面挂件 1053×1746」或「气泡挂件 480×384」（自动清零 216px 禁区）。"""
    if not 0 <= args.matte_lo < args.matte_hi:
        raise ValueError("白底抠图阈值需满足 0 <= matte-lo < matte-hi")
    if min(args.width, args.height) < 0 or max(args.width, args.height) > 4096:
        raise ValueError("挂件尺寸超出范围")
    raw = ImageOps.exif_transpose(Image.open(args.input)).convert("RGBA")
    orn = matte_white_bg_clean(raw, lo=args.matte_lo, hi=args.matte_hi) if not args.skip_matte else raw.convert("RGBA")
    bbox = orn.getbbox()
    if not bbox:
        raise RuntimeError("输入挂件素材有效透明区域为空，请检查图片或调低 --matte-lo")
    orn = orn.crop(bbox)
    if args.rotate:
        orn = orn.rotate(args.rotate, resample=Image.Resampling.BICUBIC, expand=True)
        orn = orn.crop(orn.getbbox())

    ow, oh = orn.size
    if args.kind == "cover":
        canvas = Image.new("RGBA", PSD_COVER_CANVAS, (0, 0, 0, 0))
        if args.anchor == "top-center":
            target_h = int(args.height or 146)
            scale = min(target_h / oh, 1041 / ow)
            nw = max(1, round(ow * scale))
            target_h = max(1, round(oh * scale))
            resized = orn.resize((nw, target_h), Image.Resampling.LANCZOS)
            px = (1053 - nw) // 2 + args.offset_x
            py = max(0, args.offset_y)
        else:  # top-right
            target_w = int(args.width or 435)
            scale = min(target_w / ow, 1730 / oh)
            nh = max(1, round(oh * scale))
            target_w = max(1, round(ow * scale))
            resized = orn.resize((target_w, nh), Image.Resampling.LANCZOS)
            px = 1053 - target_w - 6 + args.offset_x
            py = 8 + args.offset_y
        canvas.alpha_composite(resized, (px, py))
        info = save_png_under_300kb(canvas, Path(args.output))
        info["kind"] = "cover-pendant-1053x1746"
        info["placed_box"] = [px, py, px + resized.width, py + resized.height]
    else:  # bubble
        canvas = Image.new("RGBA", (480, 384), (0, 0, 0, 0))
        max_h = min(92, int(args.height or 88))
        scale = min(max_h / oh, 448 / ow)
        nw = max(1, round(ow*scale))
        max_h = max(1, round(oh*scale))
        resized = orn.resize((nw, max_h), Image.Resampling.LANCZOS)
        if args.anchor == "top-center":
            px = (480 - nw) // 2 + args.offset_x
        else:
            px = 480 - nw - 16 + args.offset_x
        py = max(0, min(95 - max_h, 3 + args.offset_y))
        canvas.alpha_composite(resized, (px, py))
        # 硬清零中段 216px 不可编辑区（y=96..311），避免官方上传校验报错
        arr = np.asarray(canvas).copy()
        arr[BUBBLE_NON_EDITABLE_Y[0]:BUBBLE_NON_EDITABLE_Y[1], :, 3] = 0
        canvas = Image.fromarray(arr)
        info = save_png_under_300kb(canvas, Path(args.output))
        info["kind"] = "bubble-pendant-480x384"
        info["non_editable_nonzero_pixels"] = int((np.asarray(Image.open(args.output).convert("RGBA"))[96:312, :, 3] > 0).sum())

    info.update(ok=True, errors=[])
    print(json.dumps(info, ensure_ascii=False, indent=2))


def cmd_preview(args):
    """生成安全区、拆红包与聊天气泡的三视图模拟预览。"""
    if args.bubble_pendant and not args.cover_pendant:
        raise ValueError("气泡挂件需配套封面挂件")
    for path, kind in [(args.cover_pendant, "cover"), (args.bubble_pendant, "bubble")]:
        if path:
            result = inspect_file(path, kind)
            if not result["ok"]:
                raise ValueError("，".join(result["errors"]))
    cover = Image.open(args.input).convert("RGB")
    cov_pend = Image.open(args.cover_pendant).convert("RGBA") if args.cover_pendant else None
    bub_pend = Image.open(args.bubble_pendant).convert("RGBA") if args.bubble_pendant else None

    p1 = render_safezone_card(cover, 320)
    open_card = render_official_2026_open_card(cover, cov_pend, args.sender, args.wish)
    ow = 320
    oh = int(round(ow * (1746 / 1053.0)))
    p2 = open_card.resize((ow, oh), Image.Resampling.LANCZOS)
    bub_card = render_official_2026_bubble(cover, bub_pend, args.sender, args.wish, getattr(args,"bubble_y",.3625))
    bw = 520
    bh = int(round(bw * (384 / 735.0)))
    p3 = bub_card.resize((bw, bh), Image.Resampling.LANCZOS)

    total_w = 42 * 2 + 320 + 36 + ow + 36 + bw
    total_h = 92 + max(p1.height, oh, bh + 80) + 46
    canvas = Image.new("RGBA", (total_w, total_h), (246, 244, 237, 255))
    d = ImageDraw.Draw(canvas)
    ft = load_font("bold", 23)
    fs = load_font("regular", 15)

    x1 = 42
    d.text((x1, 24), "01 2026 安全区校验", font=ft, fill=(24, 24, 27, 255))
    d.text((x1, 56), "核对祝福语与底部「開」钮", font=fs, fill=(102, 108, 120, 255))
    canvas.paste(p1, (x1, 106), p1)

    x2 = x1 + 320 + 36
    d.text((x2, 24), "02 拆红包模拟预览", font=ft, fill=(24, 24, 27, 255))
    d.text((x2, 56), "对齐 1053×1746 官方坐标", font=fs, fill=(102, 108, 120, 255))
    d.rounded_rectangle((x2 - 10, 96, x2 + ow + 10, 96 + oh + 16), radius=18, fill=(28, 30, 36, 255))
    canvas.alpha_composite(p2, (x2, 104))

    x3 = x2 + ow + 36
    d.text((x3, 24), "03 聊天气泡模拟预览", font=ft, fill=(24, 24, 27, 255))
    d.text((x3, 56), "对齐 735×384 与 480×384 禁区", font=fs, fill=(102, 108, 120, 255))
    d.rounded_rectangle((x3 - 10, 120, x3 + bw + 10, 120 + bh + 20), radius=18, fill=(237, 237, 237, 255))
    canvas.paste(p3, (x3, 130), p3)

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out, format="PNG", optimize=True)
    print(json.dumps({"ok": True, "errors": [], "output": str(out), "width": total_w, "height": total_h}, ensure_ascii=False, indent=2))


def cmd_showcase(args):
    paths = [Path(p) for p in args.inputs]
    labels = args.labels or [p.stem for p in paths]
    if len(labels) < len(paths):
        labels += [p.stem for p in paths[len(labels):]]

    n = len(paths)
    card_w = 290
    card_h = int(round(card_w * (1746 / 1053.0)))
    gap, pad_x, pad_top, label_h, pad_bot = 26, 36, 36, 52, 24
    total_w = pad_x * 2 + card_w * n + gap * (n - 1)
    total_h = pad_top + card_h + label_h + pad_bot

    canvas = Image.new("RGBA", (total_w, total_h), (246, 244, 237, 255))
    d = ImageDraw.Draw(canvas)
    lf = load_font("bold", 19)

    for i, (p, lab) in enumerate(zip(paths, labels)):
        card = render_official_2026_open_card(Image.open(p).convert("RGB"), None, args.sender, args.wish)
        card_s = card.resize((card_w, card_h), Image.Resampling.LANCZOS)
        x = pad_x + i * (card_w + gap)
        d.rounded_rectangle((x - 8, pad_top - 8, x + card_w + 8, pad_top + card_h + 8), radius=16, fill=(28, 30, 36, 255))
        canvas.alpha_composite(card_s, (x, pad_top))
        bb = d.textbbox((0, 0), lab, font=lf)
        d.text((x + (card_w - (bb[2] - bb[0])) / 2 - bb[0], pad_top + card_h + 20 - bb[1]), lab, font=lf, fill=(24, 24, 27, 255))

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out, format="PNG", optimize=True)
    print(json.dumps({"ok": True, "errors": [], "output": str(out), "width": total_w, "height": total_h, "count": n}, ensure_ascii=False, indent=2))


def _wrap(text, font, max_width):
    """Wrap on measured glyph widths without truncating the source prompt."""
    lines = []
    measure = ImageDraw.Draw(Image.new("L", (1, 1)))
    if len(text)>20000:
        raise ValueError("单字段超过 2 万字，请拆分创作记录")
    for part in text.splitlines():
        line = ""
        for token in re.findall(r"[a-zA-Z0-9]+(?:[-'][a-zA-Z0-9]+)*|.",part):
            if line and measure.textlength(line+token,font=font)>max_width:
                lines.append(line.rstrip())
                line = ""
            if not line and token.isspace():continue
            for char in token:
                if line and measure.textlength(line+char,font=font)>max_width:
                    lines.append(line)
                    line = ""
                line+=char
        lines.append(line)
    return lines


def cmd_proof(args):
    """Show declared process details alongside the actual input hash without asserting ownership."""
    inp, out = Path(args.input), Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(inp) as raw:
        cover = ImageOps.exif_transpose(raw).convert("RGB")
    sha = hashlib.sha256(inp.read_bytes()).hexdigest()
    timestamp = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    header = load_font("bold", 34)
    label = load_font("bold", 20)
    body = load_font("regular", 20)
    small = load_font("regular", 16)
    entries = [("创作者", args.author), ("主题与风格", args.style),
               ("使用工具", args.tool), ("创作步骤或提示词", args.prompt)]
    fields = [(k, _wrap(v, body, 748)) for k, v in entries]
    W = 1280
    H = max(820, 148 + sum(62 + len(lines)*32 for _, lines in fields))
    if H > 20000:
        raise ValueError("记录过长，请缩短提示词或拆分记录")
    canvas = Image.new("RGB", (W, H), "#F8F7F2")
    d = ImageDraw.Draw(canvas)
    d.text((46, 30), "微信红包封面 · 创作过程记录", font=header, fill="#222429")
    d.text((46, 84), "记录时间  " + timestamp, font=small, fill="#595F69")
    cover.thumbnail((360, 484), Image.Resampling.LANCZOS)
    canvas.paste(cover, (46, 144))
    d.text((46, 650), f"输入图像   {raw.width} × {raw.height} px", font=body, fill="#272A31")
    d.text((46, 696), "SHA-256", font=label, fill="#315CFF")
    for i in range(2):
        d.text((46, 730+i*25), sha[i*32:(i+1)*32], font=small, fill="#494F56")
    y = 144
    for key, lines in fields:
        d.text((468, y), key, font=label, fill="#315CFF")
        y += 34
        for line in lines:
            d.text((468, y), line, font=body, fill="#252930")
            y += 32
        y += 28
    canvas.save(out, format="PNG", optimize=True)
    print(json.dumps(dict(ok=True, errors=[], output=str(out), width=W, height=H, sha=sha, recorded_at=timestamp),
                     ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description="zhazha-red-packet-cover v3.0.0 微信动态红包封面全流程脚本")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_st = sub.add_parser("static", help="生成 957×1278 ≤500KB 官方静态封面 JPG")
    p_st.add_argument("--input", required=True)
    p_st.add_argument("--output", required=True)
    p_st.add_argument("--y-bias", type=float, default=0.5)
    p_st.set_defaults(func=cmd_static)

    p_ex = sub.add_parser("extend9x16", help="将 3:4 封面图上下延展为近似 9:16（960×1706）供视频生成使用")
    p_ex.add_argument("--input", required=True)
    p_ex.add_argument("--output", required=True)
    p_ex.add_argument("--y-bias", type=float, default=0.5)
    p_ex.set_defaults(func=cmd_extend9x16)

    p_vi = sub.add_parser("video", help="裁切/变速压制微信 1–3 秒动态封面 MP4")
    p_vi.add_argument("--input", required=True)
    p_vi.add_argument("--output", required=True)
    p_vi.add_argument("--start", type=float, default=0.0)
    p_vi.add_argument("--src-duration", type=float, default=0.0, help="源视频截取时长（填 >3 可自动加速压进 3 秒）")
    p_vi.add_argument("--duration", type=float, default=3.0, help="输出目标时长（1.0–3.0 秒）")
    p_vi.add_argument("--crop-y-ratio", type=float, default=None, help="默认按实际比例居中裁切；可显式指定顶边距占源画面高度比例")
    p_vi.add_argument("--bitrate", type=int, default=2200, help="目标视频码率 kbps（默认 2200，安全低于 3000 上限）")
    p_vi.add_argument("--keep-audio", action="store_true")
    p_vi.set_defaults(func=cmd_video)

    p_sy = sub.add_parser("story", help="压制微信官方 3:5 满屏封面故事 MP4（720×1200 ≤15s ≤1600kbps）")
    p_sy.add_argument("--input", required=True)
    p_sy.add_argument("--output", required=True)
    p_sy.add_argument("--start", type=float, default=0.0)
    p_sy.add_argument("--duration", type=float, default=8.0)
    p_sy.add_argument("--keep-audio", action="store_true")
    p_sy.set_defaults(func=cmd_story)

    p_pd = sub.add_parser("pendant", help="按 2026 官方 PSD 坐标生成破框封面挂件（1053×1746）或气泡挂件（480×384）")
    p_pd.add_argument("--kind", choices=["cover", "bubble"], required=True)
    p_pd.add_argument("--input", required=True, help="纯白底或透明底挂件元素图")
    p_pd.add_argument("--output", required=True)
    p_pd.add_argument("--anchor", choices=["top-center", "top-right"], default="top-center")
    p_pd.add_argument("--width", type=int, default=0)
    p_pd.add_argument("--height", type=int, default=0)
    p_pd.add_argument("--offset-x", type=int, default=0)
    p_pd.add_argument("--offset-y", type=int, default=0)
    p_pd.add_argument("--rotate", type=float, default=0.0)
    p_pd.add_argument("--matte-lo", type=float, default=12.0)
    p_pd.add_argument("--matte-hi", type=float, default=40.0)
    p_pd.add_argument("--skip-matte", action="store_true")
    p_pd.set_defaults(func=cmd_pendant)

    p_pr = sub.add_parser("preview", help="渲染 2026 PSD 坐标模拟三视图（支持叠入破框封面挂件与气泡挂件）")
    p_pr.add_argument("--input", required=True)
    p_pr.add_argument("--output", required=True)
    p_pr.add_argument("--cover-pendant", default="")
    p_pr.add_argument("--bubble-pendant", default="")
    p_pr.add_argument("--bubble-y", type=float, default=.3625, help="模拟气泡从图片高度的几成开始取景")
    p_pr.add_argument("--sender", default="创作者")
    p_pr.add_argument("--wish", default="新年快乐，万事胜意")
    p_pr.set_defaults(func=cmd_preview)

    p_sh = sub.add_parser("showcase", help="生成多款成品横排套壳展示拼图")
    p_sh.add_argument("--inputs", nargs="+", required=True)
    p_sh.add_argument("--labels", nargs="*")
    p_sh.add_argument("--sender", default="创作者")
    p_sh.add_argument("--wish", default="新年快乐，万事胜意")
    p_sh.add_argument("--output", required=True)
    p_sh.set_defaults(func=cmd_showcase)

    p_pf = sub.add_parser("proof", help="生成 创作过程记录图")
    p_pf.add_argument("--input", required=True)
    p_pf.add_argument("--output", required=True)
    p_pf.add_argument("--style", required=True)
    p_pf.add_argument("--tool", default="zhazha-red-packet-cover v3.0.0")
    p_pf.add_argument("--author", required=True)
    p_pf.add_argument("--prompt", required=True)
    p_pf.set_defaults(func=cmd_proof)

    p_in = sub.add_parser("inspect", help="完整解码并检查本地预设，挂件需分别检查")
    p_in.add_argument("--input", required=True)
    p_in.add_argument("--kind", required=True, choices=["static", "cover", "bubble", "video", "story"])
    p_in.add_argument("--keep-audio", action="store_true", help="允许原片音轨")
    p_in.set_defaults(func=cmd_inspect)

    args = parser.parse_args()
    try:
        if hasattr(args, "output"):
            if Path(args.output).is_symlink():
                raise ValueError("输出路径是符号链接，请指定独立的成品路径")
            inputs = getattr(args, "inputs", None) or [getattr(args, "input", "")]
            inputs = inputs + [getattr(args, key, "") for key in ("cover_pendant", "bubble_pendant")]
            dest = Path(args.output)
            for path in filter(bool, inputs):
                if dest.resolve() == Path(path).resolve() or (dest.exists() and dest.samefile(path)):
                    raise ValueError("输出不能覆盖输入，请换一个文件名")
        if hasattr(args, "y_bias") and not 0 <= args.y_bias <= 1:
            raise ValueError("--y-bias 必须在 0 到 1 之间")
        args.func(args)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}, ensure_ascii=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
