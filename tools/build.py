#!/usr/bin/env python3
"""
Asia Budget Stays — multi-city static site builder.

Usage (from the en-travel-blog folder):
    python3 tools/build.py

What it does
  1. Reads site.config.json (site name, base URL, affiliate IDs, FX rate),
     data/cities/*.json (one file per city: Shanghai, Seoul, Jeju, Busan,
     Singapore, Chiang Mai, Nha Trang — each with its pillar-guide content and
     hero photo credit) and data/hotels/*.json (one file per hotel, 62 in
     total; each has "city").
  2. Generates:
       index.html                                 (multi-city home + hotel finder)
       pillars/<city>-guide.html                  (one pillar guide per city)
       hotels/<slug>.html                         (one per hotel, 62)
       about.html, 404.html
       sitemap.xml, robots.txt, .nojekyll
       pinterest-pins.json, pinterest-guide.md    (5 pillar + 42 hotel pins)
       images/hotels/<slug>/cover.svg             (fallback art only if no photo)
       assets/img/favicon.svg, assets/img/logo.svg
  3. Validates the output (affiliate params, GA4 tag, Google verification,
     Pinterest limits, internal links, local photos, sitemap).

Photos
  Each hotel's cover comes from images/hotels/<slug>/<cover.file> (cover.jpg,
  1200x675 16:9) and is credited via the "cover" block in data/hotels/<slug>.json.
  For all 62 hotels these are real hotel-supplied photos from the property's
  Trip.com listing (cover.actual_hotel_photo = true). Extra gallery photos
  photo-2..photo-8.* (4:3) are shown on the review page when present.
  City hero photos live at images/hero-<city>.jpg (1200x900 4:3) with credits
  in data/cities/<city>.json -> heroPhoto (Pexels stock photos, illustrative).

To swap affiliate IDs later: edit site.config.json and re-run this script.
To add a city: add data/cities/<slug>.json + data/hotels/<slug>.json with
"city": "<slug>" and images, then re-run.
"""

from __future__ import annotations

import datetime as _dt
import html
import json
import os
import pathlib
import random
import re
import sys

BASE = pathlib.Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------------
# Config & data
# --------------------------------------------------------------------------

CFG = json.loads((BASE / "site.config.json").read_text(encoding="utf-8"))
if os.environ.get("SITE_BASE_URL", "").strip():
    CFG["site"]["baseUrl"] = os.environ["SITE_BASE_URL"].strip()
SITE = CFG["site"]

AFF = CFG["affiliate"]
FX = CFG["fx"]
USD_KRW = int(FX["usdKrw"])

SITE_NAME = SITE["name"]
BASE_URL = SITE["baseUrl"].rstrip("/")
UPDATED = SITE["updated"]
UPDATED_D = _dt.date.fromisoformat(UPDATED)
UPDATED_LONG = f"{UPDATED_D.strftime('%B')} {UPDATED_D.day}, {UPDATED_D.year}"
GA4_ID = (SITE.get("ga4MeasurementId") or "").strip()
GOOGLE_VERIFICATION = (SITE.get("googleSiteVerification") or "").strip()

DISCLOSURE = (
    "Disclosure: This post contains affiliate links. If you book through them, "
    "we may earn a small commission at no extra cost to you."
)
DISCLOSURE_SHORT = (
    "This site earns commissions from Agoda and Trip.com when you book through our links. "
    "It never changes the price you pay or what we write."
)


def e(s) -> str:
    return html.escape(str(s), quote=True)


def md(text: str) -> str:
    """Escape HTML then turn **bold** into <strong>bold</strong> (inline markdown)."""
    t = e(text)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)


def money(n: int) -> str:
    return f"${int(round(n)):,}"


def krw(n: int) -> str:
    return f"₩{int(n):,}"


def jsonld(obj) -> str:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return raw.replace("</", "<\\/")


def first_int(text: str) -> int:
    m = re.search(r"\d+", str(text))
    return int(m.group()) if m else 0


# --------------------------------------------------------------------------
# Cities & hotels
# --------------------------------------------------------------------------

def load_cities() -> list[dict]:
    cities = []
    for p in sorted((BASE / "data" / "cities").glob("*.json")):
        c = json.loads(p.read_text(encoding="utf-8"))
        c["pillarPath"] = f"/pillars/{c['pillarSlug']}.html"
        cities.append(c)
    cities.sort(key=lambda c: c.get("order", 99))
    return cities


CITIES = load_cities()
CITY_BY_SLUG = {c["slug"]: c for c in CITIES}


def city_of(h: dict) -> dict:
    return CITY_BY_SLUG[h["city"]]


def load_hotels() -> list[dict]:
    hotels = []
    for p in sorted((BASE / "data" / "hotels").glob("*.json")):
        h = json.loads(p.read_text(encoding="utf-8"))
        h.setdefault("city", "shanghai")
        if h["city"] not in CITY_BY_SLUG:
            raise SystemExit(f"{p.name}: unknown city {h['city']!r}")
        city = CITY_BY_SLUG[h["city"]]
        h["rank"] = int(h["rank"])
        h["trip_hotel_id"] = int(h["trip_hotel_id"])
        h["agoda_hid"] = str(h["agoda_hid"])
        h["score"] = float(h["score"])
        h["reviews"] = int(h["reviews"])
        h["price_krw"] = int(h["price_krw"])
        h["usd"] = round(h["price_krw"] / USD_KRW)
        h["samples_usd"] = [
            dict(s, usd=round(int(s["krw"]) / USD_KRW)) for s in h["samples"]
        ]
        h["walk_min"] = first_int(h["metro"]["walk"])
        h["url"] = f"/hotels/{h['slug']}.html"
        h["pillarPath"] = city["pillarPath"]
        h["trip_url"] = trip_url(h)
        h["agoda_url"] = agoda_url(h)
        h["money"] = f"${h['usd']}"
        h["best_usd"] = min(s["usd"] for s in h["samples_usd"])
        h["worst_usd"] = max(s["usd"] for s in h["samples_usd"])
        h["area_short"] = h.get("area_short") or h["area"]
        h["city_name"] = city["name"]
        h["transitLabel"] = city["transitLabel"]
        h["transit_kind"] = h["metro"].get("kind", "metro")
        hotels.append(h)
    hotels.sort(key=lambda x: (CITY_BY_SLUG[x["city"]]["order"], x["rank"]))
    for i, h in enumerate(hotels):
        h["order_index"] = i
    return hotels


def trip_url(h: dict) -> str:
    """English Trip.com deep link built from the stored hotel ID + ad ID.

    kr.trip.com -> www.trip.com, plus locale=en-US & curr=USD.
    trip_sub3 (the per-hotel Trip.com ad id) is only present for the Shanghai
    hotels that have one; the other cities' links omit it.
    """
    t = AFF["trip"]
    city = h.get("city", "shanghai")
    url_city = (CITY_BY_SLUG.get(city) or {}).get("tripUrlSlug") or city
    q = (
        f"Allianceid={t['allianceId']}&SID={t['sid']}&trip_sub1={t['tripSub1']}"
    )
    if h.get("trip_ad_id"):
        q += f"&trip_sub3={h['trip_ad_id']}"
    q += f"&locale={t['locale']}&curr={t['curr']}"
    return (
        f"https://{t['domain']}/hotels/{url_city}-hotel-detail-{h['trip_hotel_id']}"
        f"/{h['trip_slug']}/?{q}"
    )


def agoda_url(h: dict) -> str:
    """English Agoda partner link: official Text Link format (hl=en-us) plus
    currency=USD. Note: Agoda still localises the UI from the visitor's browser
    language (Accept-Language) — no URL parameter overrides that — but hl/currency
    set the English + USD default for visitors without a Korean-language browser.
    """
    a = AFF["agoda"]
    return (
        f"https://{a['domain']}/partners/partnersearch.aspx?pcs={a['pcs']}"
        f"&cid={a['cid']}&hl={a['hl']}&currency={a.get('currency', 'USD')}&hid={h['agoda_hid']}"
    )


HOTELS = load_hotels()
BY_SLUG = {h["slug"]: h for h in HOTELS}

CITY_HOTELS: dict[str, list[dict]] = {
    c["slug"]: [h for h in HOTELS if h["city"] == c["slug"]] for c in CITIES
}

# Neighbourhood chips per city (in rank order of first hotel)
CITY_AREAS: dict[str, list[dict]] = {}
for _c in CITIES:
    _areas: list[dict] = []
    for _h in CITY_HOTELS[_c["slug"]]:
        found = next((a for a in _areas if a["slug"] == _h["area_slug"]), None)
        if not found:
            found = {"slug": _h["area_slug"], "name": _h["area_short"], "hotels": []}
            _areas.append(found)
        found["hotels"].append(_h)
    CITY_AREAS[_c["slug"]] = _areas

TOTAL_HOTELS = len(HOTELS)
MIN_USD = min(h["usd"] for h in HOTELS)
MAX_USD = max(h["usd"] for h in HOTELS)
METRO_WALK10 = sum(
    1 for h in HOTELS if h["transit_kind"] == "metro" and h["walk_min"] <= 10
)
WALK10 = sum(
    1 for h in HOTELS if h["transit_kind"] != "bus" and h["walk_min"] <= 10
)

# --------------------------------------------------------------------------
# Small HTML helpers
# --------------------------------------------------------------------------


def image_for(h: dict, root: str) -> str:
    """Return the image path for a hotel card / hero.

    Priority: the hotel's local cover photo (data/hotels/<slug>.json -> cover.file),
    then photo-1.* (legacy auto slot), then the copyright-free SVG fallback.
    """
    folder = BASE / "images" / "hotels" / h["slug"]
    cover = h.get("cover") or {}
    if cover.get("file") and (folder / cover["file"]).exists():
        return f"{root}images/hotels/{h['slug']}/{cover['file']}"
    for ext in ("jpg", "jpeg", "webp", "png"):
        if (folder / f"photo-1.{ext}").exists():
            return f"{root}images/hotels/{h['slug']}/photo-1.{ext}"
    return f"{root}images/hotels/{h['slug']}/cover.svg"


def photo_credit(info: dict | None, tag: str = "figcaption") -> str:
    """Credit line for a photo.

    - Real hotel photos (actual_hotel_photo): caption + link to the listing.
    - Illustrative Pexels photos: caption + photographer link / source.
    """
    if not info:
        return ""
    caption = (info.get("caption") or "").strip()
    if info.get("actual_hotel_photo"):
        label = info.get("credit") or "Trip.com listing gallery"
        url = info.get("page_url") or info.get("source_url") or ""
        if url:
            return (
                f'<{tag} class="photo-credit">{e(caption)} Photo: '
                f'<a href="{e(url)}" target="_blank" rel="noopener">{e(label)}</a>.</{tag}>'
            )
        return f'<{tag} class="photo-credit">{e(caption)} Photo: {e(label)}.</{tag}>'
    name = info.get("photographer") or ""
    source = info.get("source") or "Pexels"
    url = info.get("photographer_url") or info.get("source_url") or ""
    if name and url:
        credit = f' <a href="{e(url)}" target="_blank" rel="noopener">{e(name)}</a> / {e(source)}.'
    elif name:
        credit = f" {e(name)} / {e(source)}."
    else:
        credit = ""
    return f'<{tag} class="photo-credit">{e(caption)}{credit}</{tag}>'


def extra_photos(h: dict, root: str) -> list[str]:
    folder = BASE / "images" / "hotels" / h["slug"]
    out = []
    for i in range(2, 9):
        for ext in ("jpg", "jpeg", "webp", "png"):
            p = folder / f"photo-{i}.{ext}"
            if p.exists():
                out.append(f"{root}images/hotels/{h['slug']}/{p.name}")
                break
    return out


def book_buttons(h: dict, root: str, small: bool = False, labels: bool = True) -> str:
    cls = "btn btn-sm" if small else "btn"
    if small:
        return (
            f'<a class="btn btn-agoda btn-xs" href="{e(h["agoda_url"])}" target="_blank" '
            f'rel="sponsored nofollow noopener">Agoda</a>'
            f'<a class="btn btn-trip btn-xs" href="{e(h["trip_url"])}" target="_blank" '
            f'rel="sponsored nofollow noopener">Trip.com</a>'
        )
    agoda_label = "Check price on Agoda" if labels else "Agoda"
    trip_label = "Check price on Trip.com" if labels else "Trip.com"
    return (
        f'<a class="{cls} btn-agoda" href="{e(h["agoda_url"])}" target="_blank" '
        f'rel="sponsored nofollow noopener">{agoda_label} <span aria-hidden="true">→</span></a>'
        f'<a class="{cls} btn-trip" href="{e(h["trip_url"])}" target="_blank" '
        f'rel="sponsored nofollow noopener">{trip_label} <span aria-hidden="true">→</span></a>'
    )


def disclosure_box(extra_class: str = "") -> str:
    return (
        f'<div class="disclosure {extra_class}">'
        f'<span class="d-badge" aria-hidden="true">i</span>'
        f"<p>{e(DISCLOSURE)}</p>"
        f"</div>"
    )


def header(root: str, current: str = "") -> str:
    def link(key, href, label):
        cur = ' aria-current="page"' if key == current else ""
        return f'<a href="{href}"{cur}>{label}</a>'

    nav = "".join([
        link("home", f"{root}index.html", "Home"),
        link("guides", f"{root}index.html#cities", "City guides"),
        link("hotels", f"{root}index.html#stays", "Hotels"),
        link("about", f"{root}about.html", "About"),
    ])
    mark = (
        '<svg viewBox="0 0 64 64" role="img" aria-hidden="true">'
        '<rect width="64" height="64" rx="14" fill="#c2401f"/>'
        '<circle cx="45" cy="20" r="8" fill="#ffe3c2"/>'
        '<path d="M10 50h44v5H10z" fill="#fff"/>'
        '<path d="M13 49V36h8v13zM24 49V27h9v22zM36 49V32h8v17zM47 49V40h6v9z" fill="#fff"/>'
        "</svg>"
    )
    return (
        '<header class="site-header">'
        '<div class="wrap header-inner">'
        f'<a class="brand" href="{root}index.html" aria-label="{e(SITE_NAME)} — home">'
        f'<span class="brand-mark">{mark}</span>'
        f'<span class="brand-text"><strong>{e(SITE_NAME)}</strong>'
        f"<small>Hotel guides that do the math</small></span></a>"
        f'<nav class="site-nav" aria-label="Main">{nav}</nav>'
        '<button class="theme-toggle" type="button" data-theme-toggle '
        'aria-label="Switch between light and dark theme" title="Light / dark theme">'
        '<svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
        'stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/>'
        '<path d="M12 2.5v2.2M12 19.3v2.2M4.2 4.2l1.6 1.6M18.2 18.2l1.6 1.6M2.5 12h2.2M19.3 12h2.2'
        'M4.2 19.8l1.6-1.6M18.2 5.8l1.6-1.6"/></svg>'
        '<svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
        'stroke-linejoin="round" aria-hidden="true"><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7z"/></svg>'
        "</button>"
        "</div>"
        "</header>"
    )


def footer(root: str) -> str:
    guide_links = "".join(
        f'<li><a href="{root}pillars/{c["pillarSlug"]}.html">Where to stay in {e(c["name"])} (2027)</a></li>'
        for c in CITIES
    )
    return (
        '<footer class="site-footer">'
        '<div class="wrap footer-grid">'
        '<div class="footer-brand">'
        f'<p class="footer-logo">{e(SITE_NAME)}</p>'
        f"<p>{e(SITE['description'])}</p>"
        "</div>"
        f"<div><h4>City guides</h4><ul>{guide_links}</ul></div>"
        "<div><h4>Site</h4><ul>"
        f'<li><a href="{root}about.html">About &amp; disclosure</a></li>'
        f'<li><a href="{root}about.html#privacy">Privacy</a></li>'
        f'<li><a href="{root}sitemap.xml">Sitemap</a></li>'
        "</ul></div>"
        "</div>"
        '<div class="wrap footer-legal">'
        f"<p><strong>Affiliate disclosure:</strong> {e(DISCLOSURE_SHORT)}</p>"
        f"<p>© {UPDATED[:4]} {e(SITE_NAME)} · Prices, distances and guest scores were checked in December 2026 "
        "and change over time — always confirm on the booking site before you pay.</p>"
        "</div>"
        "</footer>"
    )


THEME_BOOT = (
    "<script>(function(){try{var t=localStorage.getItem('abs-theme');"
    "if(t==='dark'||t==='light')document.documentElement.setAttribute('data-theme',t);}catch(e){}})();</script>"
)


def ga4_tag() -> str:
    """Google Analytics 4 gtag.js snippet for every page <head>."""
    if not GA4_ID:
        return ""
    gid = e(GA4_ID)
    return (
        "<!-- Google tag (gtag.js) -->\n"
        f'<script async src="https://www.googletagmanager.com/gtag/js?id={gid}"></script>\n'
        "<script>\n"
        "window.dataLayer = window.dataLayer || [];\n"
        "function gtag(){dataLayer.push(arguments);}\n"
        "gtag('js', new Date());\n"
        f"gtag('config', '{gid}');\n"
        "</script>\n"
    )


def head(*, title, desc, canonical_path, root, jsonld_blocks=(), og_type="website", og_image=None) -> str:
    og_image = og_image or "images/hero-shanghai.jpg"
    canonical = BASE_URL + canonical_path
    og_img = BASE_URL + "/" + og_image.lstrip("/")
    ld = "".join(
        f'<script type="application/ld+json">{jsonld(b)}</script>' for b in jsonld_blocks
    )
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{e(title)}</title>\n"
        f'<meta name="description" content="{e(desc)}">\n'
        f'<link rel="canonical" href="{e(canonical)}">\n'
        '<meta name="robots" content="index, follow, max-image-preview:large">\n'
        f'<meta name="author" content="{e(SITE["author"])}">\n'
        '<meta name="theme-color" content="#faf8f4" media="(prefers-color-scheme: light)">\n'
        '<meta name="theme-color" content="#0f1115" media="(prefers-color-scheme: dark)">\n'
        f'<meta property="og:type" content="{og_type}">\n'
        f'<meta property="og:site_name" content="{e(SITE_NAME)}">\n'
        f'<meta property="og:title" content="{e(title)}">\n'
        f'<meta property="og:description" content="{e(desc)}">\n'
        f'<meta property="og:url" content="{e(canonical)}">\n'
        f'<meta property="og:image" content="{e(og_img)}">\n'
        f'<meta property="og:locale" content="{e(SITE["locale"])}">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{e(title)}">\n'
        f'<meta name="twitter:description" content="{e(desc)}">\n'
        f'<meta name="twitter:image" content="{e(og_img)}">\n'
        f'<link rel="icon" href="{root}assets/img/favicon.svg" type="image/svg+xml">\n'
        f'<link rel="stylesheet" href="{root}assets/css/style.css">\n'
        f"{THEME_BOOT}\n"
        f"{ld}\n"
        "<!-- AGODA_VERIFICATION_META -->\n"
        + (SITE.get("agodaVerificationMeta", "").strip() + "\n" if SITE.get("agodaVerificationMeta", "").strip() else "")
        + (f'<meta name="google-site-verification" content="{e(GOOGLE_VERIFICATION)}">\n' if GOOGLE_VERIFICATION else "")
        + ga4_tag()
        + "</head>\n"
    )


def page_shell(*, title, desc, canonical_path, root, main_html, current="", jsonld_blocks=(), og_type="website", og_image=None) -> str:
    return (
        head(title=title, desc=desc, canonical_path=canonical_path, root=root,
             jsonld_blocks=jsonld_blocks, og_type=og_type, og_image=og_image)
        + "<body>\n"
        '<a class="skip-link" href="#main">Skip to content</a>\n'
        + header(root, current)
        + '<main id="main">\n'
        + main_html
        + "\n</main>\n"
        + footer(root)
        + f'<script src="{root}assets/js/site.js" defer></script>\n'
        + "</body>\n</html>\n"
    )


ORG_LD = {
    "@type": "Organization",
    "name": SITE_NAME,
    "url": BASE_URL + "/",
    "logo": BASE_URL + "/assets/img/logo.svg",
}


def breadcrumb_ld(items):
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": BASE_URL + path}
            for i, (name, path) in enumerate(items)
        ],
    }


def faq_ld(faqs):
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": f["q"],
             "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
            for f in faqs
        ],
    }


def faq_html(faqs) -> str:
    out = ['<div class="faq">']
    for f in faqs:
        out.append(
            f"<details><summary>{e(f['q'])}</summary><p>{e(f['a'])}</p></details>"
        )
    out.append("</div>")
    return "".join(out)


# --------------------------------------------------------------------------
# Home page
# --------------------------------------------------------------------------


def hotel_card(h: dict, root: str) -> str:
    city = city_of(h)
    search = " ".join([
        h["name"], h["short_name"], h["area"], h["area_short"], h["metro"]["station"],
        h["card_blurb"], h["best_for"], " ".join(h.get("tags", [])), city["name"],
        f"{city['name']} hotel", f"{h['city']} hotel",
    ]).lower()
    img = image_for(h, root)
    return (
        f'<article class="hotel-card" data-city="{city["slug"]}" data-area="{e(h["area_slug"])}" '
        f'data-rank="{h["rank"]}" data-order="{h["order_index"]}" data-price="{h["usd"]}" '
        f'data-score="{h["score"]}" data-walk="{h["walk_min"]}" data-search="{e(search)}">'
        f'<a class="card-media" href="{root}hotels/{h["slug"]}.html" aria-hidden="true" tabindex="-1">'
        f'<img src="{img}" alt="" width="1200" height="675" loading="lazy" decoding="async">'
        f'<span class="card-rank">{e(city["name"])} · #{h["rank"]} · {e(h["area_short"])}</span></a>'
        '<div class="card-body">'
        f'<h3 class="card-title"><a href="{root}hotels/{h["slug"]}.html">{e(h["short_name"])}</a></h3>'
        f'<p class="card-blurb">{e(h["card_blurb"])}</p>'
        f'<div class="card-price"><span class="price-usd">{h["money"]}</span>'
        f'<span class="price-note">avg / night · Jan–Mar · {krw(h["price_krw"])}</span></div>'
        '<div class="card-meta">'
        f'<span><b>{e(city["transitLabel"])}</b> {e(h["metro"]["station"])} · {e(h["metro"]["walk"])}</span>'
        f'<span><b>Score</b> {h["score"]} / 10</span></div>'
        f'<a class="card-review" href="{root}hotels/{h["slug"]}.html">Read the full review →</a>'
        f'<div class="card-booking">{book_buttons(h, root, small=True)}</div>'
        "</div></article>"
    )


def city_card(c: dict, root: str) -> str:
    hs = CITY_HOTELS[c["slug"]]
    lo = min(h["usd"] for h in hs)
    hi = max(h["usd"] for h in hs)
    local = ""
    if c.get("name_local") and c["name_local"] != c["name"]:
        local_lang = c.get("nameLocalLang") or ("zh" if c["slug"] == "shanghai" else "ko")
        local = f' <span class="city-local" lang="{local_lang}">{e(c["name_local"])}</span>'
    return (
        f'<article class="city-card" data-city="{c["slug"]}">'
        f'<a class="city-media" href="{root}pillars/{c["pillarSlug"]}.html" tabindex="-1" aria-hidden="true">'
        f'<img src="{root}{c["heroImage"]}" alt="" width="1200" height="675" loading="lazy" decoding="async">'
        f'<span class="card-rank">{len(hs)} hotels · ${lo}–${hi}</span></a>'
        '<div class="city-body">'
        f'<p class="city-meta">{e(c["cardTagline"])}</p>'
        f'<h3 class="city-name"><a href="{root}pillars/{c["pillarSlug"]}.html">{e(c["name"])}{local}</a></h3>'
        f'<p class="city-blurb">{e(c["cardBlurb"])}</p>'
        '<div class="city-links">'
        f'<a class="card-review" href="{root}pillars/{c["pillarSlug"]}.html">Read the {e(c["name"])} guide →</a>'
        f'<a class="city-filter-link" href="{root}index.html?city={c["slug"]}#stays">See all {len(hs)} hotels</a>'
        "</div></div></article>"
    )


def build_home() -> str:
    root = ""
    cards = "\n".join(hotel_card(h, root) for h in HOTELS)

    city_chips = [
        f'<button class="chip chip-city" type="button" data-city="all" aria-pressed="true">'
        f'All cities <span class="count">({TOTAL_HOTELS})</span></button>'
    ]
    for c in CITIES:
        n = len(CITY_HOTELS[c["slug"]])
        city_chips.append(
            f'<button class="chip chip-city" type="button" data-city="{c["slug"]}" aria-pressed="false">'
            f'{e(c["name"])} <span class="count">({n})</span></button>'
        )
    city_chips_html = "\n".join(city_chips)

    area_chips = [
        '<button class="chip" type="button" data-area="all" data-city="any" aria-pressed="true">All areas</button>'
    ]
    for c in CITIES:
        for a in CITY_AREAS[c["slug"]]:
            area_chips.append(
                f'<button class="chip" type="button" data-area="{a["slug"]}" data-city="{c["slug"]}" '
                f'aria-pressed="false" hidden>{e(a["name"])} <span class="count">({len(a["hotels"])})</span></button>'
            )
    area_chips_html = "\n".join(area_chips)

    city_cards = "\n".join(city_card(c, root) for c in CITIES)
    city_cards += (
        '\n<a class="city-card city-card-all" href="#stays">'
        '<span class="city-all-body">'
        f'<span class="city-meta">All {len(CITIES)} cities in one list</span>'
        f'<span class="city-name">Browse all {TOTAL_HOTELS} stays →</span>'
        '<span class="city-blurb">Filter by city, neighbourhood, price or guest score in the hotel finder below.</span>'
        "</span></a>"
    )

    hero_photo = CITIES[0]["heroPhoto"]
    hero_image = CITIES[0]["heroImage"]
    hero_alt = hero_photo.get("alt") or "Shanghai skyline at dusk beside the Huangpu River"

    stats = (
        '<div class="stats">'
        f'<div class="stat"><b>{len(CITIES)}</b><span>cities covered</span></div>'
        f'<div class="stat"><b>{TOTAL_HOTELS}</b><span>hotels, hand-checked</span></div>'
        f'<div class="stat"><b>${MIN_USD}–${MAX_USD}</b><span>Jan–Mar weekday average</span></div>'
        f'<div class="stat"><b>{WALK10} of {TOTAL_HOTELS}</b><span>within a 10-min walk of a metro station, beach or landmark</span></div>'
        "</div>"
    )

    main = f"""
<section class="hero wrap">
  <div class="hero-copy">
    <p class="eyebrow">Asia · Updated December 2026</p>
    <h1>Where to stay in Asia without overpaying.</h1>
    <p class="lede">{CITY_COUNT_WORD} cities, {TOTAL_HOTELS} winter-checked hotels from ${MIN_USD} to ${MAX_USD} a night — ranked by neighbourhood, walk time to the metro (or beach and landmark) and the honest downsides nobody puts in the photos.</p>
    <div class="hero-cta">
      <a class="btn btn-primary" href="#cities">Explore the {CITY_COUNT_WORD.lower()} city guides</a>
      <a class="btn btn-ghost" href="#stays">Browse all {TOTAL_HOTELS} hotels</a>
    </div>
  </div>
  <figure class="hero-art-wrap">
    <div class="hero-art">
      <img src="{hero_image}" width="1200" height="900" alt="{e(hero_alt)}">
    </div>
    {photo_credit(hero_photo)}
  </figure>
</section>

<section class="wrap" aria-label="Key numbers">
  {stats}
</section>

<section class="section wrap" id="cities">
  <div class="section-head">
    <div>
      <p class="eyebrow">{CITY_COUNT_WORD} cities, one handbook</p>
      <h2>Pick a city — we did the math on {TOTAL_HOTELS} hotels</h2>
      <p>Each city guide compares neighbourhoods, ranks a short list of value hotels and prints the price samples behind the numbers. Start with a guide, then open the full review before you book.</p>
    </div>
    <a class="arrow-link" href="#stays">Jump to all {TOTAL_HOTELS} hotels →</a>
  </div>
  <div class="city-grid">
{city_cards}
  </div>
</section>

<section class="section wrap" id="stays">
  <div class="section-head">
    <div>
      <p class="eyebrow">The stays</p>
      <h2>{TOTAL_HOTELS} budget hotels in {CITY_COUNT_WORD.lower()} cities, ranked</h2>
      <p>Filter by city or area, or search for a hotel, neighbourhood or station. Every price is the January–March 2027 weekday average (taxes included), converted to USD at ₩{USD_KRW:,}.</p>
    </div>
  </div>

  <div class="filters" role="search" aria-label="Filter hotels">
    <label class="search-box">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/></svg>
      <span class="sr-only">Search hotels</span>
      <input type="search" id="hotel-search" placeholder="Search hotel, city, area or station…" autocomplete="off">
    </label>
    <div class="chips city-chips" id="city-chips" role="group" aria-label="Filter by city">
      {city_chips_html}
    </div>
    <div class="chips area-chips" id="area-chips" role="group" aria-label="Filter by area" hidden>
      {area_chips_html}
    </div>
    <label class="sort-box">
      <span class="sr-only">Sort hotels</span>
      <select id="hotel-sort">
        <option value="rank">Our ranking (city by city)</option>
        <option value="price">Lowest price</option>
        <option value="score">Highest guest score</option>
        <option value="walk">Shortest trip to transit</option>
      </select>
    </label>
  </div>

  <p class="result-count" id="result-count" aria-live="polite">Showing {TOTAL_HOTELS} of {TOTAL_HOTELS} stays</p>
  <div class="cards-grid" id="hotel-grid">
{cards}
  </div>
  <p class="empty-state" id="empty-state" hidden>No hotels match your search. Try another city or area, or clear the search box.</p>
</section>

<section class="section wrap" id="how">
  <div class="how-grid">
    <div>
      <p class="eyebrow">How we pick</p>
      <h2>Researched, not sponsored</h2>
      <p>We don't accept free stays, and no hotel pays to be on this list. Every pick is chosen because the numbers and the recent guest reviews hold up.</p>
      <p>If a hotel has a catch — windowless rooms, thin walls, a 16:00 check-in — we write it down before you book.</p>
    </div>
    <ol class="how-list">
      <li><b>Winter rates, sampled.</b> Weekday prices for January–March 2027, checked in December 2026 — taxes included, averaged per hotel. USD uses ₩{USD_KRW:,} per $1.</li>
      <li><b>Walk times to transit from map data.</b> Every hotel prints the metres and minutes to its nearest metro/MRT station — or, in cities without a subway (Jeju, Chiang Mai, Nha Trang), the nearest bus stop, beach or landmark plus the airport drive time.</li>
      <li><b>Guest reviews, read critically.</b> Scores come from Trip.com (December 2026); we summarise what guests praise and what they complain about.</li>
      <li><b>Honest downsides.</b> Each review ends with 1–2 lines on the catch, plus a booking checkpoint to check before you pay.</li>
    </ol>
  </div>
  {disclosure_box()}
</section>
"""

    website = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": SITE_NAME,
        "url": BASE_URL + "/",
        "description": SITE["description"],
        "publisher": ORG_LD,
    }
    itemlist = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": f"{TOTAL_HOTELS} budget hotels across Asia (2027)",
        "numberOfItems": TOTAL_HOTELS,
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": h["name"],
             "url": BASE_URL + h["url"]}
            for i, h in enumerate(HOTELS)
        ],
    }
    return page_shell(
        title=f"{SITE_NAME} — Budget Hotel Guides for {CITY_LIST_AMP} (2027)",
        desc=(
            f"Where to stay in Asia on a budget: {TOTAL_HOTELS} winter-checked hotels across {CITY_LIST_AMP} "
            f"from ${MIN_USD} to ${MAX_USD} a night — metro walk times, winter prices, honest downsides."
        ),
        canonical_path="/", root=root, main_html=main, current="home",
        jsonld_blocks=[website, itemlist],
    )


# --------------------------------------------------------------------------
# Pillar article (one per city)
# --------------------------------------------------------------------------

def fill_tokens(text: str, ctx: dict) -> str:
    for k, v in ctx.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def monthly_stats(hs: list[dict]) -> list[dict]:
    out = []
    for i, label in enumerate(["January", "February", "March"]):
        usds = [h["samples_usd"][i]["usd"] for h in hs]
        cheapes = min(hs, key=lambda h: h["samples_usd"][i]["usd"])
        pricies = max(hs, key=lambda h: h["samples_usd"][i]["usd"])
        out.append({
            "label": label, "date": hs[0]["samples"][i]["label"].replace("Wed, ", ""),
            "avg": round(sum(usds) / len(usds)), "cheapest": cheapes, "priciest": pricies,
            "cheap_usd": cheapes["samples_usd"][i]["usd"],
            "pricey_usd": pricies["samples_usd"][i]["usd"],
        })
    return out


def _transit_short(h: dict) -> str:
    m = h["metro"]
    walk = f'{e(m["walk"])} walk' if h["transit_kind"] == "metro" else e(m["walk"])
    return f'{e(m["station"])}<br><span style="color:var(--muted);font-size:.78rem">{e(m["distance"])} · {walk}</span>'


def build_pillar(city: dict) -> str:
    root = "../"
    hs = CITY_HOTELS[city["slug"]]
    p = city["pillar"]
    n = len(hs)
    months = monthly_stats(hs)
    jan, feb, mar = months
    ctx = {
        "min": money(min(h["usd"] for h in hs)),
        "max": money(max(h["usd"] for h in hs)),
        "fx": f"{USD_KRW:,}",
        "count": n,
        "jan": money(jan["avg"]),
        "feb": money(feb["avg"]),
        "mar": money(mar["avg"]),
    }

    def T(text: str) -> str:
        return md(fill_tokens(text, ctx))

    # Quick answers
    qa_cards = []
    for qa in p.get("quickAnswers", []):
        h = BY_SLUG[qa["slug"]]
        qa_cards.append(
            f'<a class="quick-card" href="{root}hotels/{h["slug"]}.html">'
            f'<span class="qlabel">{e(qa["label"])}</span>'
            f'<span class="qname">{e(h["short_name"])}</span>'
            f'<span class="qnote">{e(qa["note"])}</span>'
            f'<span class="qprice">{h["money"]} avg / night · score {h["score"]}</span></a>'
        )
    qa_html = "\n".join(qa_cards)

    # Quick facts (Jeju)
    qf_html = ""
    if p.get("quickFacts"):
        facts = "".join(
            f'<div class="fact"><span class="k">{e(f["k"])}</span><span class="v">{e(f["v"])}</span></div>'
            for f in p["quickFacts"]
        )
        qf_html = f'<section class="factbox" aria-label="{e(city["name"])} quick facts">{facts}</section>'

    # Highlights / why go (Busan)
    hl_html = ""
    if p.get("highlights") and p["highlights"].get("items"):
        items = "".join(f"<li>{T(x)}</li>" for x in p["highlights"]["items"])
        hl_html = f'<h3>{e(p["highlights"]["heading"])}</h3><ul>{items}</ul>'

    # Area table
    areas = p["areas"]
    rows = areas["rows"]
    area_rows = []
    if areas.get("columns") == "detailed":
        for r in rows:
            picks = "<br>".join(
                f'<a href="{root}hotels/{s}.html">{e(BY_SLUG[s]["short_name"])}</a> — {BY_SLUG[s]["money"]}'
                for s in r["picks"]
            )
            ko = f'<br><span style="color:var(--muted);font-size:.8rem" lang="ko">{e(r["ko"])}</span>' if r.get("ko") else ""
            area_rows.append(
                f'<tr id="area-{r["slug"]}"><td><b>{e(r["name"])}</b>{ko}</td>'
                f'<td>{e(r["best"])}</td><td>{e(r["metro"])}</td><td>{e(r["walk"])}</td>'
                f'<td class="hotel-cell">{picks}</td><td>{e(r["watch"])}</td></tr>'
            )
        area_table = (
            '<div class="table-wrap"><table>'
            "<thead><tr><th>Area</th><th>Best for</th><th>Metro</th><th>On foot from here</th>"
            "<th>Our picks</th><th>Watch out</th></tr></thead><tbody>"
            + "".join(area_rows) + "</tbody></table></div>"
        )
    else:
        for r in rows:
            picks = "<br>".join(
                f'<a href="{root}hotels/{s}.html">{e(BY_SLUG[s]["short_name"])}</a> — {BY_SLUG[s]["money"]}'
                for s in r["picks"]
            )
            ko = f'<br><span style="color:var(--muted);font-size:.8rem" lang="ko">{e(r["ko"])}</span>' if r.get("ko") else ""
            area_rows.append(
                f'<tr id="area-{r["slug"]}"><td><b>{e(r["name"])}</b>{ko}</td>'
                f'<td>{e(r["best"])}</td><td>{e(r["blurb"])}</td>'
                f'<td class="hotel-cell">{picks}</td></tr>'
            )
        area_table = (
            '<div class="table-wrap"><table>'
            "<thead><tr><th>Area</th><th>Best for</th><th>What's there</th><th>Our pick</th></tr></thead><tbody>"
            + "".join(area_rows) + "</tbody></table></div>"
        )
    area_pick_bullets = "".join(f"<li>{T(x)}</li>" for x in areas.get("pickBullets", []))

    # Overview table
    ov_rows = []
    for h in hs:
        ov_rows.append(
            f'<tr><td class="num">{h["rank"]}</td>'
            f'<td class="hotel-cell"><b><a href="{root}hotels/{h["slug"]}.html">{e(h["short_name"])}</a></b>'
            f'<span>{e(h["best_for"])}</span></td>'
            f'<td>{e(h["area_short"])}</td>'
            f'<td class="num"><b>{h["money"]}</b><br><span style="color:var(--muted);font-size:.78rem">{krw(h["price_krw"])}</span></td>'
            f'<td class="num">{"${} flat".format(h["best_usd"]) if h["best_usd"] == h["worst_usd"] else "${}–${}".format(h["best_usd"], h["worst_usd"])}</td>'
            f'<td>{_transit_short(h)}</td>'
            f'<td class="num">{h["score"]}</td></tr>'
        )
    overview = (
        '<div class="table-wrap"><table>'
        f'<thead><tr><th>#</th><th>Hotel</th><th>Area</th><th>Jan–Mar avg</th><th>Sampled range</th>'
        f'<th>{e(city["transitFactLabel"])}</th><th>Score</th></tr></thead><tbody>'
        + "".join(ov_rows) + "</tbody></table></div>"
    )

    # Pick list
    picks = []
    for h in hs:
        picks.append(
            f'<div class="pick"><div class="num" aria-hidden="true">{h["rank"]}</div>'
            f'<div><h3><a href="{root}hotels/{h["slug"]}.html">{e(h["name"])}</a></h3>'
            f'<p class="pmeta">{e(h["area_short"])} · {e(h["metro"]["station"])} ({e(h["metro"]["distance"])}, {e(h["metro"]["walk"])}) · score {h["score"]}</p>'
            f'<p class="pblurb">{e(h["pillar_blurb"])}</p></div>'
            f'<div class="pright"><span class="pprice">{h["money"]} <small>avg / night</small></span>'
            f'<a class="plink" href="{root}hotels/{h["slug"]}.html">Read review →</a>'
            f'<span class="pmicro"><a href="{e(h["agoda_url"])}" target="_blank" rel="sponsored nofollow noopener">Agoda</a> · '
            f'<a href="{e(h["trip_url"])}" target="_blank" rel="sponsored nofollow noopener">Trip.com</a></span></div></div>'
        )
    picks_html = "\n".join(picks)

    # Budget tiers
    tier_html = []
    for tier in p["budget"]["tiers"]:
        ths = [BY_SLUG[s] for s in tier["slugs"] if s in BY_SLUG]
        items = "".join(
            f'<li><a href="{root}hotels/{h["slug"]}.html">{e(h["short_name"])}</a><b>{h["money"]}</b></li>'
            for h in sorted(ths, key=lambda x: x["usd"])
        )
        tier_html.append(
            f'<div class="tier"><h3>{e(tier["title"])}</h3><p class="tier-sub">{e(tier["sub"])}</p><ul>{items}</ul>'
            f'<p class="note" style="margin:12px 0 0;font-size:.84rem;color:var(--muted);line-height:1.55">{e(tier["note"])}</p></div>'
        )
    tier_grid = '<div class="tier-grid">' + "".join(tier_html) + "</div>"

    # Monthly table
    month_rows = "".join(
        f'<tr><td>{m["label"]} <span style="color:var(--muted)">({m["date"]})</span></td>'
        f'<td class="num"><b>{money(m["avg"])}</b></td>'
        f'<td><a href="{root}hotels/{m["cheapest"]["slug"]}.html">{e(m["cheapest"]["short_name"])}</a> — {money(m["cheap_usd"])}</td>'
        f'<td><a href="{root}hotels/{m["priciest"]["slug"]}.html">{e(m["priciest"]["short_name"])}</a> — {money(m["pricey_usd"])}</td></tr>'
        for m in months
    )
    month_table = (
        '<div class="table-wrap compact"><table>'
        f'<thead><tr><th>Sampled weekday</th><th>Average of the {n} picks</th><th>Cheapest pick</th><th>Priciest pick</th></tr></thead>'
        f"<tbody>{month_rows}</tbody></table></div>"
    )

    # Booking tips, getting around, when to go
    booking_tips_html = ""
    if p["prices"].get("bookingTips"):
        tips = "".join(f"<li>{T(x)}</li>" for x in p["prices"]["bookingTips"])
        booking_tips_html = f'<h3>{e(p["prices"]["bookingTipsHeading"])}</h3><ul>{tips}</ul>'

    getting_around_html = ""
    if p.get("gettingAround"):
        ga = p["gettingAround"]
        lst = ""
        if ga.get("list"):
            lst = "<ul>" + "".join(f"<li>{T(x)}</li>" for x in ga["list"]) + "</ul>"
        intro = f"<p>{T(ga['text'])}</p>" if ga.get("text") else ""
        getting_around_html = (
            f'<h2 id="getting-around">{e(ga["heading"])}</h2>{intro}{lst}'
        )

    when_to_go_html = ""
    if p.get("whenToGo"):
        wt = p["whenToGo"]
        when_to_go_html = f'<h3>{e(wt["heading"])}</h3><p>{T(wt["text"])}</p>'

    # How we picked
    hp = p["howPicked"]
    hp_items = "".join(
        f"<li><strong>{e(it['b'])}</strong> {T(it['t'])}</li>" for it in hp["items"]
    )
    how_picked_html = (
        f'<h2 id="how-we-picked">{e(hp["heading"])}</h2>'
        f'<p>{T(hp["intro"])}</p><ol>{hp_items}</ol><p>{T(hp["outro"])}</p>'
    )

    faqs = p["faqs"]
    faq_block = faq_html(faqs)

    # TOC
    toc = [
        ("#quick-answers", "Quick answers"),
        ("#areas", f"Best areas to stay in {city['name']}"),
        ("#picks", f"The {n} picks at a glance"),
        ("#by-budget", "Where to stay by budget"),
        ("#prices", "Winter prices & when to go"),
    ]
    if getting_around_html:
        toc.append(("#getting-around", "Getting around"))
    toc.append(("#how-we-picked", "How we picked"))
    toc.append(("#faq", "FAQ"))
    toc_html = "".join(f'<li><a href="{href}">{e(label)}</a></li>' for href, label in toc)

    # Other city guides
    others = [c for c in CITIES if c["slug"] != city["slug"]]
    other_cards = ""
    for oc in others:
        ohs = CITY_HOTELS[oc["slug"]]
        other_cards += (
            f'<a class="mini-card" href="../pillars/{oc["pillarSlug"]}.html">'
            f'<span class="m-area">{e(oc["country"])}</span>'
            f'<span class="m-name">Where to stay in {e(oc["name"])}</span>'
            f'<span class="m-price">{len(ohs)} hotels · from ${min(h["usd"] for h in ohs)}</span>'
            f'<span class="m-more">Read the guide →</span></a>'
        )

    hero = (
        f'<figure class="hero-figure"><img src="../{city["heroImage"]}" width="1200" height="900" '
        f'alt="{e(city["heroPhoto"].get("alt", city["name"]))}">{photo_credit(city["heroPhoto"])}</figure>'
    )

    lead_html = "".join(f'<p class="{"lead-para" if i == 0 else ""}">{T(x)}</p>' for i, x in enumerate(p.get("lead", [])))

    read_text = " ".join(
        [p.get("dek", "")]
        + p.get("lead", [])
        + [qa.get("note", "") for qa in p.get("quickAnswers", [])]
        + [r.get("blurb", "") + " " + r.get("best", "") for r in rows]
        + [h["pillar_blurb"] for h in hs]
        + [f["q"] + " " + f["a"] for f in faqs]
    )
    read_min = max(4, round(len(read_text.split()) / 200))

    main = f"""
<header class="article-head">
  <nav class="breadcrumb" aria-label="Breadcrumb">
    <a href="../index.html">Home</a><span class="sep" aria-hidden="true">›</span>
    <span aria-current="page">{e(city["name"])} guide</span>
  </nav>
  <p class="kicker">{e(p["kicker"])}</p>
  <h1>{e(p["h1"])}</h1>
  <p class="article-dek">{e(p["dek"])}</p>
  <p class="article-meta">
    <span>By <b>{e(SITE["author"])}</b></span>
    <span>Updated <b>{UPDATED_LONG}</b></span>
    <span>{read_min} min read</span>
    <span><b>{n}</b> hotels compared</span>
  </p>
  {disclosure_box()}
</header>

<div class="wrap wrap-article">
  {hero}

  <nav class="toc" aria-label="On this page">
    <strong>On this page</strong>
    <ol>{toc_html}</ol>
  </nav>

  <div class="prose">
    {lead_html}
    {qf_html}

    <h2 id="quick-answers">Quick answers</h2>
    <div class="quick-grid">
{qa_html}
    </div>

    <h2 id="areas">{e(areas["heading"])}</h2>
    <p>{T(areas["intro"])}</p>
    {hl_html}
    {area_table}
    <p class="note">{T(areas["note"])}</p>

    <h3>{e(areas["pickHeading"])}</h3>
    <ul>
      {area_pick_bullets}
    </ul>

    <h2 id="picks">{e(p["picks"]["heading"])}</h2>
    <p>{T(p["picks"]["intro"])}</p>
    {overview}
    <p class="note">{T(p["picks"]["note"])}</p>

    <h3>{e(p["picks"]["detailHeading"])}</h3>
    <div class="pick-list">
{picks_html}
    </div>

    <h2 id="by-budget">{e(p["budget"]["heading"])}</h2>
    {tier_grid}

    <h2 id="prices">{e(p["prices"]["heading"])}</h2>
    <p>{T(p["prices"]["intro"])}</p>
    {month_table}
    {when_to_go_html}
    {booking_tips_html}

    {getting_around_html}

    {how_picked_html}

    <h2 id="faq">{e(p["faqHeading"])}</h2>
    {faq_block}

    {disclosure_box()}
  </div>

  <section class="related" aria-label="More city guides">
    <h2>More budget guides in Asia</h2>
    <div class="related-grid">{other_cards}</div>
  </section>
</div>
"""

    article = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": p["h1"],
        "description": p["metaDescription"],
        "datePublished": UPDATED,
        "dateModified": UPDATED,
        "author": ORG_LD,
        "publisher": ORG_LD,
        "image": BASE_URL + "/" + city["heroImage"],
        "mainEntityOfPage": BASE_URL + city["pillarPath"],
        "inLanguage": "en",
    }
    crumbs = breadcrumb_ld([("Home", "/"), (f"{city['name']} hotel guide", city["pillarPath"])])
    itemlist = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": f"{n} budget hotels in {city['name']} (2027)",
        "itemListElement": [
            {"@type": "ListItem", "position": h["rank"], "name": h["name"], "url": BASE_URL + h["url"]}
            for h in hs
        ],
    }

    return page_shell(
        title=p["title"],
        desc=p["metaDescription"],
        canonical_path=city["pillarPath"], root=root, main_html=main, current="guides",
        jsonld_blocks=[article, crumbs, faq_ld(faqs), itemlist],
        og_type="article", og_image=city["heroImage"],
    )


# --------------------------------------------------------------------------
# Hotel review pages
# --------------------------------------------------------------------------


def build_hotel(h: dict) -> str:
    root = "../"
    city = city_of(h)
    hs = CITY_HOTELS[city["slug"]]
    img = image_for(h, root)
    cover_info = h.get("cover") or {}
    if img.endswith(".svg"):
        hero_alt = f"{h['short_name']} — cover illustration"
        hero_credit = ""
    elif cover_info.get("actual_hotel_photo"):
        hero_alt = cover_info.get("alt") or f"{h['short_name']} — hotel photo"
        hero_credit = photo_credit(cover_info)
    elif cover_info.get("alt"):
        hero_alt = f"Illustrative stock photo — {cover_info['alt']} (not {h['short_name']})"
        hero_credit = photo_credit(cover_info)
    else:
        hero_alt = f"{h['short_name']} — hotel photo"
        hero_credit = ""
    photos = extra_photos(h, root)
    gallery = ""
    if photos:
        figs = "".join(
            f'<figure><img src="{p}" alt="{e(h["short_name"])} photo {i + 2}" loading="lazy" width="1200" height="900"></figure>'
            for i, p in enumerate(photos)
        )
        gallery = f'<div class="hero-gallery">{figs}</div>'

    nearby_rows = "".join(
        f'<tr><td>{e(n["name"])}</td><td class="num">{e(n["dist"])}</td></tr>' for n in h["nearby"]
    )

    # Price sample table (currency column order depends on the city's source currency)
    if city.get("currency") == "USD":
        sample_head = '<tr><th>Check-in date</th><th class="num">USD / night</th><th class="num">KRW (approx.)</th></tr>'
        sample_rows = "".join(
            f'<tr><td>{e(s["label"])}, 2027</td><td class="num"><b>{money(s["usd"])}</b></td><td class="num">{krw(s["krw"])}</td></tr>'
            for s in h["samples_usd"]
        )
        price_line = (
            f"The January–March weekday average is <strong>{h['money']} a night</strong> "
            f"({krw(h['price_krw'])}, taxes and service fees included). Here are the three weekday samples behind that number:"
        )
    else:
        sample_head = '<tr><th>Check-in date</th><th class="num">KRW / night</th><th class="num">USD (approx.)</th></tr>'
        sample_rows = "".join(
            f'<tr><td>{e(s["label"])}, 2027</td><td class="num">{krw(s["krw"])}</td><td class="num"><b>{money(s["usd"])}</b></td></tr>'
            for s in h["samples_usd"]
        )
        price_line = (
            f"The January–March weekday average is <strong>{h['money']} a night</strong> "
            f"({krw(h['price_krw'])}, taxes included). Here are the three weekday samples behind that number, converted at ₩{USD_KRW:,} per US dollar (December 25, 2026):"
        )

    highlights = "".join(f"<li>{e(x)}</li>" for x in h["highlights"])
    downsides = "".join(f"<li>{e(x)}</li>" for x in h["downsides"])
    who_for = "".join(f"<li>{e(x)}</li>" for x in h["who_for"])
    who_not = "".join(f"<li>{e(x)}</li>" for x in h["who_not"])
    rooms_html = "".join(f"<p>{e(p)}</p>" for p in h["rooms"])
    faq_block = faq_html(h["faq"])

    # related: same city, rank neighbours
    idx = hs.index(h)
    rel = []
    for off in (1, 2, 3, -1, -2, -3):
        cand = hs[(idx + off) % len(hs)]
        if cand is not h and cand not in rel:
            rel.append(cand)
        if len(rel) == 3:
            break
    related = "".join(
        f'<a class="mini-card" href="{root}hotels/{r["slug"]}.html">'
        f'<span class="m-area">{e(r["area_short"])}</span>'
        f'<span class="m-name">{e(r["short_name"])}</span>'
        f'<span class="m-price">{r["money"]} avg / night · score {r["score"]}</span>'
        f'<span class="m-more">Read review →</span></a>'
        for r in rel
    )

    m = h["metro"]
    transit_line = f'{e(m["station"])} ({e(m["lines"])})'
    if h["transit_kind"] == "bus":
        airport = city.get("airportName", "Jeju International Airport")
        location_para = (
            f"The nearest bus stop is <strong>{e(m['station'])}</strong> ({e(m['lines'])}); "
            f"{e(airport)} is {e(str(m['distance']).split(' to ')[0])} away — {e(m['walk'])}. "
            f"The hotel sits in <strong>{e(h['area'])}</strong> at {h['coords'][0]:.4f}, {h['coords'][1]:.4f}."
        )
        location_heading = "Location: what's nearby"
    elif h["transit_kind"] == "landmark":
        # Cities without a metro (Chiang Mai, Nha Trang): the city-level note
        # explains the nearest landmark / beach and the airport distance.
        location_para = (
            f"{e(m.get('note') or '')} The hotel sits in <strong>{e(h['area'])}</strong> at "
            f"{h['coords'][0]:.4f}, {h['coords'][1]:.4f}."
        )
        location_heading = "Location: what's nearby"
    else:
        location_para = (
            f"<strong>{e(m['station'])} ({e(m['lines'])})</strong> is about {e(m['distance'])} from the door — "
            f"roughly {e(m['walk'])} on foot. The hotel sits in <strong>{e(h['area'])}</strong> at "
            f"{h['coords'][0]:.4f}, {h['coords'][1]:.4f}."
        )
        location_heading = "Location: what's within walking distance"

    best_months = sorted(h["samples_usd"], key=lambda s: s["usd"])
    cheap, pricey = best_months[0], best_months[-1]
    price_note = (
        f"Cheapest sampled weekday: {e(cheap['label'])} at {money(cheap['usd'])} ({krw(cheap['krw'])}). "
        f"Priciest: {e(pricey['label'])} at {money(pricey['usd'])} ({krw(pricey['krw'])})."
    )
    read_min = max(3, round(len(" ".join(h["rooms"] + h["highlights"] + [h["verdict"], h["best_for"]]).split()) / 200))

    b1 = book_buttons(h, root)
    cta_block = (
        '<div class="book-cta">'
        '<p class="cta-copy"><strong>Compare today\'s price.</strong> Agoda and Trip.com pull from different room pools, '
        'so the cheaper site changes by date. Open both in two tabs and book the lower one.</p>'
        f"{b1}</div>"
    )

    local_html = ""
    if h.get("address_local"):
        lang = city.get("addressLang") or "ko"
        local_html = f'<small lang="{lang}">{e(h["address_local"])}</small>'

    main = f"""
<header class="article-head">
  <nav class="breadcrumb" aria-label="Breadcrumb">
    <a href="../index.html">Home</a><span class="sep" aria-hidden="true">›</span>
    <a href="../pillars/{city["pillarSlug"]}.html">{e(city["name"])} guide</a><span class="sep" aria-hidden="true">›</span>
    <span aria-current="page">{e(h["short_name"])}</span>
  </nav>
  <p class="kicker">{e(h["kicker"])}</p>
  <h1>{e(h["h1"])}</h1>
  <p class="article-dek">{e(h["dek"])}</p>
  <p class="article-meta">
    <span>By <b>{e(SITE["author"])}</b></span>
    <span>Updated <b>{UPDATED_LONG}</b></span>
    <span>{read_min} min read</span>
    <span>Rank <b>#{h["rank"]} of {len(hs)}</b> in {e(city["name"])}</span>
  </p>
  {disclosure_box()}
</header>

<div class="wrap wrap-article">
  <figure class="hero-figure">
    <img src="{img}" width="1200" height="675" alt="{e(hero_alt)}">
    {hero_credit}
  </figure>
  {gallery}

  <section class="factbox" aria-label="Key facts">
    <div class="fact"><span class="k">Best for</span><span class="v">{e(h["best_for"])}</span></div>
    <div class="fact"><span class="k">Jan–Mar weekday average</span><span class="v">{h["money"]} / night<small>{krw(h["price_krw"])} · taxes included</small></span></div>
    <div class="fact"><span class="k">{e(city["transitFactLabel"])}</span><span class="v">{transit_line}<small>{e(m["distance"])} · {e(m["walk"])}</small></span></div>
    <div class="fact"><span class="k">Check-in / check-out</span><span class="v">{e(h["checkin"])} / {e(h["checkout"])}<small>Local time — {e(city["timezoneLabel"])}</small></span></div>
    <div class="fact"><span class="k">{e(city.get("addressLabel", "Address"))}</span><span class="v">{e(h["address"])}{local_html}</span></div>
    <div class="fact"><span class="k">Guest score</span><span class="v">{h["score"]} / 10<small>{h["reviews"]:,} Trip.com reviews · Dec 2026</small></span></div>
  </section>

  {cta_block}

  <div class="prose">
    <h2 id="why">Why stay at {e(h["short_name"])}</h2>
    <p class="lead-para">{e(h["verdict"])}</p>
    <ul class="check-list">{highlights}</ul>

    <h2 id="rooms">The rooms &amp; the building</h2>
    {rooms_html}

    <h2 id="location">{location_heading}</h2>
    <p>{location_para}</p>
    <div class="table-wrap compact"><table>
      <thead><tr><th>Place</th><th class="num">Distance (walk)</th></tr></thead>
      <tbody>{nearby_rows}</tbody>
    </table></div>
    <p><a href="https://www.google.com/maps/search/?api=1&amp;query={h["coords"][0]},{h["coords"][1]}" target="_blank" rel="noopener">Open this address in Google Maps →</a></p>

    <h2 id="downsides">Honest downsides &amp; booking checkpoints</h2>
    <div class="callout callout-warn">
      <h3>Before you pay, check this</h3>
      <ul class="warn-list">{downsides}</ul>
    </div>

    <h2 id="price">What it costs: January–March 2027</h2>
    <p>{price_line}</p>
    <div class="table-wrap compact"><table>
      <thead>{sample_head}</thead>
      <tbody>{sample_rows}</tbody>
    </table></div>
    <p class="note">{e(price_note)} Prices change by date and room type — treat these as a planning range, not a quote.</p>
    {cta_block}

    <h2 id="who">Who it's for (and who should skip it)</h2>
    <div class="for-grid">
      <div class="panel panel-yes"><h3>Good fit if you…</h3><ul>{who_for}</ul></div>
      <div class="panel panel-no"><h3>Skip it if you…</h3><ul>{who_not}</ul></div>
    </div>

    <h2 id="faq">FAQ</h2>
    {faq_block}

    {disclosure_box()}
  </div>

  <section class="related" aria-label="Related hotels">
    <h2>More budget stays in {e(city["name"])}</h2>
    <div class="related-grid">{related}</div>
    <p style="margin-top:14px"><a class="arrow-link" href="../pillars/{city["pillarSlug"]}.html">Read the full {e(city["name"])} guide →</a></p>
  </section>
</div>
"""

    image_ld = BASE_URL + "/" + image_for(h, "").lstrip("/")
    article = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": h["h1"],
        "description": h["meta_description"],
        "datePublished": UPDATED,
        "dateModified": UPDATED,
        "author": ORG_LD,
        "publisher": ORG_LD,
        "image": image_ld,
        "mainEntityOfPage": BASE_URL + h["url"],
        "inLanguage": "en",
        "about": {
            "@type": "Hotel",
            "name": h["name"],
            "address": {
                "@type": "PostalAddress",
                "streetAddress": h["address"],
                "addressLocality": city["name"],
                "addressCountry": city["countryCode"],
            },
            "geo": {"@type": "GeoCoordinates", "latitude": h["coords"][0], "longitude": h["coords"][1]},
        },
    }
    crumbs = breadcrumb_ld([
        ("Home", "/"),
        (f"{city['name']} hotel guide", city["pillarPath"]),
        (h["short_name"], h["url"]),
    ])
    return page_shell(
        title=h["page_title"],
        desc=h["meta_description"],
        canonical_path=h["url"], root=root, main_html=main, current="hotels",
        jsonld_blocks=[article, crumbs, faq_ld(h["faq"])],
        og_type="article", og_image=image_for(h, ""),
    )


# --------------------------------------------------------------------------
# About / 404
# --------------------------------------------------------------------------

CITY_NAMES = [c["name"] for c in CITIES]
_CITY_WORDS = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six",
               7: "Seven", 8: "Eight", 9: "Nine", 10: "Ten", 11: "Eleven", 12: "Twelve"}
CITY_COUNT_WORD = _CITY_WORDS.get(len(CITY_NAMES), str(len(CITY_NAMES)))
CITY_LIST_AND = (
    ", ".join(CITY_NAMES[:-1]) + " and " + CITY_NAMES[-1] if len(CITY_NAMES) > 1 else CITY_NAMES[0]
)
CITY_LIST_AMP = (
    ", ".join(CITY_NAMES[:-1]) + " & " + CITY_NAMES[-1] if len(CITY_NAMES) > 1 else CITY_NAMES[0]
)


def build_about() -> str:
    root = ""
    contact = SITE.get("contactEmail") or ""
    contact_html = (
        f'<p>Questions, corrections or partnership notes: <a href="mailto:{e(contact)}">{e(contact)}</a></p>'
        if contact else ""
    )
    city_list = ", ".join(CITY_NAMES[:-1]) + f" and {CITY_NAMES[-1]}" if len(CITY_NAMES) > 1 else CITY_NAMES[0]
    main = f"""
<header class="article-head">
  <nav class="breadcrumb" aria-label="Breadcrumb">
    <a href="index.html">Home</a><span class="sep" aria-hidden="true">›</span>
    <span aria-current="page">About</span>
  </nav>
  <p class="kicker">About {e(SITE_NAME)}</p>
  <h1>Honest hotel guides that do the math</h1>
  <p class="article-dek">{e(SITE["description"])}</p>
</header>

<div class="wrap wrap-article">
  <div class="about-body prose">
    <h2>What this site is</h2>
    <p>{e(SITE_NAME)} is a small, independent travel blog covering {len(CITIES)} cities — {e(city_list)}. Each city gets one pillar guide: a comparison of neighbourhoods, plus detailed reviews of a short list of value hotels ({TOTAL_HOTELS} hotels in total). Every review shows the winter weekday price, the real distance to the nearest metro station (or the nearest bus stop, beach or landmark in cities without a metro), check-in and check-out times, guest scores — and the downsides.</p>

    <h2>How we research</h2>
    <ul>
      <li><strong>Prices:</strong> weekday nightly rates sampled for three January–March 2027 dates (usually January 13, February 10 and March 10; the nearest Wednesday in the same month where a date was unavailable), taxes included, then averaged. USD figures are rounded conversions of the local-currency price at ₩{USD_KRW:,} per dollar; Singapore, Nha Trang and the USD-priced samples were read in USD on Trip.com.</li>
      <li><strong>Distances:</strong> walking distances and times from the hotel listing data (checked December 2026). In Jeju, Chiang Mai and Nha Trang, where there is no subway, we print the nearest bus stop, beach or landmark plus the airport drive time and distance instead.</li>
      <li><strong>Guest scores:</strong> taken from Trip.com listings (December 2026) and quoted with review counts.</li>
      <li><strong>Downsides:</strong> summarised from recent guest reviews and listing details. When something is a common complaint, we say so.</li>
    </ul>
    <p>We do not accept free stays or payment for placement. If we ever take sponsored content, it will be labelled clearly at the top of the page.</p>

    <h2 id="photos">Photos</h2>
    <p><strong>Hotel photos</strong> on every review page and card are real photos of that property, taken from the hotel's own Trip.com listing gallery (hotel-supplied promotional photos). They are credited under each image to the hotel / Trip.com listing gallery, with a link to the listing. They are not free stock photos and are used here to illustrate the hotel being reviewed.</p>
    <p><strong>City hero photos</strong> (the home hero and each city guide's top image) are illustrative stock photos from Pexels, used under the <a href="https://www.pexels.com/license/" target="_blank" rel="noopener">Pexels License</a>, which allows free commercial use. Each is credited under the image with its photographer's name. A hero photo shows the city or a landmark — it is not a photo of any specific hotel.</p>

    <h2 id="disclosure">Affiliate disclosure</h2>
    <p>{e(DISCLOSURE)}</p>
    <p>Booking links on this site go to Agoda and Trip.com. When you book through them, those companies pay us a commission. You pay the same price you would pay by going to their sites directly. Commissions never change which hotels we include or what we write about them.</p>

    <h2 id="privacy">Privacy</h2>
    <p>We keep this simple. This website uses Google Analytics 4 (Google LLC) to count page views and see which guides readers find useful. The tag sets first-party cookies in your browser and sends usage data to Google — the pages you view, approximate location (from IP address), device and browser type, and the site you arrived from. We do not send names, email addresses or other details that identify you directly, and we do not use this data for advertising. You can block the tag with a browser content blocker or Google's opt-out browser add-on. Your light/dark theme preference is stored only in your own browser (local storage) and is never sent to us. When you click a booking link, you leave this site and the partner's own privacy policy and cookies apply.</p>
    {contact_html}
  </div>
</div>
"""
    about_ld = {
        "@context": "https://schema.org",
        "@type": "AboutPage",
        "name": f"About {SITE_NAME}",
        "url": BASE_URL + "/about.html",
        "publisher": ORG_LD,
    }
    return page_shell(
        title=f"About & affiliate disclosure — {SITE_NAME}",
        desc=f"How {SITE_NAME} researches hotels in {CITY_LIST_AND}: sampled winter rates, real transit walk times, guest scores, photos and honest downsides. Affiliate disclosure and privacy.",
        canonical_path="/about.html", root=root, main_html=main, current="about",
        jsonld_blocks=[about_ld],
    )


def build_404() -> str:
    root = ""
    main = """
<div class="center-page">
  <p class="eyebrow">404</p>
  <h1>That page took a wrong turn.</h1>
  <p>The link is broken or the page has moved. Pick a city guide from the home page instead.</p>
  <p><a class="btn btn-primary" href="index.html">Back to the home page</a></p>
</div>
"""
    html_ = page_shell(
        title="Page not found — Asia Budget Stays",
        desc="The page you were looking for could not be found.",
        canonical_path="/404.html", root=root, main_html=main, current="",
    )
    return html_.replace('<meta name="robots" content="index, follow, max-image-preview:large">',
                         '<meta name="robots" content="noindex, follow">')


# --------------------------------------------------------------------------
# SVG artwork (fallback only — every hotel has a real cover photo now)
# --------------------------------------------------------------------------

PALETTES = {
    1: ("#6f1d1b", "#d35400", "#3b0f0e"),
    2: ("#1f2b4d", "#3f6fb5", "#101a33"),
    3: ("#16323f", "#2f7f9d", "#0a1c26"),
    4: ("#1e3f38", "#2a8c7f", "#0d2420"),
    5: ("#3a1d4f", "#a4528a", "#23102f"),
    6: ("#4d2a17", "#dd8a3c", "#2c160b"),
    7: ("#2c451d", "#7aa64e", "#16260c"),
    8: ("#0d3450", "#2c7fb8", "#061b2b"),
    9: ("#493817", "#b58b3e", "#2a1f0b"),
    10: ("#1c2566", "#5b6ee0", "#0d1238"),
}


def _wrap_text(text: str, width: int = 24) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if len(trial) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _skyline(seed: int, W: int, H: int, top_min: int, top_max: int) -> str:
    rnd = random.Random(seed)
    x, rects = -10, []
    while x < W + 10:
        w = rnd.randint(42, 104)
        h = rnd.randint(top_min, top_max)
        rects.append(f'<rect x="{x}" y="{H - h}" width="{w}" height="{h}"/>')
        for _ in range(rnd.randint(0, 3)):
            wx = x + rnd.randint(6, max(7, w - 16))
            wy = H - h + rnd.randint(10, max(12, h - 22))
            rects.append(f'<rect x="{wx}" y="{wy}" width="7" height="9" opacity="0.35"/>')
        x += w + rnd.randint(2, 16)
    return "".join(rects)


def _pearl_tower(x: int, base_y: int, height: int, fill: str) -> str:
    top = base_y - height
    return (
        f'<g fill="{fill}">'
        f'<rect x="{x - 4}" y="{top}" width="8" height="{height}"/>'
        f'<circle cx="{x}" cy="{base_y - height * 0.78:.0f}" r="{int(height * 0.07) + 5}"/>'
        f'<circle cx="{x}" cy="{base_y - height * 0.48:.0f}" r="{int(height * 0.11) + 8}"/>'
        f'<circle cx="{x}" cy="{base_y - height * 0.18:.0f}" r="{int(height * 0.08) + 6}"/>'
        f'<path d="M{x - 18} {base_y} L{x - 5} {base_y - height * 0.30:.0f} L{x + 5} {base_y - height * 0.30:.0f} L{x + 18} {base_y} Z"/>'
        "</g>"
    )


def cover_svg(h: dict) -> str:
    W, H = 1200, 675
    c1, c2, dark = PALETTES.get(h["rank"], PALETTES[2])
    rnd = random.Random(h["rank"] * 7919 + h["order_index"] * 37)
    sx, sy, sr = 945 + rnd.randint(-60, 30), 190 + rnd.randint(-25, 25), 118
    horizon = 520
    skyline = _skyline(h["rank"] * 131 + 7 + h["order_index"], W, horizon + 160, 90, 300)
    tower_x = 250 + rnd.randint(-60, 420)
    name_lines = _wrap_text(h["short_name"], 24)
    if len(name_lines) > 2:
        name_lines = [name_lines[0], " ".join(name_lines[1:])]
    size = 46 if len(name_lines) == 1 else 42
    y0 = 562 if len(name_lines) == 1 else 540
    name_svg = "".join(
        f'<text x="64" y="{y0 + i * (size + 8)}" font-family="Georgia, \'Times New Roman\', serif" '
        f'font-size="{size}" font-weight="700" fill="#ffffff">{html.escape(line)}</text>'
        for i, line in enumerate(name_lines)
    )
    sub_y = y0 + (len(name_lines) - 1) * (size + 8) + 42
    area_line = f"{h['city_name']} · {h['area_short']} · Jan–Mar avg"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{html.escape(h['short_name'])} cover illustration">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{c1}"/>
      <stop offset="0.62" stop-color="{c2}"/>
      <stop offset="1" stop-color="{c2}"/>
    </linearGradient>
    <linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#000000" stop-opacity="0"/>
      <stop offset="0.55" stop-color="#000000" stop-opacity="0.42"/>
      <stop offset="1" stop-color="#000000" stop-opacity="0.72"/>
    </linearGradient>
    <radialGradient id="glow" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#ffe2a8" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#ffe2a8" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="{W}" height="{H}" fill="url(#sky)"/>
  <circle cx="{sx}" cy="{sy}" r="{sr + 110}" fill="url(#glow)"/>
  <circle cx="{sx}" cy="{sy}" r="{sr}" fill="#ffe2a8" opacity="0.9"/>
  <g opacity="0.28" fill="{dark}">{_skyline(h['rank'] * 61 + 3, W, horizon + 40, 40, 190)}</g>
  <g opacity="0.92" fill="{dark}">{skyline}</g>
  {_pearl_tower(tower_x, horizon + 40, 420, dark)}
  <rect y="0" width="{W}" height="{H}" fill="url(#fade)"/>
  <text x="64" y="84" font-family="system-ui, -apple-system, 'Segoe UI', Arial, sans-serif" font-size="22" font-weight="700" letter-spacing="3" fill="#ffffff" opacity="0.9">{html.escape(h['area_short'].upper())}</text>
  <text x="1136" y="84" text-anchor="end" font-family="system-ui, -apple-system, 'Segoe UI', Arial, sans-serif" font-size="22" font-weight="700" letter-spacing="3" fill="#ffffff" opacity="0.9">NO. {h['rank']:02d} / {len(CITY_HOTELS[h['city']]):02d}</text>
  {name_svg}
  <text x="64" y="{sub_y}" font-family="system-ui, -apple-system, 'Segoe UI', Arial, sans-serif" font-size="22" fill="#ffffff" opacity="0.82">{html.escape(area_line)}</text>
  <text x="1136" y="586" text-anchor="end" font-family="Georgia, 'Times New Roman', serif" font-size="86" font-weight="700" fill="#ffffff">{h['money']}</text>
  <text x="1136" y="628" text-anchor="end" font-family="system-ui, -apple-system, 'Segoe UI', Arial, sans-serif" font-size="21" fill="#ffffff" opacity="0.82">avg / night · {krw(h['price_krw'])}</text>
</svg>
"""


def hero_svg() -> str:
    W, H = 1200, 900
    horizon = 640
    far = _skyline(11, W, horizon, 120, 330)
    near = _skyline(29, W, horizon, 70, 250)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Illustration of the Shanghai skyline at dusk beside the Huangpu River">
  <defs>
    <linearGradient id="hsky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#141f47"/>
      <stop offset="0.42" stop-color="#3d3a79"/>
      <stop offset="0.66" stop-color="#b65f62"/>
      <stop offset="0.8" stop-color="#f2b26b"/>
      <stop offset="1" stop-color="#f2b26b"/>
    </linearGradient>
    <linearGradient id="hwater" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#2a2f5c"/>
      <stop offset="1" stop-color="#0d1226"/>
    </linearGradient>
    <radialGradient id="hglow" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#ffe2a8" stop-opacity="0.7"/>
      <stop offset="1" stop-color="#ffe2a8" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="{W}" height="{horizon + 60}" fill="url(#hsky)"/>
  <circle cx="890" cy="520" r="260" fill="url(#hglow)"/>
  <circle cx="890" cy="520" r="92" fill="#ffe2a8" opacity="0.95"/>
  <g fill="#1a2348" opacity="0.55">{far}</g>
  <g fill="#0b1024" opacity="0.95">{near}</g>
  {_pearl_tower(330, horizon, 470, "#0b1024")}
  {_pearl_tower(700, horizon, 330, "#0b1024")}
  <rect y="{horizon}" width="{W}" height="{H - horizon}" fill="url(#hwater)"/>
</svg>
"""


FAVICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="14" fill="#c2401f"/>
  <circle cx="45" cy="20" r="8" fill="#ffe3c2"/>
  <path d="M10 50h44v5H10z" fill="#fff"/>
  <path d="M13 49V36h8v13zM24 49V27h9v22zM36 49V32h8v17zM47 49V40h6v9z" fill="#fff"/>
</svg>
"""

LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" rx="112" fill="#c2401f"/>
  <circle cx="360" cy="160" r="64" fill="#ffe3c2"/>
  <path d="M80 400h352v40H80z" fill="#fff"/>
  <path d="M104 392V288h64v104zM200 392V216h72v176zM296 392V256h64v136zM384 392V320h48v72z" fill="#fff"/>
</svg>
"""


# --------------------------------------------------------------------------
# Pinterest files
# --------------------------------------------------------------------------

PILLAR_PINS = {
    "shanghai": {
        "id": "pillar-shanghai-where-to-stay",
        "type": "pillar",
        "title": "Where to Stay in Shanghai on a Budget (2027): 10 Best Hotels Under $150",
        "description": "Planning a budget trip to Shanghai? Compare 9 neighborhoods — Yuyuan Garden, Nanjing Road, People's Square, Xintiandi, Lujiazui, North Bund, Disneyland and more — plus 10 researched hotels from $50 to $116 a night. Real metro walk times, check-in times, honest downsides and Jan–Mar 2027 weekday prices. Save this Shanghai hotel guide before you book!",
        "board": "Shanghai Travel Guide – Budget Hotels",
        "angle": "Full city guide (pillar)",
        "keywords": ["where to stay in shanghai", "shanghai on a budget", "shanghai hotels 2027",
                     "shanghai neighborhoods", "shanghai travel guide", "budget hotels shanghai"],
    },
    "seoul": {
        "id": "pillar-seoul-where-to-stay",
        "type": "pillar",
        "title": "Where to Stay in Seoul on a Budget (2027): 8 Best Hotels From $115",
        "description": "Planning a budget trip to Seoul? Compare 8 districts — Myeongdong, Insadong, Hongdae, Gangnam, Seoul Station, Itaewon and more — plus 8 researched hotels from $115 to $140 a night. Subway walk times, check-in times, honest downsides and Jan–Mar 2027 weekday prices. Save this Seoul hotel guide before you book! #SeoulTravel #SeoulHotels #SeoulBudget",
        "board": "Seoul Travel Guide – Budget Hotels",
        "angle": "Full city guide (pillar)",
        "keywords": ["where to stay in seoul", "seoul on a budget", "seoul hotels 2027",
                     "seoul neighborhoods", "seoul travel guide", "budget hotels seoul"],
    },
    "jeju": {
        "id": "pillar-jeju-where-to-stay",
        "type": "pillar",
        "title": "Where to Stay in Jeju on a Budget (2027): 8 Best Hotels From $40",
        "description": "Planning a budget trip to Jeju Island? Compare 8 areas — Jeju City (Tapdong & Dongmun Market), Yeondong, the airport strip, Hamdeok Beach, Seongsan, Aewol, Jungmun and Seogwipo — plus 8 researched hotels from $40 to $109 a night. Airport drive times, winter prices, honest downsides and room tips. Save this Jeju hotel guide before you book! #JejuTravel #JejuHotels #JejuBudget",
        "board": "Jeju Travel Guide – Budget Hotels",
        "angle": "Full city guide (pillar)",
        "keywords": ["where to stay in jeju", "jeju on a budget", "jeju hotels 2027",
                     "jeju island travel guide", "budget hotels jeju", "jeju city hotels"],
    },
    "busan": {
        "id": "pillar-busan-where-to-stay",
        "type": "pillar",
        "title": "Where to Stay in Busan on a Budget (2027): 8 Best Hotels From $54",
        "description": "Planning a budget trip to Busan? Compare 5 districts — Haeundae Beach, Gwangalli Beach, Seomyeon, Busan Station and Nampo-dong — plus 8 researched hotels from $54 to $113 a night. Metro walk times, winter prices, honest downsides and room tips. Save this Busan hotel guide before you book! #BusanTravel #BusanHotels #BusanBudget",
        "board": "Busan Travel Guide – Budget Hotels",
        "angle": "Full city guide (pillar)",
        "keywords": ["where to stay in busan", "busan on a budget", "busan hotels 2027",
                     "busan neighborhoods", "haeundae hotels", "budget hotels busan"],
    },
    "singapore": {
        "id": "pillar-singapore-where-to-stay",
        "type": "pillar",
        "title": "Where to Stay in Singapore on a Budget (2027): 8 Best Hotels From $132",
        "description": "Planning a budget trip to Singapore? Compare 8 districts — Bugis & Bras Basah, Chinatown, Clarke Quay, Orchard Road, Little India, HarbourFront, Marina Bay and Katong — plus 8 researched hotels from $132 to $225 a night. MRT walk times, winter prices, honest downsides and room tips. Save this Singapore hotel guide before you book! #SingaporeTravel #SingaporeHotels #SingaporeBudget",
        "board": "Singapore Travel Guide – Budget Hotels",
        "angle": "Full city guide (pillar)",
        "keywords": ["where to stay in singapore", "singapore on a budget", "singapore hotels 2027",
                     "singapore neighborhoods", "singapore travel guide", "budget hotels singapore"],
    },
    "chiangmai": {
        "id": "pillar-chiangmai-where-to-stay",
        "type": "pillar",
        "title": "Where to Stay in Chiang Mai on a Budget (2027): 10 Best Hotels From $36",
        "description": "Planning a budget trip to Chiang Mai? Compare 5 areas — Nimman, Huay Kaew, the Old City, the Night Bazaar and the Ping riverside — plus 10 newly opened or renovated hotels from $36 to $117 a night. Landmark walk times, airport drive times, honest downsides and Jan–Mar 2027 weekday prices. Save this Chiang Mai hotel guide before you book! #ChiangMaiTravel #ChiangMaiHotels #ChiangMaiBudget",
        "board": "Chiang Mai Travel Guide – Budget Hotels",
        "angle": "Full city guide (pillar)",
        "keywords": ["where to stay in chiang mai", "chiang mai on a budget", "chiang mai hotels 2027",
                     "chiang mai neighborhoods", "chiang mai travel guide", "budget hotels chiang mai"],
    },
    "nhatrang": {
        "id": "pillar-nhatrang-where-to-stay",
        "type": "pillar",
        "title": "Where to Stay in Nha Trang on a Budget (2027): 10 Best Hotels From $34",
        "description": "Planning a budget trip to Nha Trang? Compare 4 zones — the Tran Phu beachfront, the city centre, the quiet northern shore and the Cam Ranh resorts — plus 10 new or newly renovated 4–5 star hotels from $34 to $158 a night. Beach walk times, airport distances, honest downsides and Jan–Mar 2027 weekday prices. Save this Nha Trang hotel guide before you book! #NhaTrangTravel #NhaTrangHotels #VietnamTravel #NhaTrangBudget",
        "board": "Nha Trang Travel Guide – Budget Hotels",
        "angle": "Full city guide (pillar)",
        "keywords": ["where to stay in nha trang", "nha trang on a budget", "nha trang hotels 2027",
                     "nha trang beach hotels", "nha trang travel guide", "budget hotels nha trang"],
    },
}


def pillar_pin_meta(city: dict) -> dict:
    hs = CITY_HOTELS[city["slug"]]
    has_metro = any(h["transit_kind"] == "metro" for h in hs)
    lo = min(h["usd"] for h in hs)
    hi = max(h["usd"] for h in hs)
    area_names = [a["name"] for a in CITY_AREAS[city["slug"]]]
    fact_parts = []
    for nm in area_names:
        trial = " · ".join(fact_parts + [nm])
        if len(trial) > 54 and fact_parts:
            break
        fact_parts.append(nm)
    return {
        "pillar_headline": f"Where to Stay in {city['name']} on a Budget (2027)",
        "pillar_price_line": f"{len(hs)} hotels · ${lo}–${hi}",
        "pillar_sub1": f"{len(area_names)} areas · {'real metro walk times' if has_metro else 'beach, landmark & airport distances'}",
        "pillar_sub2": "honest downsides · Jan–Mar 2027 prices",
        "pillar_facts": " · ".join(fact_parts),
    }


def pinterest_pins() -> dict:
    pins = []
    for c in CITIES:
        city = c
        pm = dict(PILLAR_PINS[city["slug"]])
        pm.update({
            "city": city["slug"],
            "city_name": city["name"],
            "url": BASE_URL + city["pillarPath"],
            "url_path": city["pillarPath"],
            "image": f"images/pins/{pm['id']}.jpg",
        })
        pm.update(pillar_pin_meta(city))
        pins.append(pm)
        hs = CITY_HOTELS[city["slug"]]
        for h in hs:
            p = h["pinterest"]
            if city["slug"] == "shanghai":
                pin_id = f"hotel-{h['rank']:02d}-{h['slug']}"
            else:
                pin_id = f"hotel-{city['slug']}-{h['rank']:02d}-{h['slug']}"
            kw = [h["area_short"].lower(), "shanghai hotel" if city["slug"] == "shanghai" else f"{city['slug']} hotel",
                  f"budget hotel {city['slug']}", h["short_name"].lower()]
            if h["transit_kind"] == "metro":
                kw.insert(1, h["metro"]["station"].lower())
            pins.append({
                "id": pin_id,
                "type": "hotel",
                "city": city["slug"],
                "city_name": city["name"],
                "hotel_slug": h["slug"],
                "hotel_name": h["name"],
                "title": p["title"],
                "description": p["description"],
                "board": p["board"],
                "angle": p.get("angle", ""),
                "keywords": kw,
                "url": BASE_URL + h["url"],
                "url_path": h["url"],
                "image": f"images/pins/{pin_id}.jpg",
            })
    for pin in pins:
        pin["title_length"] = len(pin["title"])
        pin["description_length"] = len(pin["description"])
    boards = {}
    for pin in pins:
        boards.setdefault(pin["board"], []).append(pin["id"])
    return {
        "generated_at": UPDATED,
        "site": SITE_NAME,
        "base_url": BASE_URL,
        "note": (
            "Pin URLs use the GitHub Pages address https://<username>.github.io/<repo>/. "
            "They were built with githubUser=" + SITE["githubUser"] + " and githubRepo=" + SITE["githubRepo"] +
            ". If the repository name changes, edit site.config.json and run python3 tools/build.py."
        ),
        "pin_size": "1000 x 1500 px (2:3) — Pinterest standard",
        "boards": [{"name": b, "pin_count": len(ids), "pin_ids": ids} for b, ids in boards.items()],
        "pins": pins,
    }


def pinterest_guide(data: dict) -> str:
    board_lines = "\n".join(
        f"- **{b['name']}** — 핀 {b['pin_count']}개" for b in data["boards"]
    )
    rows = []
    for i, pin in enumerate(data["pins"], 1):
        rows.append(f"| {i} | {pin['id']} | {pin['board'].replace('|', '/')} | {pin['title'].replace('|', '/')} | {pin['title_length']}자 | {pin['description_length']}자 |")
    rows = "\n".join(rows)

    details = []
    for i, pin in enumerate(data["pins"], 1):
        details.append(
            f"### {i}. {pin['id']} — {pin['title']}\n\n"
            f"- 보드: **{pin['board']}**\n"
            f"- 링크: `{pin['url']}`\n"
            f"- 이미지: `{pin['image']}` (1000×1500)\n"
            f"- 제목({pin['title_length']}/100자): `{pin['title']}`\n"
            f"- 설명({pin['description_length']}/500자):\n\n"
            f"> {pin['description']}\n"
        )
    details = "\n".join(details)

    n_city = len(CITIES)
    n_pillar = sum(1 for p in data["pins"] if p["type"] == "pillar")
    n_hotel = sum(1 for p in data["pins"] if p["type"] == "hotel")

    return f"""# Pinterest 핀 세트 — Asia Budget Stays ({len(CITIES)}개 도시, 2027)

생성일: {data['generated_at']} · 총 핀 {len(data['pins'])}개 (도시 필라 {n_pillar} + 호텔 {n_hotel}) · 사이트: {data['site']}

- 데이터 파일: `pinterest-pins.json` (제목·설명·보드·URL·이미지 경로·글자수)
- 핀 이미지: `images/pins/*.jpg` — 1000×1500px(2:3) 세로형, 바로 업로드 가능
- 연결 URL 규칙: `{data['base_url']}/...` (GitHub Pages 주소 기준)
- ⚠️ 리포지토리 이름이 바뀌면 `site.config.json`의 `githubRepo`를 고치고 `python3 tools/build.py`를 다시 실행하면 모든 URL·핀·가이드가 한 번에 갱신됩니다.

## 추천 보드

{board_lines}

## 핀 목록 한눈에 보기

| # | ID | 보드 | 제목 | 제목 길이 | 설명 길이 |
|---|---|---|---|---|---|
{rows}

## 운영 가이드 (짧게)

1. **계정·보드 먼저:** Pinterest 비즈니스 계정으로 전환 → 위 보드를 만듭니다. 보드 설명에 "Where to stay in {CITIES[0]['name']} on a budget, 2027 prices, metro walk times" 같은 키워드 문장을 넣어 주세요.
2. **업로드 순서:** 도시별로 필라 핀 1개 → 호텔 핀 순서로, 하루 1~2개·주 3~5개가 안전합니다.
3. **링크는 반드시 내 블로그 글:** 핀에 아고다·트립닷컴 제휴 링크를 직접 넣지 말고, 위 `url`(내 글)만 연결합니다.
4. **제목·설명은 그대로 붙여넣기:** 제목은 100자, 설명은 500자 이내로 검증된 값입니다.
5. **핀 3개 이상 돌리기:** 반응이 좋은 글은 같은 URL로 다른 이미지·문구를 만들어 추가 핀을 올리면 좋습니다.
6. **리치 핀(Rich Pins):** 도메인 인증 후 켜면 글 제목·설명이 자동으로 핀에 붙습니다. (GitHub Pages 도메인 `{SITE['githubUser']}.github.io` 인증 필요)
7. **글자수 확인:** 수정할 때는 `python3 tools/build.py`를 다시 실행하세요. 100자·500자를 넘으면 빌드가 에러로 멈춥니다.

## 핀별 상세 (복사용)

{details}
"""


# --------------------------------------------------------------------------
# Sitemap, robots
# --------------------------------------------------------------------------


def build_sitemap() -> str:
    urls = [("/", "1.0", "weekly")]
    urls += [(c["pillarPath"], "0.9", "weekly") for c in CITIES]
    urls += [(h["url"], "0.8", "monthly") for h in HOTELS]
    urls.append(("/about.html", "0.3", "yearly"))
    body = "".join(
        f"  <url><loc>{BASE_URL}{u}</loc><lastmod>{UPDATED}</lastmod><changefreq>{cf}</changefreq><priority>{pr}</priority></url>\n"
        for u, pr, cf in urls
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + body + "</urlset>\n"
    )


def build_robots() -> str:
    return (
        "User-agent: *\n"
        "Allow: /\n\n"
        f"Sitemap: {BASE_URL}/sitemap.xml\n"
    )


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def write(rel: str, text: str) -> None:
    p = BASE / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def main() -> int:
    # Pages
    write("index.html", build_home())
    for c in CITIES:
        write(f"pillars/{c['pillarSlug']}.html", build_pillar(c))
    for h in HOTELS:
        write(f"hotels/{h['slug']}.html", build_hotel(h))
    write("about.html", build_about())
    write("404.html", build_404())
    write("sitemap.xml", build_sitemap())
    write("robots.txt", build_robots())
    write(".nojekyll", "")

    # Images (SVG fallbacks only where a real photo is missing)
    for h in HOTELS:
        photo = BASE / "images" / "hotels" / h["slug"] / (h.get("cover") or {}).get("file", "cover.jpg")
        if not photo.exists():
            write(f"images/hotels/{h['slug']}/cover.svg", cover_svg(h))
    if not (BASE / "images" / "hero-shanghai.jpg").exists():
        write("images/hero-shanghai.svg", hero_svg())
    write("assets/img/favicon.svg", FAVICON_SVG)
    write("assets/img/logo.svg", LOGO_SVG)

    # Pinterest
    pins = pinterest_pins()
    write("pinterest-pins.json", json.dumps(pins, ensure_ascii=False, indent=2) + "\n")
    write("pinterest-guide.md", pinterest_guide(pins))

    # ---- Validation ----
    errors = []
    for pin in pins["pins"]:
        if pin["title_length"] > 100:
            errors.append(f"Pinterest title too long ({pin['title_length']}): {pin['id']}")
        if pin["description_length"] > 500:
            errors.append(f"Pinterest description too long ({pin['description_length']}): {pin['id']}")

    for h in HOTELS:
        city = city_of(h)
        for key in ("trip_url", "agoda_url"):
            u = h[key]
            if key == "trip_url":
                for need in [f"Allianceid={AFF['trip']['allianceId']}", f"SID={AFF['trip']['sid']}",
                             "locale=en-US", "curr=USD",
                             f"/hotels/{city.get('tripUrlSlug') or h['city']}-hotel-detail-{h['trip_hotel_id']}/{h['trip_slug']}/"]:
                    if need not in u:
                        errors.append(f"{h['slug']} trip_url missing {need}")
                if h.get("trip_ad_id") and h["trip_ad_id"] not in u:
                    errors.append(f"{h['slug']} trip_url missing trip_ad_id {h['trip_ad_id']}")
                if "kr.trip.com" in u:
                    errors.append(f"{h['slug']} trip_url still uses kr.trip.com")
            else:
                for need in [f"cid={AFF['agoda']['cid']}", "hl=en-us",
                             f"currency={AFF['agoda'].get('currency', 'USD')}", f"hid={h['agoda_hid']}"]:
                    if need not in u:
                        errors.append(f"{h['slug']} agoda_url missing {need}")
                if "hl=ko-kr" in u:
                    errors.append(f"{h['slug']} agoda_url still uses hl=ko-kr")

    # Local photo files, credits and dimensions (hero + each hotel cover)
    try:
        from PIL import Image as _PILImage
    except Exception:
        _PILImage = None

    def _check_photo(label: str, path: pathlib.Path, ratio: float | None):
        if not path.exists() or path.stat().st_size == 0:
            errors.append(f"{label}: photo not found -> {path.relative_to(BASE)}")
            return
        if _PILImage is not None:
            with _PILImage.open(path) as im:
                w, hgt = im.size
            if w > 1200:
                errors.append(f"{label}: photo wider than 1200px ({w}) -> {path.name}")
            if ratio and abs(w / hgt - ratio) > 0.02:
                errors.append(f"{label}: photo {w}x{hgt} is not the expected {ratio:.2f} aspect ratio -> {path.name}")

    for c in CITIES:
        hp = c.get("heroPhoto") or {}
        for key in ("alt", "photographer", "source_url"):
            if not hp.get(key):
                errors.append(f"city {c['slug']}: heroPhoto.{key} missing in data/cities/{c['slug']}.json")
        _check_photo(f"hero {c['slug']}", BASE / c["heroImage"], 4 / 3)

    hotel_photos = 0
    for h in HOTELS:
        cover = h.get("cover") or {}
        if not cover:
            errors.append(f"{h['slug']}: cover missing in data/hotels/{h['slug']}.json")
            continue
        for key in ("file", "alt", "caption", "source_url"):
            if not cover.get(key):
                errors.append(f"{h['slug']}: cover.{key} missing in data/hotels/{h['slug']}.json")
        if cover.get("actual_hotel_photo"):
            hotel_photos += 1
        _check_photo(h["slug"], BASE / "images" / "hotels" / h["slug"] / cover.get("file", "cover.jpg"), 16 / 9)

    # Internal link / SEO / affiliate checks on every generated HTML file
    html_files = (
        ["index.html", "about.html", "404.html"]
        + [f"pillars/{c['pillarSlug']}.html" for c in CITIES]
        + [f"hotels/{h['slug']}.html" for h in HOTELS]
    )
    link_re = re.compile(r'(?:href|src)="([^"#][^"]*)"')
    for rel in html_files:
        text = (BASE / rel).read_text(encoding="utf-8")
        unescaped = html.unescape(text)
        base_dir = (BASE / rel).parent
        for m in link_re.finditer(text):
            target = m.group(1)
            if target.startswith(("http://", "https://", "mailto:", "data:", "//")):
                continue
            t = target.split("#")[0].split("?")[0]
            if not t:
                continue
            if not (base_dir / t).resolve().exists():
                errors.append(f"{rel}: broken local link -> {target}")
        if "<!-- AGODA_VERIFICATION_META -->" not in text:
            errors.append(f"{rel}: missing AGODA_VERIFICATION_META marker")
        if "Disclosure: This post contains affiliate links." not in text and rel not in ("404.html",):
            errors.append(f"{rel}: missing FTC disclosure text")
        if 'rel="sponsored nofollow noopener"' not in text and rel not in ("404.html", "about.html"):
            errors.append(f"{rel}: no sponsored affiliate links")
        if 'name="description"' not in text:
            errors.append(f"{rel}: missing meta description")
        if GA4_ID:
            if f'googletagmanager.com/gtag/js?id={GA4_ID}' not in text:
                errors.append(f"{rel}: missing GA4 gtag.js loader for {GA4_ID}")
            if f"gtag('config', '{GA4_ID}')" not in text:
                errors.append(f"{rel}: missing GA4 config call for {GA4_ID}")
        if GOOGLE_VERIFICATION and f'<meta name="google-site-verification" content="{GOOGLE_VERIFICATION}">' not in text:
            errors.append(f"{rel}: missing google-site-verification meta")
        # Affiliate params must appear on every hotel page (and pillar/home cards)
        if rel.startswith("hotels/"):
            if f"SID={AFF['trip']['sid']}" not in unescaped:
                errors.append(f"{rel}: missing Trip.com SID in links")
            if f"cid={AFF['agoda']['cid']}" not in unescaped:
                errors.append(f"{rel}: missing Agoda cid in links")
            slug = rel[len("hotels/"):-len(".html")]
            h = BY_SLUG[slug]
            for need in (h["trip_url"], h["agoda_url"]):
                if html.escape(need, quote=True) not in text:
                    errors.append(f"{rel}: expected affiliate link not found -> {need}")
        if rel.startswith("pillars/"):
            city_slug = rel[len("pillars/"):].replace("where-to-stay-in-", "").replace("-on-a-budget.html", "")
            for h in CITY_HOTELS.get(city_slug, []):
                if f'{h["slug"]}.html' not in text:
                    errors.append(f"{rel}: missing link to hotel {h['slug']}")
    if GA4_ID and not re.fullmatch(r"G-[A-Z0-9]{4,}", GA4_ID):
        errors.append(f"site.ga4MeasurementId is not a GA4 measurement ID: {GA4_ID!r}")

    # sitemap count
    sm = (BASE / "sitemap.xml").read_text(encoding="utf-8")
    sm_urls = len(re.findall(r"<loc>", sm))
    expected_urls = 1 + len(CITIES) + len(HOTELS) + 1
    if sm_urls != expected_urls:
        errors.append(f"sitemap.xml has {sm_urls} URLs, expected {expected_urls}")
    for h in HOTELS:
        if BASE_URL + h["url"] not in sm:
            errors.append(f"sitemap.xml missing {h['url']}")

    pages_content = len(html_files) - 1  # exclude 404
    print(f"Built {len(html_files)} HTML files ({pages_content} content pages + 404): 1 home, {len(CITIES)} pillar guides, {len(HOTELS)} hotel reviews, about.")
    print(f"Cities: {', '.join(c['name'] + ' (' + str(len(CITY_HOTELS[c['slug']])) + ')' for c in CITIES)}")
    print(f"Hotel photos (real, actual_hotel_photo): {hotel_photos} / {len(HOTELS)}")
    print(f"Sitemap: {sm_urls} URLs · Pinterest: {len(pins['pins'])} pins ({len(pins['boards'])} boards)")
    print(f"FX: 1 USD = {USD_KRW:,} KRW (as of {FX['asOf']})")
    print(f"Affiliate: Trip Allianceid={AFF['trip']['allianceId']} SID={AFF['trip']['sid']} · Agoda cid={AFF['agoda']['cid']}")
    print(f"GA4: {GA4_ID or '(off)'} · Google verification: {'set' if GOOGLE_VERIFICATION else '(none)'}")
    print(f"Base URL: {BASE_URL}")
    if errors:
        print("\nVALIDATION ERRORS:")
        for err in errors:
            print(" -", err)
        return 1
    print("Validation: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
