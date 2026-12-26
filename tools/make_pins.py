#!/usr/bin/env python3
"""
Generate ready-to-upload Pinterest pin images (1000 x 1500, 2:3) with PIL.

Usage (from the en-travel-blog folder, after tools/build.py):
    python3 tools/make_pins.py

Reads pinterest-pins.json + data/hotels/*.json and writes images/pins/<pin id>.jpg
for all 5 city pillars and 42 hotels. Uses the same gradient/skyline palette as
the site covers, so pins match the blog.
"""

from __future__ import annotations

import json
import pathlib
import random

from PIL import Image, ImageDraw, ImageFont

BASE = pathlib.Path(__file__).resolve().parent.parent
W, H = 1000, 1500

FONT_DIR = pathlib.Path("/usr/share/fonts/truetype/liberation")
SERIF_BOLD = FONT_DIR / "LiberationSerif-Bold.ttf"
SANS = FONT_DIR / "LiberationSans-Regular.ttf"
SANS_BOLD = FONT_DIR / "LiberationSans-Bold.ttf"

PALETTES = {
    "pillar": ("#141f47", "#b65f62"),
    "yuyuan": ("#6f1d1b", "#d35400"),
    "nanjing-road": ("#1f2b4d", "#3f6fb5"),
    "people-square": ("#16323f", "#2f7f9d"),
    "xintiandi": ("#4d2a17", "#dd8a3c"),
    "huaihai-road": ("#2c451d", "#7aa64e"),
    "lujiazui": ("#0d3450", "#2c7fb8"),
    "north-bund": ("#3a1d4f", "#a4528a"),
    "hongqiao": ("#493817", "#b58b3e"),
    "disney": ("#1c2566", "#5b6ee0"),
    # new cities
    "myeongdong": ("#3a1d3f", "#b25a8c"),
    "euljiro-sewoon": ("#1d2f45", "#4c7fae"),
    "dongdaemun": ("#14283d", "#3d7db3"),
    "insadong": ("#3b2a17", "#b07a3d"),
    "hongdae": ("#3a1a2c", "#c2557c"),
    "gangnam": ("#122c3c", "#2f7f9d"),
    "seoul-station": ("#2a2a45", "#6a6ab0"),
    "itaewon": ("#2f2138", "#8f5da8"),
    "tapdong": ("#0d3450", "#2c7fb8"),
    "yeondong": ("#1c3a52", "#3f85b5"),
    "jeju-airport": ("#16323f", "#2f7f9d"),
    "hamdeok": ("#0e4a52", "#2fa3a8"),
    "seongsan": ("#153a33", "#3a9c7f"),
    "aewol": ("#3a2f17", "#c08a3a"),
    "jungmun": ("#1e3a1d", "#5a9c4e"),
    "seogwipo-old-town": ("#2c3a4a", "#5b7fa8"),
    "haeundae": ("#0d3450", "#2c7fb8"),
    "gwangalli": ("#2a1d4a", "#7a5ad0"),
    "seomyeon": ("#42210f", "#d06a2c"),
    "busan-station": ("#1c2c44", "#3f6fb5"),
    "nampo": ("#3a1f28", "#b5526a"),
    "bugis-bras-basah": ("#1d2f45", "#4c7fae"),
    "chinatown": ("#4a1a14", "#d0543a"),
    "clarke-quay": ("#0e2f3f", "#2f8fa8"),
    "orchard-road": ("#3a1d4f", "#a4528a"),
    "little-india": ("#42220f", "#d07a2c"),
    "harbourfront": ("#12334a", "#3585c0"),
    "marina-bay-civic": ("#0d2560", "#3d6fd0"),
    "katong": ("#1d3a3a", "#3d9c94"),
}
FALLBACK = list(PALETTES.values())


def palette_for(key: str):
    return PALETTES.get(key) or FALLBACK[sum(ord(ch) for ch in key) % len(FALLBACK)]


def hex_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def gradient_bg(c1, c2):
    img = Image.new("RGB", (W, H), c2)
    px = img.load()
    for y in range(H):
        t = min(1.0, y / (H * 0.78))
        col = mix(c1, c2, t ** 1.15)
        for x in range(W):
            px[x, y] = col
    return img


def skyline_layer(img, seed, top_min, top_max, base_y, fill=(12, 20, 44), alpha=230):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rnd = random.Random(seed)
    x = -20
    while x < W + 20:
        w = rnd.randint(44, 112)
        h = rnd.randint(top_min, top_max)
        d.rectangle([x, base_y - h, x + w, base_y], fill=fill + (alpha,))
        for _ in range(rnd.randint(0, 3)):
            wx = x + rnd.randint(8, max(9, w - 18))
            wy = base_y - h + rnd.randint(12, max(14, h - 26))
            d.rectangle([wx, wy, wx + 8, wy + 11], fill=(255, 226, 168, 90))
        x += w + rnd.randint(3, 16)
    tx = rnd.randint(150, 720)
    th = 430
    top = base_y - th
    d.rectangle([tx - 5, top, tx + 5, base_y], fill=fill + (alpha,))
    for cy, r in [(base_y - th * 0.78, 26), (base_y - th * 0.50, 42), (base_y - th * 0.20, 30)]:
        d.ellipse([tx - r, cy - r, tx + r, cy + r], fill=fill + (alpha,))
    d.polygon([(tx - 22, base_y), (tx - 6, base_y - th * 0.32), (tx + 6, base_y - th * 0.32), (tx + 22, base_y)],
              fill=fill + (alpha,))
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"))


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


def fit_font(draw, text, path, max_width, max_lines, start, floor, max_height):
    size = start
    while size >= floor:
        font = ImageFont.truetype(str(path), size)
        lines = wrap(draw, text, font, max_width)
        lh = int(size * 1.08)
        if len(lines) <= max_lines and len(lines) * lh <= max_height:
            return font, lines, lh
        size -= 4
    font = ImageFont.truetype(str(path), floor)
    return font, wrap(draw, text, font, max_width), int(floor * 1.08)


def draw_pin(pin, hotel, out_path):
    pal_key = hotel["area_slug"] if hotel else pin.get("city", "pillar")
    pal = palette_for(pal_key)
    c1, c2 = hex_rgb(pal[0]), hex_rgb(pal[1])
    img = gradient_bg(c1, c2)
    img = img.convert("RGBA")

    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in [(280, 18), (215, 26), (150, 38), (98, 255)]:
        gd.ellipse([845 - r, 430 - r, 845 + r, 430 + r], fill=(255, 226, 168, a))
    img = Image.alpha_composite(img, glow).convert("RGB")

    seed = ((hotel["rank"] * 131 if hotel else 777) + 5 + sum(ord(ch) for ch in pin["city"]) % 97)
    skyline_layer(img, seed, 90, 300, 980, fill=(10, 16, 38), alpha=150)
    skyline_layer(img, seed + 9, 60, 220, 1010, fill=(8, 12, 28), alpha=235)

    fade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fade)
    for y in range(760, H):
        a = int(215 * min(1.0, (y - 760) / (H - 760)) ** 1.25)
        fd.line([(0, y), (W, y)], fill=(6, 8, 16, a))
    img = Image.alpha_composite(img.convert("RGBA"), fade).convert("RGB")

    d = ImageDraw.Draw(img, "RGBA")
    sans20 = ImageFont.truetype(str(SANS_BOLD), 26)
    sans22 = ImageFont.truetype(str(SANS), 28)
    sans24b = ImageFont.truetype(str(SANS_BOLD), 30)

    city_name = pin.get("city_name", "Shanghai")
    d.text((64, 58), "ASIA BUDGET STAYS", font=sans20, fill=(255, 255, 255, 235))
    right = f"{city_name.upper()} · 2027"
    d.text((W - 64 - d.textlength(right, font=sans20), 58), right, font=sans20, fill=(255, 255, 255, 235))
    d.line([(64, 108), (W - 64, 108)], fill=(255, 255, 255, 80), width=2)

    chip_text = (hotel["area_short"].upper() if hotel else f"{city_name.upper()} HOTEL GUIDE")
    chip_font = ImageFont.truetype(str(SANS_BOLD), 27)
    cw = d.textlength(chip_text, font=chip_font)
    if cw > 800:
        chip_text = chip_text[:34].rstrip() + "…"
        cw = d.textlength(chip_text, font=chip_font)
    d.rounded_rectangle([64, 146, 64 + cw + 44, 204], radius=29, fill=(255, 255, 255, 38),
                        outline=(255, 255, 255, 120), width=2)
    d.text((86, 158), chip_text, font=chip_font, fill=(255, 255, 255, 240))

    headline = hotel["short_name"] if hotel else (pin.get("pillar_headline") or f"Where to Stay in {city_name} on a Budget (2027)")
    font, lines, lh = fit_font(d, headline, SERIF_BOLD, 660, max_lines=4, start=116, floor=60, max_height=520)
    y = 250
    for ln in lines:
        d.text((64, y), ln, font=font, fill=(255, 255, 255, 255))
        y += lh
    y += 18

    if hotel:
        price_y = 1026
        big = hotel["money"]
        f_big = ImageFont.truetype(str(SERIF_BOLD), 188)
        d.text((64, price_y), big, font=f_big, fill=(255, 226, 168, 255))
        bw = d.textlength(big, font=f_big)
        f_mid = ImageFont.truetype(str(SANS_BOLD), 40)
        d.text((64 + bw + 26, price_y + 54), "avg / night", font=f_mid, fill=(255, 255, 255, 245))
        f_small = ImageFont.truetype(str(SANS), 30)
        d.text((64 + bw + 28, price_y + 108), "Jan–Mar weekday average", font=f_small, fill=(255, 255, 255, 215))
        d.text((64 + bw + 28, price_y + 150), f"₩{hotel['price_krw']:,} · taxes incl.", font=f_small, fill=(255, 255, 255, 215))
        tail = " walk" if hotel.get("transit_kind", "metro") == "metro" else ""
        facts = f"{hotel['metro']['station']} · {hotel['metro']['walk']}{tail}   |   Score {hotel['score']} / 10"
    else:
        price_y = 1010
        f_big = ImageFont.truetype(str(SERIF_BOLD), 94)
        d.text((64, price_y), pin.get("pillar_price_line", "8 hotels"), font=f_big, fill=(255, 226, 168, 255))
        f_mid = ImageFont.truetype(str(SANS_BOLD), 36)
        d.text((64, price_y + 126), pin.get("pillar_sub1", ""), font=f_mid, fill=(255, 255, 255, 240))
        d.text((64, price_y + 178), pin.get("pillar_sub2", ""), font=f_mid, fill=(255, 255, 255, 240))
        facts = pin.get("pillar_facts", "")

    d.text((64, H - 108), facts, font=sans22, fill=(255, 255, 255, 220))
    d.text((64, H - 56), "Full guide & prices on the blog →", font=sans24b, fill=(255, 226, 168, 240))
    d.text((W - 64 - d.textlength("Asia Budget Stays", font=sans22), H - 56), "Asia Budget Stays",
           font=sans22, fill=(255, 255, 255, 190))

    img.save(out_path, "JPEG", quality=88, optimize=True, progressive=True)


def main():
    pins = json.loads((BASE / "pinterest-pins.json").read_text(encoding="utf-8"))
    fx = json.loads((BASE / "site.config.json").read_text(encoding="utf-8"))["fx"]["usdKrw"]
    hotels = {}
    for p in sorted((BASE / "data" / "hotels").glob("*.json")):
        h = json.loads(p.read_text(encoding="utf-8"))
        h["usd"] = round(h["price_krw"] / fx)
        h["money"] = f"${h['usd']}"
        h.setdefault("transit_kind", (h.get("metro") or {}).get("kind", "metro"))
        h.setdefault("area_short", h["area"])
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
