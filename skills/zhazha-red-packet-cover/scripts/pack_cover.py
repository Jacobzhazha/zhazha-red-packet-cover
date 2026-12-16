#!/usr/bin/env python3
"""微信红包封面的图片处理、视频转码与版式预览。"""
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
import textwrap
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

OFFICIAL_W = 957
OFFICIAL_H = 1278
MAX_STATIC_BYTES = 500 * 1024  # 500 KB
MAX_PENDANT_BYTES = 300 * 1024  # 300 KB

# 2026 微信红包封面开放平台PSD 像素坐标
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
    """优先使用环境变量 FFMPEG_BIN 或 imageio-ffmpeg 内置二进制（兼容 Apple Silicon），再回退系统 PATH。"""
    env_bin = os.environ.get("FFMPEG_BIN", "").strip()
    if env_bin and os.path.exists(env_bin):
        return env_bin
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    raise RuntimeError("未找到可用的 ffmpeg，请安装 `pip install imageio-ffmpeg` 或配置系统 ffmpeg")


def load_font(weight: str, size: int, custom_font: str = "") -> ImageFont.FreeTypeFont:
    candidates = ([custom_font] if custom_font else []) + SYSTEM_FONTS.get(weight, SYSTEM_FONTS["regular"])
    for p in candidates:
        if p and os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def probe_mp4_with_ffmpeg(ffmpeg_exe: str, mp4_path: Path) -> dict:
    """直接用 ffmpeg -i 解析编码、像素格式、尺寸、时长与码率（不依赖 ffprobe）。"""
    proc = subprocess.run([ffmpeg_exe, "-i", str(mp4_path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    txt = proc.stderr.decode("utf-8", errors="ignore")
    dur_m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    br_m = re.search(r"bitrate:\s*(\d+)\s*kb/s", txt)
    vid_m = re.search(r"Video:\s*([a-zA-Z0-9_]+).*?,\s*([a-zA-Z0-9_]+)(?:\([^)]*\))?,\s*(\d+)x(\d+)", txt)
    dur = int(dur_m.group(1)) * 3600 + int(dur_m.group(2)) * 60 + float(dur_m.group(3)) if dur_m else 0.0
    br = int(br_m.group(1)) if br_m else 0
    codec = vid_m.group(1) if vid_m else ""
    pix_fmt = vid_m.group(2) if vid_m else ""
    width = int(vid_m.group(3)) if vid_m else 0
    height = int(vid_m.group(4)) if vid_m else 0
    size_bytes = mp4_path.stat().st_size
    return {
        "codec": codec,
        "pix_fmt": pix_fmt,
        "width": width,
        "height": height,
        "duration_s": round(dur, 2),
        "bitrate_kbps": br,
        "size_kb": round(size_bytes / 1024, 1),
        "size_mb": round(size_bytes / (1024 * 1024), 2),
        "wechat_dynamic_compliant": (
            codec == "h264"
            and pix_fmt == "yuv420p"
            and 1.0 <= dur <= 3.05
            and width < 2160
            and height < 3840
            and br <= 3000
            and size_bytes <= 20 * 1024 * 1024
        ),
        "wechat_story_compliant": (
            codec == "h264"
            and pix_fmt == "yuv420p"
            and dur <= 15.05
            and width >= 720
            and br <= 1600
            and size_bytes <= 10 * 1024 * 1024
        ),
    }


def smart_crop_3x4(img: Image.Image, y_bias: float = 0.5) -> Image.Image:
    """将任意图片无拉伸裁切并缩放至 957×1278。"""
    img = ImageOps.exif_transpose(img).convert("RGB")
    w, h = img.size
    target_ratio = OFFICIAL_W / OFFICIAL_H
    cur_ratio = w / h

    if cur_ratio > target_ratio:
        new_w = int(round(h * target_ratio))
        left = max(0, (w - new_w) // 2)
        crop_box = (left, 0, left + new_w, h)
    else:
        new_h = int(round(w / target_ratio))
        max_top = max(0, h - new_h)
        top = int(round(max_top * max(0.0, min(1.0, y_bias))))
        crop_box = (0, top, w, top + new_h)

    return img.crop(crop_box).resize((OFFICIAL_W, OFFICIAL_H), Image.Resampling.LANCZOS)


def save_static_under_500kb(img: Image.Image, output_path: Path) -> dict:
    """循环优化 JPEG 质量，确保最终体积 ≤500KB 且画质最高。"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    best_bytes = None
    used_quality = 95
    for q in [95, 92, 90, 88, 86, 84, 82, 80, 78, 75, 72, 68, 64]:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=q, optimize=True, progressive=True, subsampling=1)
        data = buf.getvalue()
        best_bytes = data
        used_quality = q
        if len(data) <= MAX_STATIC_BYTES:
            break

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
    img_rgba.save(output_path, format="PNG", optimize=True, compress_level=9)
    sz = output_path.stat().st_size
    mode_used = "RGBA-32bit"
    if sz > MAX_PENDANT_BYTES:
        for colors in [256, 224, 192, 160, 128]:
            q = img_rgba.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
            q.save(output_path, format="PNG", optimize=True, compress_level=9)
            sz = output_path.stat().st_size
            mode_used = f"PNG8-alpha-{colors}c"
            if sz <= MAX_PENDANT_BYTES:
                break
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
        if (a < 250).any():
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
# 2026 PSD 预览渲染器
# =========================================================
def render_official_2026_open_card(
    cover_img: Image.Image,
    pendant_img: Image.Image = None,
    sender: str = "创作者",
    wish: str = "新年快乐，万事胜意",
) -> Image.Image:
    """模拟微信 2026 PSD（1053×1746）拆红包页坐标，可选叠入破框封面挂件。"""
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

    # 底部凹弧红包腰封（四角 y=1150，正中下凹至 y=1268）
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
    """模拟微信 2026 气泡 PSD（735×384，挂件贴合于 x=243, y=0）。"""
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
    """渲染 2026 安全区标注图（含祝福语区与底部凹弧「開」钮区）。"""
    scale = 2
    cw = card_w * scale
    ch = int(round(card_w * (1278 / 957) * scale))
    base = smart_crop_3x4(cover_img).resize((cw, ch), Image.Resampling.LANCZOS).convert("RGBA")
    ov = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # 2026 PSD: 祝福语在 957×1278 里的 y=248..488 (19.4%..38.2%)；底部腰封与開钮从 y=1101 (86.1%) 起
    top_h = int(ch * 0.36)
    bot_y = int(ch * 0.85)
    d.rectangle((0, 0, cw, top_h), fill=(15, 23, 42, 68))
    d.rectangle((0, bot_y, cw, ch), fill=(15, 23, 42, 82))
    dash = 14 * scale
    for x in range(0, cw, dash * 2):
        d.line([(x, top_h), (min(cw, x + dash), top_h)], fill=(255, 240, 120, 235), width=int(2.5 * scale))
        d.line([(x, bot_y), (min(cw, x + dash), bot_y)], fill=(255, 240, 120, 235), width=int(2.5 * scale))

    f = load_font("bold", int(cw * 0.04))
    for txt, ly in [
        ("顶部 0%–36%：头像与祝福语留白区", int(top_h * 0.44)),
        ("底部 85%–100%：腰封与「開」钮区", int(ch * 0.91)),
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
    print(json.dumps(info, ensure_ascii=False, indent=2))
    if not info["compliant"]:
        sys.exit(1)


def cmd_extend9x16(args):
    """将 3:4 封面图上下无缝延展为约 9:16（960×1706），防止 9:16 视频模型裁坏左右主体。"""
    img = smart_crop_3x4(Image.open(args.input), y_bias=args.y_bias).resize((960, 1280), Image.Resampling.LANCZOS)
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
    print(json.dumps({"output": str(out_path), "width": 960, "height": 1706, "inner_3x4_y": [213, 1493]}, ensure_ascii=False, indent=2))


def frame_paths(values):
    paths = [Path(value) for value in values]
    if len(paths) == 1 and paths[0].is_dir():
        def key(p):
            return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.name.casefold())]

        extensions = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
        paths = sorted((p for p in paths[0].iterdir() if p.is_file()
                        and not p.name.startswith(".") and p.suffix.lower() in extensions), key=key)
    if len(paths) < 2:
        raise ValueError("请提供至少两张不同的静态图，或指定存放序列帧的目录")
    return paths


def load_stills(paths, size):
    frames = []
    for path in paths:
        with Image.open(path) as src:
            if getattr(src, "is_animated", False):
                raise ValueError(f"{path} 是动图，请使用静态帧")
            img = ImageOps.exif_transpose(src)
            if "A" in img.getbands() or "transparency" in img.info:
                bg = Image.new("RGBA", img.size, "#ffffff")
                img = Image.alpha_composite(bg, img.convert("RGBA"))
            frames.append(ImageOps.fit(img.convert("RGB"), size, Image.Resampling.LANCZOS))
    return frames


def read_video_frames(args, size, count):
    width, height = size
    length = args.src_duration or args.duration
    vf = (f"setpts=PTS-STARTPTS,fps={count}/{length:.6f},"
          f"scale={width}:{height}:force_original_aspect_ratio=increase,"
          f"crop={width}:{height},setsar=1")
    cmd = [resolve_ffmpeg(), "-v", "error", "-nostdin", "-ss", str(args.start),
           "-t", str(length), "-i", str(Path(args.video).resolve()), "-an", "-vf", vf,
           "-frames:v", str(count), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    frames = []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        while True:
            buf = proc.stdout.read(width * height * 3)
            if not buf:
                break
            frames.append(Image.frombytes("RGB", size, buf))
        if proc.wait() or len(frames) < 2:
            raise ValueError("无法读取足够的视频帧，请检查素材、起点和截取长度")
    if args.src_duration and len(frames) < count - 1:
        raise ValueError("视频片段不足指定长度，请缩短 --src-duration")
    return frames


def save_loop(frames, size, duration, out):
    # 统一调色板，减少静止背景在帧间的色彩跳动。
    samples = Image.new("RGB", (96, 128 * len(frames)))
    for i, frame in enumerate(frames):
        samples.paste(frame.resize((96, 128), Image.Resampling.BOX), (0, 128 * i))
    palette = samples.quantize(colors=256)
    images = [frame.resize(size, Image.Resampling.LANCZOS).quantize(
        palette=palette, dither=Image.Dither.NONE) for frame in frames]
    first = images[0].tobytes()
    if all(im.tobytes() == first for im in images[1:]):
        raise ValueError("所有帧显示相同，请提供有动作变化的画面")
    # GIF 以 1/100 秒计时，按累计时间取整，避免循环时长漂移。
    ticks = [round(i * duration * 100 / len(images)) for i in range(len(images) + 1)]
    delays = [10 * (b - a) for a, b in zip(ticks, ticks[1:])]
    images[0].save(out, format="GIF", save_all=True, append_images=images[1:],
                   duration=delays, loop=0, disposal=1, optimize=False)
    with Image.open(out) as result:
        total = 0
        for i in range(result.n_frames):
            result.seek(i)
            result.load()
            total += result.info["duration"]
        if result.n_frames < 2 or total != ticks[-1] * 10 or result.info.get("loop") != 0:
            raise ValueError("GIF 帧数、时长或循环设置异常")
        return {"frames": result.n_frames, "duration_s": total / 1000, "loop": 0,
                "width": result.width, "height": result.height, "bytes": out.stat().st_size}


def write_cover_movie(frames, duration, out):
    ffmpeg = resolve_ffmpeg()
    count = round(duration * 25)
    cmd = [ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "960x1280", "-r", "25", "-i", "pipe:0", "-an", "-c:v", "libx264",
           "-pix_fmt", "yuv420p", "-b:v", "2000k", "-maxrate", "2400k",
           "-bufsize", "2400k", "-movflags", "+faststart", str(out)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i in range(count):
            proc.stdin.write(frames[i * len(frames) // count].tobytes())
        proc.stdin.close()
        if proc.wait():
            raise ValueError("MP4 编码失败")
    info = probe_mp4_with_ffmpeg(ffmpeg, out)
    info.pop("wechat_story_compliant")
    if not info["wechat_dynamic_compliant"] or (info["width"], info["height"]) != (960, 1280):
        raise ValueError("MP4 未通过尺寸、编码或体积检查")
    return info


def cmd_gif(args):
    if not 1 <= args.duration <= 3 or not 0 <= args.start < float("inf"):
        raise ValueError("时长需为 1–3 秒，起点不能为负数")
    if args.src_duration is not None and not 0.001 <= args.src_duration < float("inf"):
        raise ValueError("截取时长必须为正数")
    if args.frames and (args.start or args.src_duration or args.fps):
        raise ValueError("--start、--src-duration 与 --fps 仅用于视频")
    if args.video and args.ping_pong:
        raise ValueError("--ping-pong 仅用于静态图序列")
    out = Path(args.output)
    movie = Path(args.wechat_mp4) if args.wechat_mp4 else None
    if out.suffix.lower() != ".gif" or (movie and movie.suffix.lower() != ".mp4"):
        raise ValueError("请使用 .gif 和 .mp4 文件扩展名")
    size = (args.width, args.width * 4 // 3)
    source_size = (960, 1280) if movie else size
    if args.frames:
        paths = frame_paths(args.frames)
        count = len(paths) * 2 - 2 if args.ping_pong else len(paths)
        if count > round(args.duration * 25):
            raise ValueError("帧数超过每秒 25 张，请延长时长或减少图片")
        if any(p.resolve() in (out.resolve(), movie.resolve() if movie else None) for p in paths):
            raise ValueError("输出路径不能覆盖原图")
        frames = load_stills(paths, source_size)
        if args.ping_pong:
            frames.extend(frames[-2:0:-1])
    else:
        if Path(args.video).resolve() in (out.resolve(), movie.resolve() if movie else None):
            raise ValueError("输出路径不能覆盖原视频")
        frames = read_video_frames(args, source_size, round(args.duration * (args.fps or 12)))

    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        staged = Path(tmp) / "loop.gif"
        info = save_loop(frames, size, args.duration, staged)
        staged.replace(out)
    if movie:
        try:
            movie.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=movie.parent) as movie_tmp:
                encoded = Path(movie_tmp) / "cover.mp4"
                info["mp4"] = {"output": str(movie), **write_cover_movie(frames, args.duration, encoded)}
                encoded.replace(movie)
        except (ValueError, OSError, RuntimeError) as exc:
            raise ValueError(f"GIF 已保存至 {out}，MP4 导出失败：{exc}") from exc
    print(json.dumps({"output": str(out), "source": "images" if args.frames else "video",
                      **info}, ensure_ascii=False, indent=2))


def cmd_video(args):
    """将 9:16 或 3:4 视频精准裁切并变速压制为微信 1–3 秒动态 MP4。"""
    ffmpeg = resolve_ffmpeg()
    target_dur = max(1.0, min(3.0, float(args.duration)))
    src_dur = float(args.src_duration) if args.src_duration else target_dur
    speed = max(0.25, src_dur / target_dur)

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)

    # 先按输入比例裁切 3:4（若指定 crop_y_ratio 则按比例垂直偏移），再缩放至 960×1280
    crop_expr = f"crop=iw:min(ih\\,iw*4/3):0:max(0\\,min(ih-min(ih\\,iw*4/3)\\,ih*{args.crop_y_ratio:.4f}))"
    vf = f"{crop_expr},scale=960:1280:flags=lanczos,setpts=PTS/{speed:.6f},fps=25,format=yuv420p"

    cmd = [
        ffmpeg, "-y",
        "-ss", f"{args.start:.3f}",
        "-t", f"{src_dur:.3f}",
        "-i", str(args.input),
        "-vf", vf,
        "-t", f"{target_dur:.2f}",
        "-c:v", "libx264",
        "-profile:v", "high",
        "-level", "4.0",
        "-pix_fmt", "yuv420p",
        "-b:v", f"{args.bitrate}k",
        "-maxrate", f"{min(2700, args.bitrate + 300)}k",
        "-bufsize", "4600k",
        "-movflags", "+faststart",
    ]
    cmd += (["-c:a", "aac", "-b:a", "128k"] if args.keep_audio else ["-an"])
    cmd.append(str(out))

    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    info = {"output": str(out), "speed_factor": round(speed, 2), **probe_mp4_with_ffmpeg(ffmpeg, out)}
    print(json.dumps(info, ensure_ascii=False, indent=2))
    if not info["wechat_dynamic_compliant"]:
        sys.exit(1)


def cmd_story(args):
    """压制微信「封面故事」3:5 满屏视频（720×1200 / ≤15s / ≤1600kbps / ≤10MB）。"""
    ffmpeg = resolve_ffmpeg()
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    max_dur = min(15.0, float(args.duration))
    vf = "scale=720:1200:force_original_aspect_ratio=increase,crop=720:1200,fps=25,format=yuv420p"
    cmd = [
        ffmpeg, "-y",
        "-ss", f"{args.start:.3f}",
        "-t", f"{max_dur:.2f}",
        "-i", str(args.input),
        "-vf", vf,
        "-c:v", "libx264",
        "-profile:v", "high",
        "-level", "4.0",
        "-pix_fmt", "yuv420p",
        "-b:v", "1250k",
        "-maxrate", "1450k",
        "-bufsize", "2800k",
        "-movflags", "+faststart",
    ]
    cmd += (["-c:a", "aac", "-b:a", "128k"] if args.keep_audio else ["-an"])
    cmd.append(str(out))
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    info = {"output": str(out), **probe_mp4_with_ffmpeg(ffmpeg, out)}
    print(json.dumps(info, ensure_ascii=False, indent=2))
    if not info["wechat_story_compliant"]:
        sys.exit(1)


def cmd_pendant(args):
    """按微信 2026 PSD 坐标生成破框「封面挂件 1053×1746」或「气泡挂件 480×384」（自动清零 216px 禁区）。"""
    raw = Image.open(args.input)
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
            nw = int(round(ow * (target_h / float(oh))))
            resized = orn.resize((nw, target_h), Image.Resampling.LANCZOS)
            px = (1053 - nw) // 2 + args.offset_x
            py = max(0, args.offset_y)
        else:  # top-right
            target_w = int(args.width or 435)
            nh = int(round(oh * (target_w / float(ow))))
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
        nw = int(round(ow * (max_h / float(oh))))
        resized = orn.resize((nw, max_h), Image.Resampling.LANCZOS)
        if args.anchor == "top-center":
            px = (480 - nw) // 2 + args.offset_x
        else:
            px = 480 - nw - 16 + args.offset_x
        py = max(0, min(95 - max_h, 3 + args.offset_y))
        canvas.alpha_composite(resized, (px, py))
        # 硬清零中段 216px 不可编辑区（y=96..311），避免上传校验报错
        arr = np.asarray(canvas).copy()
        arr[BUBBLE_NON_EDITABLE_Y[0]:BUBBLE_NON_EDITABLE_Y[1], :, 3] = 0
        canvas = Image.fromarray(arr)
        info = save_png_under_300kb(canvas, Path(args.output))
        info["kind"] = "bubble-pendant-480x384"
        info["non_editable_nonzero_pixels"] = int((np.asarray(Image.open(args.output).convert("RGBA"))[96:312, :, 3] > 0).sum())

    print(json.dumps(info, ensure_ascii=False, indent=2))
    if not info["compliant_300kb"] or info.get("non_editable_nonzero_pixels", 0):
        sys.exit(1)


def cmd_preview(args):
    """生成 2026 坐标三视图（安全区校验 + 拆红包页含破框封面挂件 + 聊天气泡含破框气泡挂件）。"""
    cover = Image.open(args.input).convert("RGB")
    cov_pend = Image.open(args.cover_pendant).convert("RGBA") if args.cover_pendant else None
    bub_pend = Image.open(args.bubble_pendant).convert("RGBA") if args.bubble_pendant else None

    p1 = render_safezone_card(cover, 320)
    open_card = render_official_2026_open_card(cover, cov_pend, args.sender, args.wish)
    ow = 320
    oh = int(round(ow * (1746 / 1053.0)))
    p2 = open_card.resize((ow, oh), Image.Resampling.LANCZOS)
    bub_card = render_official_2026_bubble(cover, bub_pend, args.sender, args.wish)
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
    d.text((x1, 24), "01  构图安全区", font=ft, fill=(24, 24, 27, 255))
    d.text((x1, 56), "检查主体与文字的位置", font=fs, fill=(102, 108, 120, 255))
    canvas.paste(p1, (x1, 106), p1)

    x2 = x1 + 320 + 36
    d.text((x2, 24), "02  拆红包", font=ft, fill=(24, 24, 27, 255))
    d.text((x2, 56), "叠加封面挂件" if cov_pend is not None else "查看祝福语和「開」按钮", font=fs, fill=(102, 108, 120, 255))
    d.rounded_rectangle((x2 - 10, 96, x2 + ow + 10, 96 + oh + 16), radius=18, fill=(28, 30, 36, 255))
    canvas.alpha_composite(p2, (x2, 104))

    x3 = x2 + ow + 36
    d.text((x3, 24), "03  聊天气泡", font=ft, fill=(24, 24, 27, 255))
    d.text((x3, 56), "叠加气泡挂件" if bub_pend is not None else "查看聊天中的横向取景", font=fs, fill=(102, 108, 120, 255))
    bubble_y = 104 + (oh - bh) // 2
    d.rounded_rectangle((x3 - 10, bubble_y - 10, x3 + bw + 10, bubble_y + bh + 10), radius=18, fill=(237, 237, 237, 255))
    canvas.paste(p3, (x3, bubble_y), p3)

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out, format="PNG", optimize=True)
    print(json.dumps({"output": str(out), "width": total_w, "height": total_h}, ensure_ascii=False, indent=2))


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
    print(json.dumps({"output": str(out), "width": total_w, "height": total_h, "count": n}, ensure_ascii=False, indent=2))


def cmd_proof(args):
    """生成用于微信红包封面开放平台「证明材料」栏上传的 AI 原创创作过程自声明图。"""
    inp = Path(args.input)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)

    cover = Image.open(inp).convert("RGB")
    sha = hashlib.sha256(inp.read_bytes()).hexdigest()[:16].upper()
    size_kb = round(inp.stat().st_size / 1024, 1)
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    W, H = 1280, 820
    canvas = Image.new("RGB", (W, H), (250, 250, 248))
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, 0, W, 92), fill=(24, 24, 27))
    f_title, f_sub, f_h, f_b = load_font("bold", 30), load_font("regular", 16), load_font("bold", 20), load_font("regular", 17)

    d.text((40, 22), "微信红包封面 · AI 原创创作过程与版权自声明证明", font=f_title, fill=(255, 255, 255))
    d.text((40, 60), f"记录时间：{now_str}   |   SHA-256 校验指纹：{sha}   |   成品规格：{cover.width}×{cover.height} ({size_kb} KB)", font=f_sub, fill=(195, 200, 212))

    thumb_w = 340
    thumb_h = int(round(thumb_w * (1278 / 957)))
    canvas.paste(cover.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS), (46, 128))
    d.rectangle((46, 128, 46 + thumb_w, 128 + thumb_h), outline=(212, 212, 216), width=2)
    d.text((46, 128 + thumb_h + 14), "提交审核成品主画面参考", font=f_sub, fill=(90, 95, 105))

    rx, rw, y = 428, W - 428 - 46, 128

    def draw_sec(title_txt, lines, y_pos):
        d.text((rx, y_pos), title_txt, font=f_h, fill=(49, 92, 255))
        y_pos += 32
        for ln in lines:
            d.text((rx, y_pos), ln, font=f_b, fill=(36, 36, 42))
            y_pos += 27
        return y_pos + 16

    y = draw_sec("1. 创作者与工具链路", [
        f"创作者 / 账号名称：{args.author}",
        f"设计主题与风格：{args.style}",
        f"创作工具链路：{args.tool}",
    ], y)

    wrapped = []
    for para in args.prompt.splitlines():
        wrapped.extend(textwrap.wrap(para, width=44) or [""])
    y = draw_sec("2. 本次原创核心提示词记录", wrapped[:9], y)

    box_top = max(y + 4, 588)
    d.rounded_rectangle((rx, box_top, rx + rw, 772), radius=12, fill=(242, 245, 252), outline=(49, 92, 255), width=2)
    d.text((rx + 22, box_top + 18), "3. 原创版权自声明", font=f_h, fill=(24, 24, 27))
    for i, sl in enumerate([
        f"本人（{args.author}）声明：左侧微信红包封面系本人通过上述 AI 工具自主构思",
        "提示词生成并经本地后期裁切合成完成，画面不含任何第三方注册商标、知名",
        "动漫/影视/潮玩 IP 或未获授权的他人肖像，无权属争议与版权纠纷。",
        "本封面仅用于微信红包封面开放平台合规定制与无偿发放，特此说明。",
    ]):
        d.text((rx + 22, box_top + 52 + i * 28), sl, font=f_b, fill=(42, 46, 56))

    canvas.save(out, format="PNG", optimize=True)
    print(json.dumps({"output": str(out), "width": W, "height": H, "sha": sha}, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description="zhazha-red-packet-cover v2.1.0 微信动态红包封面")
    sub = parser.add_subparsers(dest="cmd", required=True)

    gif = sub.add_parser("gif", help="把多张静态图或指定视频合成循环 GIF")
    source = gif.add_mutually_exclusive_group(required=True)
    source.add_argument("--frames", nargs="+", help="按播放顺序列出图片，或传入一个按文件名自然排序的目录")
    source.add_argument("--video", help="指定要转为 GIF 的视频文件")
    gif.add_argument("--output", required=True, help="循环 GIF 文件")
    gif.add_argument("--duration", type=float, default=3, help="每轮 1–3 秒，默认 3 秒")
    gif.add_argument("--width", type=int, choices=(240, 360, 480, 600, 720, 960), default=480)
    gif.add_argument("--ping-pong", action="store_true", help="静态图往返播放，首尾不重复")
    gif.add_argument("--start", type=float, default=0, help="视频截取起点，单位秒")
    gif.add_argument("--src-duration", type=float, help="视频截取长度，默认与每轮时长相同")
    gif.add_argument("--fps", type=int, choices=range(2, 26), help="视频每秒采样帧数，默认 12")
    gif.add_argument("--wechat-mp4", help="同时从原始帧导出微信用静音 MP4")
    gif.set_defaults(func=cmd_gif)

    p_st = sub.add_parser("static", help="生成 957×1278 ≤500KB 静态封面 JPG")
    p_st.add_argument("--input", required=True)
    p_st.add_argument("--output", required=True)
    p_st.add_argument("--y-bias", type=float, default=0.5)
    p_st.set_defaults(func=cmd_static)

    p_ex = sub.add_parser("extend9x16", help="将 3:4 封面图无缝上下延展为 9:16（960×1706）供视频生成使用")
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
    p_vi.add_argument("--crop-y-ratio", type=float, default=0.125, help="9:16 居中裁 3:4 时默认 0.125")
    p_vi.add_argument("--bitrate", type=int, default=2200, help="目标视频码率 kbps（默认 2200，安全低于 3000 上限）")
    p_vi.add_argument("--keep-audio", action="store_true")
    p_vi.set_defaults(func=cmd_video)

    p_sy = sub.add_parser("story", help="压制微信 3:5 满屏封面故事 MP4（720×1200 ≤15s ≤1600kbps）")
    p_sy.add_argument("--input", required=True)
    p_sy.add_argument("--output", required=True)
    p_sy.add_argument("--start", type=float, default=0.0)
    p_sy.add_argument("--duration", type=float, default=8.0)
    p_sy.add_argument("--keep-audio", action="store_true")
    p_sy.set_defaults(func=cmd_story)

    p_pd = sub.add_parser("pendant", help="按 2026 PSD 坐标生成破框封面挂件（1053×1746）或气泡挂件（480×384）")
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

    p_pr = sub.add_parser("preview", help="渲染 2026 PSD 三视图（支持叠入破框封面挂件与气泡挂件）")
    p_pr.add_argument("--input", required=True)
    p_pr.add_argument("--output", required=True)
    p_pr.add_argument("--cover-pendant", default="")
    p_pr.add_argument("--bubble-pendant", default="")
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

    p_pf = sub.add_parser("proof", help="生成 AI 原创创作过程与版权自声明证明图")
    p_pf.add_argument("--input", required=True)
    p_pf.add_argument("--output", required=True)
    p_pf.add_argument("--style", required=True)
    p_pf.add_argument("--tool", default="AI Image/Video Generator + zhazha-red-packet-cover Skill")
    p_pf.add_argument("--author", required=True)
    p_pf.add_argument("--prompt", required=True)
    p_pf.set_defaults(func=cmd_proof)

    args = parser.parse_args()
    try:
        args.func(args)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
