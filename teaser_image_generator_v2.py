
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Teaser Image Generator — v2 (headless-friendly)

WHAT'S NEW VS YOUR SCRIPT
- Headless CLI: works without Tkinter. (GUI still available if Tkinter is present)
- Safer deps: optional --autoinstall; no surprise pip installs by default.
- Fonts: improved downloader with known-path map + graceful fallbacks.
- Text rendering: optional stroke + improved glow; better wrapping & margins.
- Gradients: uses Pillow built-in gradients when available (faster).
- Output control: size/format/quality, safe filenames, per-variant metadata.
- Robust HTML report: escapes & shows failures cleanly.
- Clear argparse with examples.

QUICK START
1) Single image:
   python teaser_image_generator_v2.py single \
     --image in.jpg \
     --out ./out \
     --text "Title line" --text "Subtitle line" \
     --color coral --font Montserrat --weight Bold --blur 15 --glow

2) Batch multi-font (images paired with text blocks separated by '---'):
   python teaser_image_generator_v2.py batch \
     --images img1.jpg img2.jpg \
     --texts phrases.txt \
     --out ./out \
     --color cyan --blur 18 --glow \
     --fonts Montserrat:Bold Poppins:SemiBold BebasNeue:Regular

3) HTML report is auto-generated at the end of batch mode.

NOTE
- If you still want the old interactive menu with Tk dialogs:
  python teaser_image_generator_v2.py gui
  (requires Tkinter installed on your system)
"""

import argparse
import base64
import csv
import json
import os
import re
import sys
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any

# Optional imports guarded for headless usage
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox
    TK_AVAILABLE = True
except Exception:
    TK_AVAILABLE = False

try:
    import requests
except Exception:
    requests = None  # Optional; only needed for online font download

try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except Exception:
    TQDM_AVAILABLE = False
    # Fallback progress indicator
    class tqdm:
        def __init__(self, iterable=None, total=None, desc=None, disable=False, **kwargs):
            self.iterable = iterable
            self.total = total or (len(iterable) if iterable else 0)
            self.desc = desc or ""
            self.disable = disable
            self.n = 0
            if not disable and desc:
                print(f"{desc}: 0/{self.total}")

        def __iter__(self):
            for item in self.iterable:
                yield item
                self.update(1)

        def update(self, n=1):
            self.n += n
            if not self.disable and self.total > 0:
                pct = int((self.n / self.total) * 100)
                print(f"\r{self.desc}: {self.n}/{self.total} ({pct}%)", end="", flush=True)
                if self.n >= self.total:
                    print()  # New line when complete

        def set_postfix(self, **kwargs):
            pass  # No-op in fallback

        def close(self):
            if not self.disable and self.n < self.total:
                print()

from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps

# ---------------------------- Color Presets ----------------------------

COLOR_PRESETS = {
    "coral": (255, 140, 140, 255),
    "neon_pink": (255, 20, 147, 255),
    "cyan": (0, 255, 255, 255),
    "purple": (200, 120, 255, 255),
    "gold": (255, 215, 0, 255),
    "red": (255, 50, 50, 255),
    "white": (255, 255, 255, 255),
    "blue": (100, 200, 255, 255),
}

# ---------------------------- Social Media Presets ----------------------------

SOCIAL_PRESETS = {
    "instagram-square": (1080, 1080),      # 1:1
    "instagram-story": (1080, 1920),       # 9:16
    "instagram-post": (1080, 1350),        # 4:5
    "facebook-post": (1200, 630),          # 1.91:1
    "twitter-post": (1200, 675),           # 16:9
    "youtube-thumb": (1280, 720),          # 16:9
    "linkedin-post": (1200, 627),          # 1.91:1
    "pinterest-pin": (1000, 1500),         # 2:3
}

# ---------------------------- Fonts Map ----------------------------
# Some Google fonts live in different subfolders or have different style file names.
# Extend this map as needed for reliability.
GOOGLE_FONTS_PATH_HINTS = {
    "montserrat": ("ofl/montserrat", "{name}-{weight}.ttf"),
    "poppins": ("ofl/poppins", "{name}-{weight}.ttf"),
    "bebasneue": ("ofl/bebasneue", "{name}-{weight}.ttf"),  # often Regular only
    "playfairdisplay": ("ofl/playfairdisplay", "{name}-{weight}.ttf"),
    "oswald": ("ofl/oswald", "{name}-{weight}.ttf"),
    "robotocondensed": ("apache/roboto", "{name}Condensed-{weight}.ttf"),  # Roboto family quirk
}

DEFAULT_SUGGESTED_FONTS = [
    ("Montserrat", "Bold"),
    ("Poppins", "SemiBold"),
    ("BebasNeue", "Regular"),
    ("PlayfairDisplay", "Bold"),
    ("Oswald", "Bold"),
    ("RobotoCondensed", "Bold"),
]

# ---------------------------- Helpers ----------------------------

def safe_stem(text: str) -> str:
    """Return a filesystem-safe stem."""
    text = text.strip().replace(" ", "_")
    return re.sub(r"[^A-Za-z0-9_\-\.]+", "", text)[:128]

def parse_size(size_str: Optional[str]) -> Optional[Tuple[int, int]]:
    if not size_str:
        return None
    m = re.match(r"^\s*(\d+)[xX](\d+)\s*$", size_str)
    if not m:
        raise ValueError("--size must be like WIDTHxHEIGHT (e.g., 1600x900)")
    return int(m.group(1)), int(m.group(2))

def parse_position(pos_str: str, height: int) -> int:
    """Convert position string to Y coordinate. Returns the Y position where text should start."""
    pos_str = pos_str.lower().strip()

    if pos_str == "top":
        return int(height * 0.15)  # 15% from top
    elif pos_str == "center":
        return int(height * 0.35)  # 35% from top (legacy center position)
    elif pos_str == "bottom":
        return int(height * 0.65)  # 65% from top
    elif pos_str.endswith("%"):
        try:
            percentage = float(pos_str[:-1])
            if not (0 <= percentage <= 100):
                raise ValueError("Percentage must be between 0 and 100")
            return int(height * (percentage / 100))
        except ValueError:
            raise ValueError(f"Invalid percentage: {pos_str}")
    else:
        raise ValueError(f"Position must be 'top', 'center', 'bottom', or a percentage (e.g., '30%')")

def parse_watermark_position(pos_str: str, img_size: Tuple[int, int], wm_size: Tuple[int, int], margin: int = 20) -> Tuple[int, int]:
    """
    Calculate watermark position coordinates.
    Returns (x, y) tuple for top-left corner of watermark.
    """
    img_w, img_h = img_size
    wm_w, wm_h = wm_size
    pos_str = pos_str.lower().strip()

    # Vertical position
    if pos_str.startswith("top"):
        y = margin
    elif pos_str.startswith("center"):
        y = (img_h - wm_h) // 2
    else:  # bottom
        y = img_h - wm_h - margin

    # Horizontal position
    if pos_str.endswith("left"):
        x = margin
    elif pos_str.endswith("center"):
        x = (img_w - wm_w) // 2
    else:  # right
        x = img_w - wm_w - margin

    return (x, y)

def apply_watermark_logo(
    base_img: Image.Image,
    logo_path: Path,
    position: str = "bottom-right",
    opacity: float = 0.7,
    max_size: Optional[int] = None
) -> Image.Image:
    """
    Apply a logo watermark to the image.

    Args:
        base_img: Base image to watermark
        logo_path: Path to logo image
        position: Position string (e.g., 'bottom-right', 'top-left')
        opacity: Opacity from 0.0 to 1.0
        max_size: Maximum width or height in pixels (None = 60% of image width)

    Returns:
        Image with watermark applied
    """
    if not logo_path.exists():
        print(f"⚠️  Watermark logo not found: {logo_path}")
        return base_img

    try:
        # Load logo
        logo = Image.open(logo_path).convert("RGBA")

        # Calculate target size - 60% della larghezza dell'immagine
        if max_size is None:
            max_size = int(base_img.size[0] * 0.60)  # 60% della larghezza

        # Resize logo maintaining aspect ratio (aspect ratio bloccato)
        logo_ratio = logo.width / logo.height
        target_width = max_size
        target_height = int(target_width / logo_ratio)
        logo = logo.resize((target_width, target_height), Image.Resampling.LANCZOS)

        # Apply opacity
        if opacity < 1.0:
            # Create a copy with adjusted alpha channel
            logo_with_opacity = logo.copy()
            alpha = logo_with_opacity.getchannel('A')
            alpha = alpha.point(lambda p: int(p * opacity))
            logo_with_opacity.putalpha(alpha)
        else:
            logo_with_opacity = logo

        # Calculate position
        pos_coords = parse_watermark_position(position, base_img.size, logo_with_opacity.size)

        # Paste logo onto base image
        if base_img.mode != "RGBA":
            base_img = base_img.convert("RGBA")

        base_img.paste(logo_with_opacity, pos_coords, logo_with_opacity)

        return base_img

    except Exception as e:
        print(f"⚠️  Error applying watermark logo: {e}")
        return base_img

def apply_image_filters(img: Image.Image, cfg: 'RenderConfig') -> Image.Image:
    """Apply image filters and adjustments."""

    # Auto contrast
    if cfg.auto_contrast:
        img = ImageOps.autocontrast(img.convert('RGB')).convert('RGBA')

    # Brightness
    if cfg.brightness != 1.0:
        enhancer = ImageEnhance.Brightness(img)
        img = enhancer.enhance(cfg.brightness)

    # Contrast
    if cfg.contrast != 1.0:
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(cfg.contrast)

    # Saturation
    if cfg.saturation != 1.0:
        enhancer = ImageEnhance.Color(img)
        img = enhancer.enhance(cfg.saturation)

    # Filters
    if cfg.filter == "bw":
        img = ImageOps.grayscale(img).convert('RGBA')
    elif cfg.filter == "sepia":
        img = ImageOps.grayscale(img).convert('RGBA')
        # Apply sepia tone
        sepia_img = Image.new('RGBA', img.size)
        pixels = img.load()
        sepia_pixels = sepia_img.load()
        for y in range(img.height):
            for x in range(img.width):
                r, g, b, a = pixels[x, y]
                tr = int(r * 0.393 + g * 0.769 + b * 0.189)
                tg = int(r * 0.349 + g * 0.686 + b * 0.168)
                tb = int(r * 0.272 + g * 0.534 + b * 0.131)
                sepia_pixels[x, y] = (min(255, tr), min(255, tg), min(255, tb), a)
        img = sepia_img
    elif cfg.filter == "vintage":
        # Vintage = slight sepia + reduced saturation + vignette
        enhancer = ImageEnhance.Color(img)
        img = enhancer.enhance(0.7)
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(0.9)

    return img

def smart_crop(img: Image.Image, target_size: Tuple[int, int]) -> Image.Image:
    """
    Smart crop/resize to target size maintaining aspect ratio.
    Uses center-focused cropping to preserve the most important part of the image.
    """
    target_w, target_h = target_size
    img_w, img_h = img.size

    target_ratio = target_w / target_h
    img_ratio = img_w / img_h

    if abs(target_ratio - img_ratio) < 0.01:
        # Aspect ratios are very close, just resize
        return img.resize(target_size, Image.Resampling.LANCZOS)

    # Need to crop
    if img_ratio > target_ratio:
        # Image is wider than target - crop width
        new_w = int(img_h * target_ratio)
        new_h = img_h
        # Center crop
        left = (img_w - new_w) // 2
        top = 0
        right = left + new_w
        bottom = img_h
    else:
        # Image is taller than target - crop height
        new_w = img_w
        new_h = int(img_w / target_ratio)
        # Center crop
        left = 0
        top = (img_h - new_h) // 2
        right = img_w
        bottom = top + new_h

    cropped = img.crop((left, top, right, bottom))
    return cropped.resize(target_size, Image.Resampling.LANCZOS)

def ensure_out_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)

def pil_font_try(paths: List[Path], size: int) -> ImageFont.FreeTypeFont:
    for p in paths:
        try:
            if p.exists():
                return ImageFont.truetype(str(p), size)
        except Exception:
            pass
    try:
        # Arial often missing on Linux; fall back to DejaVu if present
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except Exception:
        return ImageFont.load_default()

def pillow_linear_gradient(size: Tuple[int, int]) -> Image.Image:
    """Vertical gradient 0..255 using Pillow's generator if available, else manual."""
    w, h = size
    try:
        # Pillow >= 9.1
        from PIL import Image as _Image
        g = _Image.linear_gradient("L").resize((1, h), _Image.Resampling.LANCZOS)
        return g.resize((w, h), _Image.Resampling.NEAREST)
    except Exception:
        # Manual
        g = Image.new("L", (1, h))
        pix = g.load()
        for y in range(h):
            pix[0, y] = int(255 * (y / max(1, h - 1)))
        return g.resize((w, h), Image.Resampling.NEAREST)

def pillow_radial_gradient(size: Tuple[int, int]) -> Image.Image:
    """Radial gradient 0..255 with center bright -> edges dark (invert later as needed)."""
    w, h = size
    try:
        from PIL import Image as _Image
        g = _Image.radial_gradient("L").resize((w, h), _Image.Resampling.LANCZOS)
        return g
    except Exception:
        # Manual (slower but OK for moderate sizes)
        cx, cy = w / 2, h / 2
        max_r = (cx**2 + cy**2) ** 0.5
        g = Image.new("L", (w, h))
        pix = g.load()
        for y in range(h):
            for x in range(w):
                r = ((x - cx)**2 + (y - cy)**2) ** 0.5
                val = int(255 * (1 - min(1.0, r / max_r)))
                pix[x, y] = val
        return g

# ---------------------------- Font Download ----------------------------

def download_google_font(font_name: str, weight: str, dest_dir: Path) -> Optional[Path]:
    """Best-effort downloader from google/fonts GitHub. Returns path if success."""
    if requests is None:
        return None

    family_key = font_name.replace(" ", "").lower()
    hint = GOOGLE_FONTS_PATH_HINTS.get(family_key)
    if not hint:
        # Try generic ofl/<familykey>
        hint = (f"ofl/{family_key}", "{name}-{weight}.ttf")

    subdir, filename_tpl = hint
    file_name = filename_tpl.format(name=font_name.replace(" ", ""), weight=weight)
    url = f"https://raw.githubusercontent.com/google/fonts/refs/heads/main/{subdir}/{file_name}"

    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / file_name

    try:
        r = requests.get(url, timeout=10)
        if r.status_code == 200 and r.content:
            dest_path.write_bytes(r.content)
            return dest_path
    except Exception:
        pass
    return None

# ---------------------------- Drawing Core ----------------------------

def apply_gradient_blur(img: Image.Image, radius: int, mode: str = "vertical") -> Image.Image:
    w, h = img.size
    blurred = img.filter(ImageFilter.GaussianBlur(radius=radius))

    if mode == "vertical":
        g = pillow_linear_gradient((w, h))  # 0 (top) -> 255 (bottom)
        # We want blur strong at top & bottom, weaker center; build a symmetric mask
        top = pillow_linear_gradient((w, h//2))
        bottom = top.transpose(Image.FLIP_TOP_BOTTOM)
        mask = Image.new("L", (w, h))
        mask.paste(top, (0, 0))
        mask.paste(bottom, (0, h - h//2))
    elif mode == "radial":
        g = pillow_radial_gradient((w, h))  # center bright -> edges dark
        mask = Image.eval(g, lambda v: 255 - v)
    else:
        return blurred

    # Composite: mask picks pixels from 'blurred'; inverse mask picks from original
    return Image.composite(blurred, img, mask)

def wrap_text_lines(texts: List[str], draw: ImageDraw.ImageDraw, font: ImageFont.FreeTypeFont, max_width: int) -> List[str]:
    lines_out = []
    for line in texts:
        words = line.split()
        if not words:
            lines_out.append("")
            continue
        cur = []
        for w in words:
            trial = (" ".join(cur + [w])).strip()
            bbox = draw.textbbox((0, 0), trial, font=font)
            if (bbox[2] - bbox[0]) <= max_width:
                cur.append(w)
            else:
                if cur:
                    lines_out.append(" ".join(cur))
                    cur = [w]
                else:
                    # very long single token
                    lines_out.append(w)
                    cur = []
        if cur:
            lines_out.append(" ".join(cur))
    return lines_out

def draw_text_block(
    base: Image.Image,
    lines: List[str],
    font: ImageFont.FreeTypeFont,
    fill_rgba: Tuple[int, int, int, int],
    glow: bool,
    stroke: bool,
    area: Tuple[int, int, int, int],  # (x0, y0, x1, y1) "safe area"
    line_height_px: Optional[int] = None,
    align: str = "center",  # 'left', 'center', 'right'
):
    draw = ImageDraw.Draw(base, "RGBA")
    x0, y0, x1, y1 = area
    width = x1 - x0
    height = y1 - y0

    # Measure and compute spacing
    bbox = draw.textbbox((0, 0), "Ag", font=font)
    approx_h = bbox[3] - bbox[1]
    lh = line_height_px or int(approx_h * 1.3)

    total_h = lh * len(lines)
    y = y0 + max(0, (height - total_h) // 2)  # vertical center inside area

    def draw_glow_text(x, y, text):
        # Strong shadow for depth
        draw.text((x + 3, y + 3), text, font=font, fill=(0, 0, 0, 180))
        draw.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 140))

        # Multi-layer glow with smooth gradient
        # More rings, smoother transition
        glow_layers = [12, 10, 8, 6, 4, 2, 1]
        for r in glow_layers:
            # Alpha decreases smoothly from outer (high) to inner (low)
            alpha = int(180 * (r / 12))  # Aumentato da 80 a 180

            # More directions for smoother glow
            if r >= 6:
                # Outer layers: 8 directions
                directions = [(-r, 0), (r, 0), (0, -r), (0, r),
                            (-r, -r), (r, -r), (-r, r), (r, r)]
            else:
                # Inner layers: 16 directions for extra smoothness
                directions = [(-r, 0), (r, 0), (0, -r), (0, r),
                            (-r, -r), (r, -r), (-r, r), (r, r),
                            (-r, -r//2), (r, -r//2), (-r, r//2), (r, r//2),
                            (-r//2, -r), (r//2, -r), (-r//2, r), (r//2, r)]

            for dx, dy in directions:
                draw.text((x + dx, y + dy), text, font=font,
                         fill=(fill_rgba[0], fill_rgba[1], fill_rgba[2], alpha))

        # Main text with full opacity
        draw.text((x, y), text, font=font, fill=fill_rgba)

    def draw_stroked_text(x, y, text):
        draw.text(
            (x, y),
            text,
            font=font,
            fill=fill_rgba,
            stroke_width=2,
            stroke_fill=(0, 0, 0, 180),
        )

    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]

        # Calculate X position based on alignment
        if align == "left":
            x = x0
        elif align == "right":
            x = x1 - tw
        else:  # center
            x = x0 + (width - tw) // 2

        if glow:
            draw_glow_text(x, y, line)
        elif stroke:
            draw_stroked_text(x, y, line)
        else:
            # plain + soft shadow
            draw.text((x + 3, y + 3), line, font=font, fill=(0, 0, 0, 160))
            draw.text((x, y), line, font=font, fill=fill_rgba)
        y += lh

# ---------------------------- Template System ----------------------------

def save_template(cfg: 'RenderConfig', template_path: Path) -> None:
    """Save a RenderConfig to a JSON template file."""
    data = asdict(cfg)
    # Convert tuple to list for JSON serialization
    if data['color']:
        data['color'] = list(data['color'])
    if data['size']:
        data['size'] = list(data['size'])

    template_path.parent.mkdir(parents=True, exist_ok=True)
    with template_path.open('w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"💾 Template salvato: {template_path}")

def load_template(template_path: Path) -> 'RenderConfig':
    """Load a RenderConfig from a JSON template file."""
    if not template_path.exists():
        raise FileNotFoundError(f"Template non trovato: {template_path}")

    with template_path.open('r', encoding='utf-8') as f:
        data = json.load(f)

    # Convert lists back to tuples
    if data.get('color') and isinstance(data['color'], list):
        data['color'] = tuple(data['color'])
    if data.get('size') and isinstance(data['size'], list):
        data['size'] = tuple(data['size'])

    print(f"📂 Template caricato: {template_path}")
    return RenderConfig(**data)

# ---------------------------- Core API ----------------------------

@dataclass
class RenderConfig:
    color: Tuple[int, int, int, int]
    blur: int
    gradient: bool
    gradient_mode: str  # 'vertical' or 'radial'
    glow: bool
    stroke: bool
    watermark: Optional[str]
    out_format: str  # 'JPEG','PNG','WEBP'
    quality: int
    size: Optional[Tuple[int, int]]  # resize before render
    position: str = "center"  # 'top', 'center', 'bottom', or percentage like '30%'
    align: str = "center"  # 'left', 'center', 'right'
    watermark_logo: Optional[str] = None  # Path to logo image
    watermark_position: str = "bottom-right"  # Position: 'bottom-right', 'top-left', etc.
    watermark_opacity: float = 0.7  # 0.0 to 1.0
    watermark_size: Optional[int] = None  # Max width in pixels (None = 60% of image width, aspect ratio locked)
    # Advanced features
    filter: Optional[str] = None  # 'sepia', 'bw', 'vintage', 'none'
    brightness: float = 1.0  # 0.0 to 2.0
    contrast: float = 1.0  # 0.0 to 2.0
    saturation: float = 1.0  # 0.0 to 2.0
    font_size_override: Optional[int] = None  # Manual font size in pixels
    font_size_percentage: Optional[float] = None  # Font size as % of height (0.08, 0.12, 0.18, 0.24)
    text_margin_x: float = 0.07  # Horizontal text margin as % of width
    text_margin_y: float = 0.08  # Vertical text margin as % of height
    shadow_offset: int = 3  # Shadow offset in pixels
    stroke_width: int = 2  # Stroke width for text
    auto_contrast: bool = False  # Enable auto contrast correction

def create_teaser_image(
    input_path: Path,
    output_path: Path,
    text_lines: List[str],
    font_name: str = "Montserrat",
    font_weight: str = "Bold",
    cfg: Optional[RenderConfig] = None,
    font_dir: Optional[Path] = None,
    use_smart_crop: bool = True
) -> None:

    img = Image.open(input_path).convert("RGBA")
    if cfg and cfg.size:
        if use_smart_crop:
            img = smart_crop(img, cfg.size)
        else:
            img = img.resize(cfg.size, Image.Resampling.LANCZOS)

    if cfg and cfg.gradient:
        img_bg = apply_gradient_blur(img, radius=cfg.blur, mode=cfg.gradient_mode)
    else:
        img_bg = img.filter(ImageFilter.GaussianBlur(radius=(cfg.blur if cfg else 15)))

    W, H = img_bg.size

    # Try local font cache, user-provided dir, OS fonts, Google fallback
    cache_dir = Path(".font_cache")
    candidates = []
    if font_dir:
        candidates.append(font_dir / f"{font_name.replace(' ', '')}-{font_weight}.ttf")
    candidates.append(cache_dir / f"{font_name.replace(' ', '')}-{font_weight}.ttf")

    # Download if not present
    if not any(p.exists() for p in candidates):
        downloaded = download_google_font(font_name, font_weight, cache_dir)
        if downloaded:
            candidates.insert(0, downloaded)

    # Testo deve occupare 80% della larghezza
    max_text_width = int(W * 0.80)

    # Font size calculation strategy:
    # 1. If user specified exact pixel size, use it
    # 2. Otherwise, calculate font size DIRECTLY to fill 80-90% of width
    if cfg and cfg.font_size_override:
        # User specified exact size in pixels
        font_size = cfg.font_size_override
        font = pil_font_try(candidates, font_size)
    else:
        # Start with a large initial size
        if cfg and cfg.font_size_percentage:
            initial_size = max(24, int(H * cfg.font_size_percentage * 1.5))  # 50% più grande
        else:
            initial_size = max(24, int(H * 0.20))  # Parte dal 20% dell'altezza

        font = pil_font_try(candidates, initial_size)
        temp_draw = ImageDraw.Draw(img_bg, "RGBA")

        # Trova la riga più lunga (prima del wrap)
        longest_line = ""
        max_chars = 0
        for line in text_lines:
            if len(line) > max_chars:
                max_chars = len(line)
                longest_line = line

        if longest_line:
            # Misura la larghezza della riga più lunga
            bbox = temp_draw.textbbox((0, 0), longest_line, font=font)
            current_width = bbox[2] - bbox[0]

            # Target: 85% della larghezza massima (più aggressivo)
            target_width = max_text_width * 0.85

            # Scala DIRETTAMENTE il font size per raggiungere il target
            if current_width > 0:
                scale_factor = target_width / current_width
                font_size = max(24, int(initial_size * scale_factor))

                # Cap massimo: 45% dell'altezza
                font_size = min(font_size, int(H * 0.45))
            else:
                font_size = initial_size
        else:
            font_size = initial_size

        font = pil_font_try(candidates, font_size)

    draw = ImageDraw.Draw(img_bg, "RGBA")
    lines = wrap_text_lines(text_lines, draw, font, max_text_width)

    # Safe text area (margins)
    margin_x = int(W * 0.07)
    margin_y = int(H * 0.08)

    # Calculate Y position based on position setting
    position = cfg.position if cfg else "center"
    y_start = parse_position(position, H)
    text_height = int(H * 0.3)  # Area height for text
    area = (margin_x, y_start, W - margin_x, y_start + text_height)

    fill_rgba = cfg.color if cfg else (255, 140, 140, 255)
    alignment = cfg.align if cfg else "center"
    draw_text_block(
        img_bg, lines, font, fill_rgba,
        glow=(cfg.glow if cfg else True),
        stroke=(cfg.stroke if cfg else False),
        area=area,
        align=alignment
    )

    # Watermark testuale: angolo basso sinistra, bianco su fondo nero, 10% larghezza
    if cfg and cfg.watermark:
        # Font size basato su 10% della larghezza dell'immagine
        wm_font_size = max(12, int(W * 0.03))  # ~3% per avere testo ragionevole in 10% width
        wm_font = pil_font_try([candidates[0] if candidates else Path()], wm_font_size)
        wm_text = cfg.watermark

        # Misura il testo
        bbox = draw.textbbox((0, 0), wm_text, font=wm_font)
        wm_w = bbox[2] - bbox[0]
        wm_h = bbox[3] - bbox[1]

        # Padding interno
        padding = 10
        bg_w = wm_w + (padding * 2)
        bg_h = wm_h + (padding * 2)

        # Posizione: angolo basso sinistra con margine
        margin = 20
        wm_x = margin
        wm_y = H - bg_h - margin

        # Disegna rettangolo nero di sfondo
        draw.rectangle(
            [wm_x, wm_y, wm_x + bg_w, wm_y + bg_h],
            fill=(0, 0, 0, 200)
        )

        # Disegna testo bianco
        draw.text((wm_x + padding, wm_y + padding), wm_text, font=wm_font, fill=(255, 255, 255, 255))

    # Apply logo watermark if specified
    if cfg and cfg.watermark_logo:
        img_bg = apply_watermark_logo(
            base_img=img_bg,
            logo_path=Path(cfg.watermark_logo),
            position=cfg.watermark_position,
            opacity=cfg.watermark_opacity,
            max_size=cfg.watermark_size
        )

    # Save
    out_format = (cfg.out_format if cfg else "JPEG").upper()
    if out_format == "JPG":
        out_format = "JPEG"
    img_rgb = img_bg.convert("RGB") if out_format in ("JPEG", "JPG", "WEBP") else img_bg
    save_kwargs = {}
    if out_format in ("JPEG", "WEBP"):
        save_kwargs["quality"] = cfg.quality if cfg else 95
        if out_format == "WEBP":
            save_kwargs["method"] = 6
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img_rgb.save(output_path, out_format, **save_kwargs)

# ---------------------------- HTML Report ----------------------------

def image_to_base64(image_path: Path, max_width=800) -> str:
    try:
        img = Image.open(image_path)
        if img.width > max_width:
            ratio = max_width / img.width
            img = img.resize((max_width, int(img.height * ratio)), Image.Resampling.LANCZOS)
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=85)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return ""

def generate_html_report(report_data: dict, output_path: Path) -> None:
    def esc(s: str) -> str:
        return (s.replace("&", "&amp;")
                 .replace("<", "&lt;")
                 .replace(">", "&gt;"))

    ts = report_data["timestamp"].strftime("%Y-%m-%d %H:%M")
    duration = report_data.get("duration", 0.0)
    duration_str = f"{int(duration // 60)}m {int(duration % 60)}s"

    sections = []
    for result in report_data["results"]:
        phrase_html = "<br>".join(esc(x) for x in result["phrase_text"])
        cards = []
        for v in result["variants"]:
            ok = v["success"]
            img64 = image_to_base64(Path(v["output_path"])) if ok else ""
            badge_class = "success" if ok else "failed"
            badge_text = "✓ Generata" if ok else "✗ Errore"
            badge = f'<span class="success-badge {badge_class}">{badge_text}</span>'
            if img64:
                cards.append(f"""
<div class="variant-card">
  <img src="{img64}" alt="{esc(v['font_name'])} {esc(v['font_weight'])}">
  <div class="variant-info">
    <div class="font-name">{esc(v['font_name'])}</div>
    <div class="font-weight">{esc(v['font_weight'])}</div>
    {badge}
  </div>
</div>""")
            else:
                cards.append(f"""
<div class="variant-card">
  <div class="variant-info" style="padding:60px 20px;">
    <div class="font-name">{esc(v['font_name'])}</div>
    <div class="font-weight">{esc(v['font_weight'])}</div>
    <span class="success-badge failed">✗ Generazione fallita</span>
  </div>
</div>""")
        sections.append(f"""
<div class="phrase-group">
  <div class="phrase-header">
    <h3>Frase #{result['phrase_index'] + 1}</h3>
    <div class="phrase-text">{phrase_html}</div>
  </div>
  <div class="variants-grid">
    {''.join(cards)}
  </div>
</div>""")

    html = f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Report Elaborazione Teaser - {ts}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}body{{font-family:Segoe UI,Tahoma,Geneva,Verdana,sans-serif;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:#333;line-height:1.6;padding:20px}}.container{{max-width:1400px;margin:0 auto;background:#fff;border-radius:20px;box-shadow:0 20px 60px rgba(0,0,0,.3);overflow:hidden}}header{{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:#fff;padding:40px;text-align:center}}header h1{{font-size:2.2em;margin-bottom:10px;text-shadow:2px 2px 4px rgba(0,0,0,.2)}}header .subtitle{{font-size:1.1em;opacity:.9}}.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:20px;padding:30px;background:#f8f9fa}}.stat-card{{background:#fff;padding:22px;border-radius:15px;text-align:center;box-shadow:0 4px 6px rgba(0,0,0,.1)}}.number{{font-size:2.4em;font-weight:700;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);-webkit-background-clip:text;-webkit-text-fill-color:transparent}}.label{{color:#666;font-size:.9em;text-transform:uppercase;letter-spacing:1px;margin-top:8px}}.section{{padding:30px}}.section-title{{font-size:1.6em;margin-bottom:24px;color:#667eea;border-bottom:3px solid #667eea;padding-bottom:8px}}.phrase-group{{margin-bottom:40px;background:#f8f9fa;border-radius:15px;padding:20px}}.phrase-header{{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:#fff;padding:18px 22px;border-radius:10px;margin-bottom:20px}}.phrase-header h3{{font-size:1.2em;margin-bottom:8px}}.phrase-text{{font-size:1em;font-style:italic;opacity:.95}}.variants-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:20px;margin-top:16px}}.variant-card{{background:#fff;border-radius:15px;overflow:hidden;box-shadow:0 4px 6px rgba(0,0,0,.1)}}.variant-card img{{width:100%;height:auto;display:block}}.variant-info{{padding:16px;text-align:center}}.font-name{{font-size:1.1em;font-weight:700;color:#667eea;margin-bottom:5px}}.font-weight{{color:#666;font-size:.9em}}.success-badge{{display:inline-block;padding:5px 12px;border-radius:20px;font-size:.85em;margin-top:8px;font-weight:700}}.success-badge.success{{background:#d4edda;color:#155724}}.success-badge.failed{{background:#f8d7da;color:#721c24}}footer{{background:#2d3748;color:#fff;text-align:center;padding:22px;font-size:.9em}}.duration{{color:#a0aec0;margin-top:6px}}@media (max-width:768px){{.stats{{grid-template-columns:1fr}}.variants-grid{{grid-template-columns:1fr}}header h1{{font-size:1.7em}}}}
</style>
</head>
<body>
<div class="container">
<header>
  <h1>🎨 Report Elaborazione Teaser</h1>
  <div class="subtitle">{esc(report_data["timestamp"].strftime("%d/%m/%Y - %H:%M:%S"))}</div>
</header>
<div class="stats">
  <div class="stat-card"><div class="number">{report_data["total_images"]}</div><div class="label">Immagini Originali</div></div>
  <div class="stat-card"><div class="number">{report_data["total_phrases"]}</div><div class="label">Frasi Elaborate</div></div>
  <div class="stat-card"><div class="number">{report_data["total_fonts"]}</div><div class="label">Font Utilizzati</div></div>
  <div class="stat-card"><div class="number">{report_data["total_generated"]}</div><div class="label">Varianti Totali</div></div>
  <div class="stat-card"><div class="number">{report_data["successful"]}</div><div class="label">Successi</div></div>
  <div class="stat-card"><div class="number">{report_data["failed"]}</div><div class="label">Falliti</div></div>
</div>
<div class="section">
  <h2 class="section-title">📸 Galleria Risultati</h2>
  {''.join(sections)}
</div>
<footer>
  <div>🚀 Generato da <strong>Teaser Image Generator v2</strong></div>
  <div class="duration">⏱️ Tempo di elaborazione: {duration_str}</div>
</footer>
</div>
</body>
</html>"""
    output_path.write_text(html, encoding="utf-8")

# ---------------------------- CSV Batch Processing ----------------------------

def generate_csv_template(output_path: Path) -> None:
    """Generate a CSV template file with example data."""
    headers = [
        "image", "text", "font", "weight", "color", "preset",
        "position", "align", "blur", "glow", "stroke", "gradient_mode", "format", "quality"
    ]

    example_rows = [
        ["foto1.jpg", "Titolo|Sottotitolo", "Montserrat", "Bold", "purple", "instagram-square", "top", "center", "20", "true", "false", "vertical", "JPEG", "95"],
        ["foto2.jpg", "Solo Titolo", "Poppins", "SemiBold", "cyan", "instagram-story", "bottom", "left", "15", "false", "true", "radial", "PNG", "95"],
        ["foto3.jpg", "Testo Lungo|Seconda Riga", "BebasNeue", "Regular", "gold", "youtube-thumb", "center", "right", "25", "true", "false", "vertical", "JPEG", "90"],
    ]

    with output_path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(example_rows)

    print(f"📄 Template CSV generato: {output_path}")
    print(f"   Modifica il file e usa: python script.py csv --input {output_path.name} --out ./output")

def parse_csv_row(row: Dict[str, str], base_dir: Path) -> Dict[str, Any]:
    """Parse a single CSV row into configuration dictionary."""

    # Parse text (support pipe separator for multi-line)
    text_lines = row.get("text", "").split("|")

    # Parse boolean values
    def parse_bool(val: str) -> bool:
        return val.lower() in ("true", "yes", "1", "y")

    # Parse color
    color_str = row.get("color", "coral")
    try:
        color = parse_color(color_str)
    except:
        color = COLOR_PRESETS["coral"]

    # Parse preset or size
    preset_name = row.get("preset", "").strip()
    size = SOCIAL_PRESETS.get(preset_name) if preset_name else None

    # Build config
    config = {
        "image_path": base_dir / row["image"],
        "text_lines": text_lines,
        "font_name": row.get("font", "Montserrat"),
        "font_weight": row.get("weight", "Bold"),
        "cfg": RenderConfig(
            color=color,
            blur=int(row.get("blur", 15)),
            gradient=not parse_bool(row.get("no_gradient", "false")),
            gradient_mode=row.get("gradient_mode", "vertical"),
            glow=parse_bool(row.get("glow", "false")),
            stroke=parse_bool(row.get("stroke", "false")),
            watermark=row.get("watermark") if row.get("watermark") else None,
            out_format=row.get("format", "JPEG").upper(),
            quality=int(row.get("quality", 95)),
            size=size,
            position=row.get("position", "center"),
            align=row.get("align", "center"),
        ),
        "preset_name": preset_name if preset_name else None
    }

    return config

def csv_batch_process(
    csv_path: Path,
    out_dir: Path,
    base_dir: Optional[Path] = None,
    font_dir: Optional[Path] = None,
    show_progress: bool = True
) -> None:
    """Process images based on CSV configuration file."""

    if base_dir is None:
        base_dir = csv_path.parent

    ensure_out_dir(out_dir)

    # Read CSV
    rows = []
    with csv_path.open('r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        print("❌ CSV file is empty or invalid")
        return

    print(f"📊 CSV Batch: {len(rows)} configurazioni caricate")

    start = time.time()
    success_count = 0
    failed_count = 0

    # Progress bar
    pbar = tqdm(rows, desc="🎨 Processing CSV", disable=not show_progress, unit="img")

    for i, row in enumerate(pbar):
        try:
            config = parse_csv_row(row, base_dir)

            if show_progress:
                pbar.set_postfix({"file": config["image_path"].name[:25]})

            # Generate output filename
            stem = safe_stem(config["image_path"].stem)
            preset_suffix = f"_{config['preset_name']}" if config['preset_name'] else ""
            out_name = f"teaser_csv_{i+1:03d}_{stem}{preset_suffix}.{config['cfg'].out_format.lower()}"
            out_path = out_dir / out_name

            create_teaser_image(
                input_path=config["image_path"],
                output_path=out_path,
                text_lines=config["text_lines"],
                font_name=config["font_name"],
                font_weight=config["font_weight"],
                cfg=config["cfg"],
                font_dir=font_dir
            )

            success_count += 1

        except Exception as e:
            failed_count += 1
            if show_progress:
                print(f"\n  ⚠️  Errore su riga {i+1}: {e}")

    pbar.close()

    # Summary
    duration = time.time() - start
    duration_str = f"{int(duration // 60)}m {int(duration % 60)}s" if duration >= 60 else f"{duration:.1f}s"

    if show_progress:
        print(f"\n{'='*60}")
        print(f"✅ CSV Batch completato in {duration_str}")
        print(f"   📊 Totale: {len(rows)} immagini")
        print(f"   ✓ Successi: {success_count}")
        if failed_count > 0:
            print(f"   ✗ Falliti: {failed_count}")
        print(f"   📁 Output: {out_dir}")
        print(f"{'='*60}")

# ---------------------------- Batch & GUI Modes ----------------------------

def load_text_phrases(text_file: Path) -> List[List[str]]:
    content = text_file.read_text(encoding="utf-8")
    blocks = content.split('---')
    phrases = []
    for block in blocks:
        lines = [ln.strip() for ln in block.strip().splitlines() if ln.strip()]
        if lines:
            phrases.append(lines)
    return phrases

def batch_process(
    images: List[Path],
    phrases_blocks: List[List[str]],
    out_dir: Path,
    font_specs: List[Tuple[str, str]],
    cfg: RenderConfig,
    font_dir: Optional[Path] = None,
    show_progress: bool = True
) -> Path:
    ensure_out_dir(out_dir)
    n = min(len(images), len(phrases_blocks))
    start = time.time()

    report = {
        "timestamp": datetime.now(),
        "total_images": len(images),
        "total_phrases": len(phrases_blocks),
        "total_fonts": len(font_specs),
        "total_generated": n * len(font_specs),
        "successful": 0,
        "failed": 0,
        "duration": 0.0,
        "results": []
    }

    # Progress bar for images
    pbar_images = tqdm(range(n), desc="📸 Processing images", disable=not show_progress, unit="img")

    for i in pbar_images:
        img_path = images[i]
        text_lines = phrases_blocks[i]
        entry = {
            "phrase_index": i,
            "phrase_text": text_lines,
            "original_image": str(img_path),
            "variants": []
        }
        base = img_path.stem

        # Update progress bar with current file
        if show_progress:
            pbar_images.set_postfix({"file": img_path.name[:25], "variants": len(font_specs)})

        # Progress bar for font variants
        pbar_fonts = tqdm(font_specs, desc=f"  ↳ Fonts", disable=not show_progress, leave=False, unit="font")

        for (fname, fweight) in pbar_fonts:
            if show_progress:
                pbar_fonts.set_postfix({"font": f"{fname}:{fweight}"})

            out_name = f"teaser_{i+1:03d}_{safe_stem(fname)}_{safe_stem(fweight)}_{safe_stem(base)}.{cfg.out_format.lower()}"
            out_path = out_dir / out_name
            try:
                create_teaser_image(
                    input_path=img_path,
                    output_path=out_path,
                    text_lines=text_lines,
                    font_name=fname,
                    font_weight=fweight,
                    cfg=cfg,
                    font_dir=font_dir
                )
                entry["variants"].append({
                    "font_name": fname,
                    "font_weight": fweight,
                    "output_path": str(out_path),
                    "success": True
                })
                report["successful"] += 1
            except Exception as e:
                entry["variants"].append({
                    "font_name": fname,
                    "font_weight": fweight,
                    "output_path": str(out_path),
                    "success": False
                })
                report["failed"] += 1

        pbar_fonts.close()
        report["results"].append(entry)

    pbar_images.close()

    report["duration"] = time.time() - start
    report_path = out_dir / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
    generate_html_report(report, report_path)

    # Print summary
    if show_progress:
        duration_str = f"{int(report['duration'] // 60)}m {int(report['duration'] % 60)}s"
        print(f"\n{'='*60}")
        print(f"✅ Elaborazione completata in {duration_str}")
        print(f"   📊 Totale: {report['total_generated']} immagini generate")
        print(f"   ✓ Successi: {report['successful']}")
        if report['failed'] > 0:
            print(f"   ✗ Falliti: {report['failed']}")
        print(f"   📄 Report: {report_path.name}")
        print(f"{'='*60}")

    return report_path

def run_gui_interactive():
    if not TK_AVAILABLE:
        print("Tkinter non disponibile. Usa le modalità 'single' o 'batch' da CLI.")
        sys.exit(1)

    root = tk.Tk(); root.withdraw(); root.attributes('-topmost', True)

    img_paths = filedialog.askopenfilenames(
        title="Seleziona immagini",
        filetypes=[("Immagini", "*.jpg *.jpeg *.png *.webp *.gif"), ("Tutti i file", "*.*")]
    )
    if not img_paths:
        messagebox.showerror("Errore", "Nessuna immagine selezionata."); return

    text_file = filedialog.askopenfilename(
        title="Seleziona file TXT con frasi (--- separa i blocchi)",
        filetypes=[("File testo", "*.txt"), ("Tutti i file", "*.*")]
    )
    if not text_file:
        messagebox.showerror("Errore", "Nessun file di testo selezionato."); return

    out_dir = filedialog.askdirectory(title="Seleziona cartella di destinazione")
    if not out_dir:
        messagebox.showerror("Errore", "Nessuna cartella selezionata."); return

    # Simple defaults for GUI
    images = [Path(p) for p in img_paths]
    phrases = load_text_phrases(Path(text_file))
    cfg = RenderConfig(
        color=COLOR_PRESETS["coral"],
        blur=15,
        gradient=True,
        gradient_mode="vertical",
        glow=True,
        stroke=False,
        watermark=None,
        out_format="JPEG",
        quality=95,
        size=None,
    )
    report = batch_process(
        images=images,
        phrases_blocks=phrases,
        out_dir=Path(out_dir),
        font_specs=DEFAULT_SUGGESTED_FONTS,
        cfg=cfg
    )
    messagebox.showinfo("Fatto", f"Report generato:\n{report}")

# ---------------------------- Argparse ----------------------------

def parse_args():
    p = argparse.ArgumentParser(description="Teaser Image Generator v2")
    sub = p.add_subparsers(dest="mode", required=True)

    # SINGLE
    s1 = sub.add_parser("single", help="Elabora una singola immagine (headless)")
    s1.add_argument("--image", required=True, type=Path)
    s1.add_argument("--out", required=True, type=Path, help="Cartella output")
    s1.add_argument("--text", action="append", required=True, help="Riga di testo; usa più --text per più righe")
    s1.add_argument("--font", default="Montserrat")
    s1.add_argument("--weight", default="Bold")
    s1.add_argument("--color", default="coral", help=f"Preset: {', '.join(COLOR_PRESETS.keys())} o RGBA es. 255,140,140,255")
    s1.add_argument("--size", default=None, help="Resize es. 1600x900")
    s1.add_argument("--preset", default=None, choices=list(SOCIAL_PRESETS.keys()), help=f"Preset social media: {', '.join(SOCIAL_PRESETS.keys())}")
    s1.add_argument("--format", default="JPEG", choices=["JPEG","PNG","WEBP"])
    s1.add_argument("--quality", type=int, default=95)
    s1.add_argument("--blur", type=int, default=15)
    s1.add_argument("--no-gradient", action="store_true")
    s1.add_argument("--gradient-mode", default="vertical", choices=["vertical","radial"])
    s1.add_argument("--glow", action="store_true")
    s1.add_argument("--stroke", action="store_true")
    s1.add_argument("--wm", default=None, help="Watermark testo")
    s1.add_argument("--wm-logo", type=Path, default=None, help="Logo watermark (immagine)")
    s1.add_argument("--wm-position", default="bottom-right",
                    choices=["bottom-right", "bottom-left", "bottom-center", "top-right", "top-left", "top-center", "center-right", "center-left", "center"],
                    help="Posizione watermark logo")
    s1.add_argument("--wm-opacity", type=float, default=0.7, help="Opacità watermark logo (0.0-1.0)")
    s1.add_argument("--wm-size", type=int, default=None, help="Dimensione max watermark logo in pixel (default: 10%% immagine)")
    s1.add_argument("--position", default="center", help="Posizione testo: 'top', 'center', 'bottom', o percentuale (es. '30%%')")
    s1.add_argument("--align", default="center", choices=["left", "center", "right"], help="Allineamento orizzontale testo")
    s1.add_argument("--font-dir", type=Path, default=None, help="Cartella font locale per .ttf")
    s1.add_argument("--template", type=Path, default=None, help="Carica configurazione da template JSON")
    s1.add_argument("--save-template", type=Path, default=None, help="Salva configurazione corrente come template JSON")
    s1.add_argument("--autoinstall", action="store_true", help="(NON usato) placeholder per compatibilità")

    # BATCH
    s2 = sub.add_parser("batch", help="Batch multi-font (headless)")
    s2.add_argument("--images", nargs="+", required=True, type=Path)
    s2.add_argument("--texts", required=True, type=Path, help="TXT con blocchi separati da '---'")
    s2.add_argument("--out", required=True, type=Path)
    s2.add_argument("--fonts", nargs="+", default=[f"{n}:{w}" for n,w in DEFAULT_SUGGESTED_FONTS],
                    help="Lista 'Nome:Weight' (spazio separato)")
    s2.add_argument("--color", default="coral")
    s2.add_argument("--size", default=None)
    s2.add_argument("--preset", default=None, choices=list(SOCIAL_PRESETS.keys()), help=f"Preset social media: {', '.join(SOCIAL_PRESETS.keys())}")
    s2.add_argument("--format", default="JPEG", choices=["JPEG","PNG","WEBP"])
    s2.add_argument("--quality", type=int, default=95)
    s2.add_argument("--blur", type=int, default=15)
    s2.add_argument("--no-gradient", action="store_true")
    s2.add_argument("--gradient-mode", default="vertical", choices=["vertical","radial"])
    s2.add_argument("--glow", action="store_true")
    s2.add_argument("--stroke", action="store_true")
    s2.add_argument("--wm", default=None, help="Watermark testo")
    s2.add_argument("--wm-logo", type=Path, default=None, help="Logo watermark")
    s2.add_argument("--wm-position", default="bottom-right", help="Posizione watermark logo")
    s2.add_argument("--wm-opacity", type=float, default=0.7, help="Opacità watermark logo")
    s2.add_argument("--wm-size", type=int, default=None, help="Dimensione max watermark logo")
    s2.add_argument("--position", default="center", help="Posizione testo: 'top', 'center', 'bottom', o percentuale (es. '30%%')")
    s2.add_argument("--align", default="center", choices=["left", "center", "right"], help="Allineamento orizzontale testo")
    s2.add_argument("--font-dir", type=Path, default=None)
    s2.add_argument("--template", type=Path, default=None, help="Carica configurazione da template JSON")
    s2.add_argument("--save-template", type=Path, default=None, help="Salva configurazione corrente come template JSON")
    s2.add_argument("--quiet", action="store_true", help="Disabilita progress bar e output verboso")

    # GUI
    s3 = sub.add_parser("gui", help="Interfaccia grafica (richiede Tkinter)")

    # MULTI-PRESET (generate multiple social formats at once)
    s4 = sub.add_parser("multi", help="Genera multiple varianti con preset social diversi")
    s4.add_argument("--image", required=True, type=Path)
    s4.add_argument("--out", required=True, type=Path)
    s4.add_argument("--text", action="append", required=True, help="Riga di testo")
    s4.add_argument("--font", default="Montserrat")
    s4.add_argument("--weight", default="Bold")
    s4.add_argument("--presets", nargs="+", choices=list(SOCIAL_PRESETS.keys()),
                    default=["instagram-square", "instagram-story", "facebook-post"],
                    help=f"Lista preset da generare. Default: instagram-square instagram-story facebook-post")
    s4.add_argument("--color", default="coral")
    s4.add_argument("--blur", type=int, default=15)
    s4.add_argument("--no-gradient", action="store_true")
    s4.add_argument("--gradient-mode", default="vertical", choices=["vertical","radial"])
    s4.add_argument("--glow", action="store_true")
    s4.add_argument("--stroke", action="store_true")
    s4.add_argument("--wm", default=None, help="Watermark testo")
    s4.add_argument("--wm-logo", type=Path, default=None, help="Logo watermark")
    s4.add_argument("--wm-position", default="bottom-right", help="Posizione watermark logo")
    s4.add_argument("--wm-opacity", type=float, default=0.7, help="Opacità watermark logo")
    s4.add_argument("--wm-size", type=int, default=None, help="Dimensione max watermark logo")
    s4.add_argument("--position", default="center")
    s4.add_argument("--align", default="center", choices=["left", "center", "right"])
    s4.add_argument("--font-dir", type=Path, default=None)
    s4.add_argument("--format", default="JPEG", choices=["JPEG","PNG","WEBP"])
    s4.add_argument("--quality", type=int, default=95)

    # CSV BATCH
    s5 = sub.add_parser("csv", help="Batch avanzato con configurazioni da file CSV")
    s5.add_argument("--input", required=True, type=Path, help="File CSV con configurazioni")
    s5.add_argument("--out", required=True, type=Path, help="Cartella output")
    s5.add_argument("--base-dir", type=Path, default=None, help="Directory base per percorsi immagini relativi (default: cartella del CSV)")
    s5.add_argument("--font-dir", type=Path, default=None, help="Cartella font locale")
    s5.add_argument("--quiet", action="store_true", help="Disabilita progress bar")

    # CSV TEMPLATE
    s6 = sub.add_parser("csv-template", help="Genera un template CSV di esempio")
    s6.add_argument("--output", type=Path, default=Path("template.csv"), help="Nome file output (default: template.csv)")

    return p.parse_args()

def parse_color(cstr: str) -> Tuple[int, int, int, int]:
    if cstr in COLOR_PRESETS:
        return COLOR_PRESETS[cstr]
    if "," in cstr:
        parts = [int(x.strip()) for x in cstr.split(",")]
        if len(parts) == 3:
            parts.append(255)
        if len(parts) != 4 or any(not (0 <= v <= 255) for v in parts):
            raise ValueError("Colore RGBA non valido")
        return tuple(parts)  # type: ignore
    raise ValueError(f"Colore '{cstr}' non riconosciuto")

def main():
    args = parse_args()

    if args.mode == "gui":
        run_gui_interactive()
        return

    if args.mode == "csv-template":
        generate_csv_template(args.output)
        return

    if args.mode == "csv":
        show_progress = not getattr(args, 'quiet', False)
        csv_batch_process(
            csv_path=args.input,
            out_dir=args.out,
            base_dir=args.base_dir,
            font_dir=args.font_dir,
            show_progress=show_progress
        )
        return

    # Load template if specified, otherwise build from args
    if hasattr(args, 'template') and args.template:
        cfg = load_template(args.template)
        # CLI args can override template values
        if hasattr(args, 'color') and args.color != "coral":
            cfg.color = parse_color(args.color)
        if hasattr(args, 'blur') and args.blur != 15:
            cfg.blur = args.blur
        if hasattr(args, 'no_gradient') and args.no_gradient:
            cfg.gradient = False
        if hasattr(args, 'glow') and args.glow:
            cfg.glow = True
        if hasattr(args, 'stroke') and args.stroke:
            cfg.stroke = True
        if hasattr(args, 'position') and args.position != "center":
            cfg.position = args.position
        if hasattr(args, 'align') and args.align != "center":
            cfg.align = args.align
    else:
        # Build config from args
        # Handle preset (overrides --size if specified)
        target_size = None
        if hasattr(args, 'preset') and args.preset:
            target_size = SOCIAL_PRESETS[args.preset]
        elif hasattr(args, 'size') and args.size:
            target_size = parse_size(args.size)

        cfg = RenderConfig(
            color=parse_color(getattr(args, "color", "coral")),
            blur=getattr(args, "blur", 15),
            gradient=not getattr(args, "no_gradient", False),
            gradient_mode=getattr(args, "gradient_mode", "vertical"),
            glow=getattr(args, "glow", False),
            stroke=getattr(args, "stroke", False),
            watermark=getattr(args, "wm", None),
            out_format=getattr(args, "format", "JPEG"),
            quality=getattr(args, "quality", 95),
            size=target_size,
            position=getattr(args, "position", "center"),
            align=getattr(args, "align", "center"),
            watermark_logo=str(getattr(args, "wm_logo", None)) if getattr(args, "wm_logo", None) else None,
            watermark_position=getattr(args, "wm_position", "bottom-right"),
            watermark_opacity=getattr(args, "wm_opacity", 0.7),
            watermark_size=getattr(args, "wm_size", None),
        )

    # Save template if requested
    if hasattr(args, 'save_template') and args.save_template:
        save_template(cfg, args.save_template)

    if args.mode == "single":
        out_dir: Path = args.out
        ensure_out_dir(out_dir)
        stem = safe_stem(args.image.stem)

        # Add preset name to filename if used
        preset_suffix = f"_{args.preset}" if hasattr(args, 'preset') and args.preset else ""
        out_path = out_dir / f"teaser_single_{stem}{preset_suffix}.{cfg.out_format.lower()}"

        create_teaser_image(
            input_path=args.image,
            output_path=out_path,
            text_lines=args.text,
            font_name=args.font,
            font_weight=args.weight,
            cfg=cfg,
            font_dir=args.font_dir
        )
        print(f"✅ Saved: {out_path}")
        return

    if args.mode == "batch":
        images: List[Path] = args.images
        phrases = load_text_phrases(args.texts)
        font_specs: List[Tuple[str, str]] = []
        for spec in args.fonts:
            if ":" in spec:
                n, w = spec.split(":", 1)
            else:
                n, w = spec, "Regular"
            font_specs.append((n.strip(), w.strip()))

        show_progress = not getattr(args, 'quiet', False)

        report = batch_process(
            images=images,
            phrases_blocks=phrases,
            out_dir=args.out,
            font_specs=font_specs,
            cfg=cfg,
            font_dir=args.font_dir,
            show_progress=show_progress
        )
        if not show_progress:
            print(f"📊 Report: {report}")

    if args.mode == "multi":
        # Generate multiple preset variants
        out_dir: Path = args.out
        ensure_out_dir(out_dir)
        stem = safe_stem(args.image.stem)

        print(f"🎨 Generazione di {len(args.presets)} varianti per {args.image.name}...")
        start_time = time.time()

        # Progress bar for presets
        pbar = tqdm(args.presets, desc="🎨 Generating presets", unit="preset")

        for preset_name in pbar:
            pbar.set_postfix({"preset": preset_name})

            preset_size = SOCIAL_PRESETS[preset_name]

            # Create config for this preset
            preset_cfg = RenderConfig(
                color=parse_color(args.color),
                blur=args.blur,
                gradient=not args.no_gradient,
                gradient_mode=args.gradient_mode,
                glow=args.glow,
                stroke=args.stroke,
                watermark=args.wm,
                out_format=args.format,
                quality=args.quality,
                size=preset_size,
                position=args.position,
                align=args.align,
                watermark_logo=str(args.wm_logo) if args.wm_logo else None,
                watermark_position=args.wm_position,
                watermark_opacity=args.wm_opacity,
                watermark_size=args.wm_size,
            )

            out_path = out_dir / f"teaser_{stem}_{preset_name}.{preset_cfg.out_format.lower()}"

            create_teaser_image(
                input_path=args.image,
                output_path=out_path,
                text_lines=args.text,
                font_name=args.font,
                font_weight=args.weight,
                cfg=preset_cfg,
                font_dir=args.font_dir
            )

        pbar.close()

        duration = time.time() - start_time
        duration_str = f"{int(duration // 60)}m {int(duration % 60)}s" if duration >= 60 else f"{duration:.1f}s"
        print(f"\n{'='*60}")
        print(f"🎉 Completato in {duration_str}!")
        print(f"   📊 {len(args.presets)} varianti generate")
        print(f"   📁 Output: {out_dir}")
        print(f"{'='*60}")

if __name__ == "__main__":
    main()
