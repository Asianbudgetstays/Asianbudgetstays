#!/usr/bin/env python3
"""
Generate ready-to-upload Pinterest pin images (1000 x 1500, 2:3) with PIL.

Usage (from the en-travel-blog folder, after tools/build.py):
    python3 tools/make_pins.py

Reads pinterest-pins.json, data/hotels/*.json and the licensed photos in
images/ and writes images/pins/<pin id>.jpg for all 5 city pillars and 42
hotels:

  * hotel pins  -> images/hotels/<hotel_slug>/cover.jpg  (real hotel photo)
  * pillar pins -> images/hero-<city>.jpg                (city photo)

Layout: the photo fills the full width and the top ~70% of the pin (centre
cropped to 1000 x PHOTO_H, no text over it). The bottom ~30% is a dark
gradient (rgba(0,0,0,0) -> rgba(12,14,18,0.88)) that carries only the
city/area badge, the hotel name (or guide headline), the "$avg / night"
price and the Asia Budget Stays wordmark.
"""

from __future__ import annotations

import json
import pathlib

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = pathlib.Path(__file__).resolve().parent.parent
W, H = 1000, 1500
PHOTO_H = 1060  # top ~70.7% is the unobstructed photo

FONT_DIR = pathlib.Path("/usr/share/fonts/truetype/liberation")
SERIF_BOLD = FONT_DIR / "LiberationSerif-Bold.ttf"
SANS = FONT_DIR / "LiberationSans-Regular.ttf"
SANS_BOLD = FONT_DIR / "LiberationSans-Bold.ttf"

WHITE = (255, 255, 255)
GOLD = (255, 226, 168)
DARK = (12, 14, 18)

# Optional horizontal crop focus per photo (0 = left edge, 0.5 = centre,
# 1 = right edge). Only needed when centre-cropping cuts off the subject.
FOCUS_X = {
    "hotel-gracery-seoul": 0.85,             # keep the HOTEL GRACERY sign in frame
    "novotel-shanghai-clover": 0.30,        # keep the NOVOTEL roof sign in frame
    "bund-riverside-treasury-hotel": 0.65,  # keep more of THE TREASURY sign
}


def focus_for(key: str) -> float:
    return FOCUS_X.get(key, 0.5)


def hex_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def wrap(draw, text, font, max_width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=font) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_font(draw, text, path, max_width, max_lines, start, floor, max_height=None):
    size = start
    while size >= floor:
        font = ImageFont.truetype(str(path), size)
        lines = wrap(draw, text, font, max_width)
        lh = int(round(size * 1.08))
        ok_h = max_height is None or len(lines) * lh <= max_height
        if len(lines) <= max_lines and ok_h:
            return font, lines, size
        size -= 2
    font = ImageFont.truetype(str(path), floor)
    return font, wrap(draw, text, font, max_width), floor


def load_photo(path: pathlib.Path, w: int, h: int, focus_x: float) -> Image.Image:
    """Centre-crop the source photo to w:h (filling the frame) and upscale."""
    src = Image.open(path).convert("RGB")
    sw, sh = src.size
    target_ratio = w / h
    src_ratio = sw / sh
    if src_ratio > target_ratio:
        # wider than target: crop the sides
        cw = int(round(sh * target_ratio))
        cx = int(round((sw - cw) * focus_x))
        box = (cx, 0, cx + cw, sh)
    else:
        ch = int(round(sw / target_ratio))
        cy = int(round((sh - ch) * 0.5))
        box = (0, cy, sw, cy + ch)
    img = src.crop(box).resize((w, h), Image.LANCZOS)
    if img.width < w or img.height < h:  # upscaled: recover a bit of crispness
        img = img.filter(ImageFilter.UnsharpMask(radius=1.4, percent=60, threshold=2))
    return img


def build_background(photo: Image.Image) -> Image.Image:
    """Photo on top; the bottom ~30% is a dark gradient over solid DARK."""
    photo_h = photo.height
    bg = Image.new("RGB", (W, H), DARK)
    bg.paste(photo, (0, 0))

    def smooth(t: float) -> float:
        t = min(1.0, max(0.0, t))
        return t * t * (3 - 2 * t)

    # Darkness gradient: rgba(0,0,0,0) from ~57% -> rgba(12,14,18,0.88) at
    # ~75%, then held at 0.88 to the bottom edge (over the DARK panel).
    start, full = 840, 1120
    # Photo bottom edge melts into the panel so no hard seam shows at PHOTO_H.
    melt_start, melt_end = photo_h - 120, photo_h
    fade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fade)
    for y in range(start, H):
        a = 0.88 * smooth((y - start) / (full - start))
        fd.line([(0, y), (W, y)], fill=DARK + (int(round(255 * a)),))
    for y in range(melt_start, melt_end):
        a = smooth((y - melt_start) / (melt_end - melt_start))
        fd.line([(0, y), (W, y)], fill=DARK + (int(round(255 * a)),))
    return Image.alpha_composite(bg.convert("RGBA"), fade)


def draw_pin(pin, hotel, out_path: pathlib.Path):
    city_name = pin.get("city_name", "Shanghai")

    if hotel:
        photo_path = BASE / "images" / "hotels" / pin["hotel_slug"] / "cover.jpg"
        focus = focus_for(pin["hotel_slug"])
    else:
        photo_path = BASE / "images" / f"hero-{pin['city']}.jpg"
        focus = focus_for(f"hero-{pin['city']}")

    photo = load_photo(photo_path, W, PHOTO_H, focus)
    canvas = build_background(photo)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    M = 64  # side margin
    max_w = W - 2 * M

    def shadow_text(xy, text, font, fill, anchor=None, blur_layer=True):
        """Soft drop shadow for legibility over the gradient edge."""
        sx, sy = xy[0] + 2, xy[1] + 3
        d.text((sx, sy), text, font=font, fill=(0, 0, 0, 150), anchor=anchor)
        d.text(xy, text, font=font, fill=fill, anchor=anchor)

    # --- badge: CITY · AREA ---------------------------------------------
    if hotel:
        area = hotel["area"].split(" (")[0].strip()
        badge_text = f"{city_name.upper()} · {area.upper()}"
    else:
        badge_text = f"{city_name.upper()} · HOTEL GUIDE"
    bsize = 24
    while bsize > 16:
        bfont = ImageFont.truetype(str(SANS_BOLD), bsize)
        if d.textlength(badge_text, font=bfont) <= max_w - 44:
            break
        bsize -= 1
    bfont = ImageFont.truetype(str(SANS_BOLD), bsize)
    btw = d.textlength(badge_text, font=bfont)
    badge_top = 1072
    bh = 44
    d.rounded_rectangle([M, badge_top, M + btw + 44, badge_top + bh], radius=bh // 2,
                        fill=(255, 255, 255, 30), outline=(255, 255, 255, 120), width=2)
    d.text((M + 22, badge_top + bh // 2 + 1), badge_text, font=bfont, fill=WHITE + (245,), anchor="lm")

    # --- price row (anchored from the bottom) ---------------------------
    price_baseline = 1404
    if hotel:
        price_text = hotel["money"]
        ps = 92
        pfont = ImageFont.truetype(str(SERIF_BOLD), ps)
        while d.textlength(price_text, font=pfont) > max_w * 0.6 and ps > 60:
            ps -= 4
            pfont = ImageFont.truetype(str(SERIF_BOLD), ps)
        pw = d.textlength(price_text, font=pfont)
        shadow_text((M, price_baseline), price_text, pfont, GOLD + (255,), anchor="ls")
        nfont = ImageFont.truetype(str(SANS_BOLD), 36)
        shadow_text((M + pw + 16, price_baseline - 6), "/ night", nfont, WHITE + (240,), anchor="ls")
    else:
        line = pin.get("pillar_price_line", "8 hotels")
        price_text = line.split("·")[-1].strip() if "·" in line else line
        ps = 92
        pfont = ImageFont.truetype(str(SERIF_BOLD), ps)
        while d.textlength(price_text, font=pfont) > max_w * 0.66 and ps > 54:
            ps -= 4
            pfont = ImageFont.truetype(str(SERIF_BOLD), ps)
        pw = d.textlength(price_text, font=pfont)
        shadow_text((M, price_baseline), price_text, pfont, GOLD + (255,), anchor="ls")
        nfont = ImageFont.truetype(str(SANS_BOLD), 36)
        shadow_text((M + pw + 16, price_baseline - 6), "/ night", nfont, WHITE + (240,), anchor="ls")

    # --- headline / hotel name (sits right above the price) -------------
    name_bottom = price_baseline - ps - 16  # breathing room above the price
    name_top_min = badge_top + bh + 20
    avail_h = name_bottom - name_top_min
    if hotel:
        headline = hotel["short_name"]
        font, lines, size = fit_font(d, headline, SERIF_BOLD, max_w, 2, 76, 42, max_height=avail_h)
    else:
        headline = pin.get("pillar_headline") or f"Where to Stay in {city_name} on a Budget (2027)"
        font, lines, size = fit_font(d, headline, SERIF_BOLD, max_w, 3, 74, 40, max_height=avail_h)
    lh = int(round(size * 1.08))
    y = name_bottom - lh * len(lines)
    for ln in lines:
        shadow_text((M, y), ln, font, WHITE + (255,))
        y += lh

    # --- wordmark -------------------------------------------------------
    wf = ImageFont.truetype(str(SANS_BOLD), 25)
    d.line([(M, 1442), (W - M, 1442)], fill=(255, 255, 255, 70), width=2)
    d.text((M, 1456), "Asia Budget Stays", font=wf, fill=WHITE + (235,))

    out = Image.alpha_composite(canvas, layer).convert("RGB")
    out.save(out_path, "JPEG", quality=88, optimize=True, progressive=True)


def main():
    pins = json.loads((BASE / "pinterest-pins.json").read_text(encoding="utf-8"))
    fx = json.loads((BASE / "site.config.json").read_text(encoding="utf-8"))["fx"]["usdKrw"]
    hotels = {}
    for p in sorted((BASE / "data" / "hotels").glob("*.json")):
        h = json.loads(p.read_text(encoding="utf-8"))
        h["usd"] = round(h["price_krw"] / fx)
        h["money"] = f"${h['usd']}"
        hotels[h["slug"]] = h
    out_dir = BASE / "images" / "pins"
    out_dir.mkdir(parents=True, exist_ok=True)
    for pin in pins["pins"]:
        hotel = hotels.get(pin.get("hotel_slug")) if pin["type"] == "hotel" else None
        out = BASE / pin["image"]
        draw_pin(pin, hotel, out)
    print(f"wrote {len(pins['pins'])} pin images to {out_dir.relative_to(BASE)}")


if __name__ == "__main__":
    main()
