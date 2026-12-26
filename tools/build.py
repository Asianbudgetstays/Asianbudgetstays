#!/usr/bin/env python3
"""
Asia Budget Stays — static site builder.

Usage (from the en-travel-blog folder):
    python3 tools/build.py

What it does
  1. Reads site.config.json (site name, base URL, affiliate IDs, FX rate)
     and data/hotels/*.json (one file per hotel, ranked by "rank").
  2. Generates:
       index.html
       pillars/where-to-stay-in-shanghai-on-a-budget.html
       hotels/<slug>.html            (one per hotel)
       about.html, 404.html
       sitemap.xml, robots.txt, .nojekyll
       pinterest-pins.json, pinterest-guide.md
       images/hotels/<slug>/cover.svg   (copyright-free SVG fallback art)
       images/hero-shanghai.svg, assets/img/favicon.svg, assets/img/logo.svg
  3. Validates the output (affiliate params, Pinterest limits, internal links).

Photos
  A local JPEG at images/hero-shanghai.jpg replaces the SVG hero, and a local
  JPEG in images/hotels/<slug>/ (cover.jpg, or photo-1.jpg ... photo-6.jpg)
  replaces the SVG cover. Credit captions come from site.heroPhoto and each
  hotel's "cover" block in data/hotels/<slug>.json. The SVG files stay as a
  fallback only. To move the site to a new address, change site.baseUrl in
  site.config.json (or test with SITE_BASE_URL=... python3 tools/build.py).

To swap affiliate IDs later: edit site.config.json and re-run this script.
To add real photos: drop photo-1.jpg, photo-2.jpg ... into
images/hotels/<slug>/ and re-run — the builder picks them up automatically.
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
    # One-off override to preview a new address without editing the config:
    #   SITE_BASE_URL=https://asiabudgetstays.github.io python3 tools/build.py
    CFG["site"]["baseUrl"] = os.environ["SITE_BASE_URL"].strip()
SITE = CFG["site"]


AFF = CFG["affiliate"]
FX = CFG["fx"]
USD_KRW = int(FX["usdKrw"])

SITE_NAME = SITE["name"]
BASE_URL = SITE["baseUrl"].rstrip("/")
UPDATED = SITE["updated"]
# Google Analytics 4 measurement ID (site.config.json -> site.ga4MeasurementId).
GA4_ID = (SITE.get("ga4MeasurementId") or "").strip()

HERO_PHOTO = SITE.get("heroPhoto") or {}
HERO_IMAGE = (
    "images/hero-shanghai.jpg"
    if (BASE / "images" / "hero-shanghai.jpg").exists()
    else "images/hero-shanghai.svg"
)
HERO_ALT = HERO_PHOTO.get("alt") or "Shanghai skyline at dusk beside the Huangpu River"


DISCLOSURE = (
    "Disclosure: This post contains affiliate links. If you book through them, "
    "we may earn a small commission at no extra cost to you."
)
DISCLOSURE_SHORT = (
    "This site earns commissions from Agoda and Trip.com when you book through our links. "
    "It never changes the price you pay or what we write."
)

PILLAR_SLUG = "where-to-stay-in-shanghai-on-a-budget"
PILLAR_PATH = f"/pillars/{PILLAR_SLUG}.html"


def load_hotels() -> list[dict]:
    files = sorted((BASE / "data" / "hotels").glob("*.json"))
    hotels = []
    for p in files:
        h = json.loads(p.read_text(encoding="utf-8"))
        h.setdefault("city", "shanghai")
        for key in ("rank", "trip_hotel_id", "agoda_hid", "score", "reviews", "price_krw"):
            h[key] = h[key] if key == "agoda_hid" else (
                float(h[key]) if key == "score" else int(h[key])
            )
        h["agoda_hid"] = str(h["agoda_hid"])
        h["usd"] = round(h["price_krw"] / USD_KRW)
        h["samples_usd"] = [dict(s, usd=round(s["krw"] / USD_KRW)) for s in h["samples"]]
        h["walk_min"] = int(re.search(r"\d+", h["metro"]["walk"]).group())
        h["url"] = f"/hotels/{h['slug']}.html"
        h["trip_url"] = trip_url(h)
        h["agoda_url"] = agoda_url(h)
        h["money"] = f"${h['usd']}"
        h["best_usd"] = min(s["usd"] for s in h["samples_usd"])
        h["worst_usd"] = max(s["usd"] for s in h["samples_usd"])
        hotels.append(h)
    hotels.sort(key=lambda x: x["rank"])
    return hotels


def trip_url(h: dict) -> str:
    """English Trip.com deep link built from the stored hotel ID + ad ID.

    kr.trip.com -> www.trip.com, plus locale=en-US & curr=USD
    (Allianceid / SID are kept in site.config.json for one-place replacement).
    """
    t = AFF["trip"]
    city = h.get("city", "shanghai")
    return (
        f"https://{t['domain']}/hotels/{city}-hotel-detail-{h['trip_hotel_id']}/{h['trip_slug']}/"
        f"?Allianceid={t['allianceId']}&SID={t['sid']}&trip_sub1={t['tripSub1']}"
        f"&trip_sub3={h['trip_ad_id']}&locale={t['locale']}&curr={t['curr']}"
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


def e(s) -> str:
    return html.escape(str(s), quote=True)


def money(n: int) -> str:
    return f"${int(round(n)):,}"


def krw(n: int) -> str:
    return f"₩{int(n):,}"


def jsonld(obj) -> str:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return raw.replace("</", "<\\/")


HOTELS = load_hotels()
BY_SLUG = {h["slug"]: h for h in HOTELS}
AREA_ORDER = [
    "yuyuan", "nanjing-road", "people-square", "xintiandi",
    "huaihai-road", "lujiazui", "north-bund", "hongqiao", "disney",
]
AREAS = []
for slug in AREA_ORDER:
    hs = [h for h in HOTELS if h["area_slug"] == slug]
    if hs:
        AREAS.append({"slug": slug, "name": hs[0]["area"], "hotels": hs})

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
    """Credit line for an illustrative stock photo (caption + photographer link)."""
    if not info:
        return ""
    caption = info.get("caption") or "Illustrative stock photo."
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
    for i in range(2, 7):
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
        link("guide", f"{root}pillars/{PILLAR_SLUG}.html", "Shanghai guide"),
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
    top_hotels = "".join(
        f'<li><a href="{root}hotels/{h["slug"]}.html">{e(h["short_name"])} — {h["money"]}</a></li>'
        for h in HOTELS[:5]
    )
    return (
        '<footer class="site-footer">'
        '<div class="wrap footer-grid">'
        '<div class="footer-brand">'
        f'<p class="footer-logo">{e(SITE_NAME)}</p>'
        f"<p>{e(SITE['description'])}</p>"
        "</div>"
        "<div><h4>Shanghai</h4><ul>"
        f'<li><a href="{root}pillars/{PILLAR_SLUG}.html">Where to stay in Shanghai (2027)</a></li>'
        f"{top_hotels}"
        "</ul></div>"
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
    """Google Analytics 4 gtag.js snippet for every page <head>.

    Empty when site.ga4MeasurementId is blank, so analytics can be switched
    off from site.config.json alone.
    """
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
    og_image = og_image or HERO_IMAGE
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
        + (f'<meta name="google-site-verification" content="{e(SITE["googleSiteVerification"].strip())}">\n' if SITE.get("googleSiteVerification", "").strip() else "")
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

AREA_SHORT = {
    "yuyuan": ("Yuyuan Garden & Old City", "Lantern-lit Yu Garden, the City God Temple and the Bund on foot."),
    "nanjing-road": ("Nanjing Road", "The classic first-timer strip: shopping, neon and a 10-minute walk to the Bund."),
    "people-square": ("People's Square", "Museums and the city's best transfer station on Lines 1, 2 and 8."),
    "xintiandi": ("Xintiandi & Tianzifang", "Café-lined lanes, boutiques and quieter evenings south of the centre."),
    "lujiazui": ("Lujiazui (Pudong)", "The skyline side of the river: new builds and Pudong museums."),
    "disney": ("Shanghai Disney Resort", "Free shuttles, pools and family rooms 15 minutes from the park."),
}


def hotel_card(h: dict, root: str) -> str:
    search = " ".join([
        h["name"], h["short_name"], h["area"], h["metro"]["station"], h["card_blurb"],
        h["best_for"], " ".join(h.get("tags", [])), "shanghai hotel",
    ]).lower()
    img = image_for(h, root)
    alt = f"{h['short_name']} — cover illustration" if img.endswith(".svg") else f"{h['short_name']}"
    return (
        f'<article class="hotel-card" data-area="{e(h["area_slug"])}" data-rank="{h["rank"]}" '
        f'data-price="{h["usd"]}" data-score="{h["score"]}" data-walk="{h["walk_min"]}" '
        f'data-search="{e(search)}">'
        f'<a class="card-media" href="{root}hotels/{h["slug"]}.html" aria-hidden="true" tabindex="-1">'
        f'<img src="{img}" alt="" width="1200" height="675" loading="lazy" decoding="async">'
        f'<span class="card-rank">#{h["rank"]} · {e(h["area"])}</span></a>'
        '<div class="card-body">'
        f'<h3 class="card-title"><a href="{root}hotels/{h["slug"]}.html">{e(h["short_name"])}</a></h3>'
        f'<p class="card-blurb">{e(h["card_blurb"])}</p>'
        f'<div class="card-price"><span class="price-usd">{h["money"]}</span>'
        f'<span class="price-note">avg / night · Jan–Mar · {krw(h["price_krw"])}</span></div>'
        '<div class="card-meta">'
        f'<span><b>Metro</b> {e(h["metro"]["station"])} · {h["metro"]["walk"]}</span>'
        f'<span><b>Score</b> {h["score"]} / 10</span></div>'
        f'<a class="card-review" href="{root}hotels/{h["slug"]}.html">Read the full review →</a>'
        f'<div class="card-booking">{book_buttons(h, root, small=True)}</div>'
        "</div></article>"
    )


def build_home() -> str:
    root = ""
    cards = "\n".join(hotel_card(h, root) for h in HOTELS)

    chips = [f'<button class="chip" type="button" data-area="all" aria-pressed="true">All <span class="count">({len(HOTELS)})</span></button>']
    for a in AREAS:
        chips.append(
            f'<button class="chip" type="button" data-area="{a["slug"]}" aria-pressed="false">'
            f'{e(a["name"])} <span class="count">({len(a["hotels"])})</span></button>'
        )
    chips_html = "\n".join(chips)

    area_cards = []
    for slug in ["yuyuan", "nanjing-road", "people-square", "xintiandi", "lujiazui", "disney"]:
        a = next(x for x in AREAS if x["slug"] == slug)
        name, blurb = AREA_SHORT[slug]
        cheapest = min(a["hotels"], key=lambda x: x["usd"])
        area_cards.append(
            f'<a class="area-card" href="{root}pillars/{PILLAR_SLUG}.html#area-{slug}">'
            f'<h3>{e(name)}</h3><p>{e(blurb)}</p>'
            f'<span class="area-from">From {cheapest["money"]} · {len(a["hotels"])} pick{"s" if len(a["hotels"]) > 1 else ""} →</span></a>'
        )
    area_cards_html = "\n".join(area_cards)

    stats = (
        '<div class="stats">'
        f'<div class="stat"><b>{len(HOTELS)}</b><span>hotels, hand-checked</span></div>'
        f'<div class="stat"><b>${min(h["usd"] for h in HOTELS)}–${max(h["usd"] for h in HOTELS)}</b><span>Jan–Mar weekday average</span></div>'
        f'<div class="stat"><b>{min(h["walk_min"] for h in HOTELS)}–{max(h["walk_min"] for h in HOTELS)} min</b><span>walk to the nearest metro</span></div>'
        f'<div class="stat"><b>{len(AREAS)}</b><span>neighbourhoods covered</span></div>'
        "</div>"
    )

    main = f"""
<section class="hero wrap">
  <div class="hero-copy">
    <p class="eyebrow">Shanghai · Updated December 2026</p>
    <h1>Where to stay in Shanghai without overpaying.</h1>
    <p class="lede">Ten winter-checked hotels from ${min(h["usd"] for h in HOTELS)} to ${max(h["usd"] for h in HOTELS)} a night — ranked by neighbourhood, metro walk time and the honest downsides nobody puts in the photos.</p>
    <div class="hero-cta">
      <a class="btn btn-primary" href="pillars/{PILLAR_SLUG}.html">Read the Shanghai guide</a>
      <a class="btn btn-ghost" href="#stays">Browse the 10 hotels</a>
    </div>
  </div>
  <figure class="hero-art-wrap">
    <div class="hero-art">
      <img src="{HERO_IMAGE}" width="1200" height="900" alt="{e(HERO_ALT)}">
    </div>
    {photo_credit(HERO_PHOTO)}
  </figure>
</section>

<section class="wrap" aria-label="Key numbers">
  {stats}
</section>

<section class="section wrap" id="stays">
  <div class="section-head">
    <div>
      <p class="eyebrow">The stays</p>
      <h2>10 budget hotels in Shanghai, ranked</h2>
      <p>Filter by area or search for a hotel or metro station. Every price is the January–March weekday average (taxes included), converted to USD at ₩{USD_KRW:,}.</p>
    </div>
  </div>

  <div class="filters" role="search" aria-label="Filter hotels">
    <label class="search-box">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/></svg>
      <span class="sr-only">Search hotels</span>
      <input type="search" id="hotel-search" placeholder="Search hotel, area or metro station…" autocomplete="off">
    </label>
    <div class="chips" role="group" aria-label="Filter by area">
      {chips_html}
    </div>
    <label class="sort-box">
      <span class="sr-only">Sort hotels</span>
      <select id="hotel-sort">
        <option value="rank">Our ranking</option>
        <option value="price">Lowest price</option>
        <option value="score">Highest guest score</option>
        <option value="walk">Shortest metro walk</option>
      </select>
    </label>
  </div>

  <p class="result-count" id="result-count" aria-live="polite">Showing {len(HOTELS)} of {len(HOTELS)} stays</p>
  <div class="cards-grid" id="hotel-grid">
{cards}
  </div>
  <p class="empty-state" id="empty-state" hidden>No hotels match your search. Try another area, or clear the search box.</p>
</section>

<section class="section wrap" id="areas">
  <div class="section-head">
    <div>
      <p class="eyebrow">Pick a neighbourhood</p>
      <h2>Six areas, six different trips</h2>
      <p>Shanghai is big. Where you sleep decides whether the Bund is a morning stroll or a 25-minute metro ride.</p>
    </div>
    <a class="arrow-link" href="pillars/{PILLAR_SLUG}.html#areas">Full area comparison table →</a>
  </div>
  <div class="area-grid">
{area_cards_html}
  </div>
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
      <li><b>Winter rates, sampled.</b> Weekday prices on Jan 13, Feb 10 and Mar 10, 2027, checked in December 2026 — taxes included, averaged per hotel.</li>
      <li><b>Metro walk times from the map data.</b> A hotel only qualifies if a metro station is a real walk away — and we print the metres and minutes.</li>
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
        "name": "Where to stay in Shanghai on a budget (2027)",
        "numberOfItems": len(HOTELS),
        "itemListElement": [
            {"@type": "ListItem", "position": h["rank"], "name": h["name"],
             "url": BASE_URL + h["url"]}
            for h in HOTELS
        ],
    }
    return page_shell(
        title=f"{SITE_NAME} — Where to Stay in Shanghai on a Budget (2027 Guide)",
        desc="Where to stay in Shanghai on a budget: 10 winter-checked hotels from $50 to $116 a night, compared by area, metro walk time and honest downsides.",
        canonical_path="/", root=root, main_html=main, current="home",
        jsonld_blocks=[website, itemlist],
    )


# --------------------------------------------------------------------------
# Pillar article
# --------------------------------------------------------------------------

QUICK_ANSWERS = [
    ("Best overall", "sushi-light-luxury-hotel", "Old City base: Yu Garden 250 m, metro in 3 minutes."),
    ("Cheapest pick", "jinjiang-metropolo-xintiandi", "Flat $50 winter rate in a quiet 4-star near Tianzifang."),
    ("Best 4-star value", "yitel-premium-nanjingdonglu", "410 m from Nanjing Road Pedestrian Street."),
    ("Best for couples", "bund-riverside-treasury-hotel", "River-view rooms in a photogenic North Bund building."),
    ("Best for families & Disney", "novotel-shanghai-clover", "5-star, free airport and Disney shuttles."),
    ("Best for a layover", "the-yard-boutique-hotel", "10–15 minutes from Hongqiao Airport, free laundry."),
]

AREA_ROWS = [
    {
        "slug": "yuyuan", "name": "Yuyuan Garden & Old City", "ko": "예원",
        "best": "Old Shanghai atmosphere, lantern-lit nights, first-timers",
        "metro": "Lines 10 & 14 · Yuyuan Garden",
        "walk": "Yu Garden 250 m · the Bund 680 m",
        "picks": ["sushi-light-luxury-hotel"],
        "watch": "Crowded lanes on weekends and holidays; some rooms have no window",
    },
    {
        "slug": "nanjing-road", "name": "Nanjing Road", "ko": "난징동루",
        "best": "First-timers, shopping, Bund evenings",
        "metro": "Lines 2 & 10 · Nanjing East Road",
        "walk": "Pedestrian street 400–610 m · the Bund 1.0–1.3 km",
        "picks": ["yitel-premium-nanjingdonglu", "central-hotel-shanghai"],
        "watch": "Always busy; two of our picks have their lobby on an upper floor",
    },
    {
        "slug": "people-square", "name": "People's Square", "ko": "인민광장",
        "best": "Museums and the city's best transfer station (Lines 1, 2 & 8)",
        "metro": "Lines 1, 2 & 8 · People's Square",
        "walk": "Nanjing Road 640 m · the Bund 1.0 km",
        "picks": ["ji-hotel-people-square-fujian-middle"],
        "watch": "Our pick's check-in starts at 16:00 — the latest on this list",
    },
    {
        "slug": "xintiandi", "name": "Xintiandi & Tianzifang", "ko": "신천지·톈쯔팡",
        "best": "Cafés, boutiques and quieter evenings",
        "metro": "Lines 9 & 13 · Madang Road",
        "walk": "Tianzifang 910 m · Xintiandi 1.9 km",
        "picks": ["jinjiang-metropolo-xintiandi"],
        "watch": "South of the classic sights; rooms are compact",
    },
    {
        "slug": "huaihai-road", "name": "Huaihai Road & Jing'an", "ko": "화이하이루·징안",
        "best": "Tree-lined streets, longer stays, local cafés",
        "metro": "Lines 1, 10 & 12 · South Shaanxi Road",
        "walk": "Huaihai Road 310 m · Jing'an Temple 1.4 km",
        "picks": ["city-hotel-shanghai"],
        "watch": "10–12 minute walk to the metro",
    },
    {
        "slug": "lujiazui", "name": "Lujiazui (Pudong)", "ko": "루자쭈이",
        "best": "Skyline views, Pudong museums, new-build hotels",
        "metro": "Lines 4 & 6 · Lancun Road",
        "walk": "Century Financial Plaza 690 m · Shanghai Museum East 1.3 km",
        "picks": ["jianguo-hidden-hotel-lujiazui"],
        "watch": "Across the river from the Bund; our pick has thin walls",
    },
    {
        "slug": "north-bund", "name": "North Bund", "ko": "북외탄",
        "best": "River views, couples, calmer nights",
        "metro": "Line 12 · Tilanqiao",
        "walk": "Huangpu River 830 m · Oriental Pearl Tower 1.7 km",
        "picks": ["bund-riverside-treasury-hotel"],
        "watch": "3 km from Nanjing Road; fewer cafés nearby",
    },
    {
        "slug": "hongqiao", "name": "Hongqiao Airport", "ko": "홍차오공항",
        "best": "Late arrivals, early flights, one-night layovers",
        "metro": "Line 12 · Donglan Road",
        "walk": "Hongqiao Airport (SHA) 6.9 km · 10–15 min by car",
        "picks": ["the-yard-boutique-hotel"],
        "watch": "Far from sightseeing; 17-minute walk to the metro",
    },
    {
        "slug": "disney", "name": "Shanghai Disney Resort", "ko": "디즈니랜드",
        "best": "Disney families, free shuttles, pool time",
        "metro": "Line 11 · Kangxin Highway",
        "walk": "Shanghai Disneyland 5.1 km · 15 min by car",
        "picks": ["novotel-shanghai-clover"],
        "watch": "Not walkable to the park; the 8:15 am shuttle needs an email booking",
    },
]

PILLAR_FAQ = [
    {"q": "Is $150 a night enough for a good hotel in Shanghai?",
     "a": "Yes. All ten hotels in this guide average between $50 and $116 a night for January–March weekdays — including a 5-star (Novotel Shanghai Clover, $101) and a classic 4-star near Nanjing Road (Central Hotel Shanghai, $116). You can go cheaper still: Jinjiang Metropolo Xintiandi averaged $50."},
    {"q": "Which area of Shanghai is best for first-time visitors?",
     "a": "Yuyuan Garden & Old City and Nanjing Road. Both put the classic sights — Yu Garden, Nanjing Road and the Bund — within walking distance and sit on useful metro lines (Lines 10 and 14 at Yuyuan Garden; Lines 2 and 10 at Nanjing East Road)."},
    {"q": "Where should I stay for Shanghai Disneyland?",
     "a": "Novotel Shanghai Clover (about $101 a night). It is 5.1 km — roughly 15 minutes by car — from Shanghai Disneyland, runs free shuttles and has an outdoor pool. Book the 8:15 am Disney shuttle by email in advance."},
    {"q": "Is it better to stay in Puxi or Pudong?",
     "a": "Puxi (Yuyuan, Nanjing Road, People's Square, Xintiandi, Huaihai Road) is the classic sightseeing side. Pudong's Lujiazui area suits skyline views and newer hotels such as Jianguo HIDDEN Hotel — allow 20–30 minutes by metro to reach the Bund. Disney is further out in Pudong."},
    {"q": "What is the cheapest month to stay in Shanghai?",
     "a": "In our samples, January was cheapest: the ten picks averaged about $75 a night on January 13, against $81 on February 10 and $80 on March 10. The February sample falls right after Chinese New Year (February 6, 2027), when several hotels raised prices."},
    {"q": "Should I book on Agoda or Trip.com?",
     "a": "Compare both. The two sites draw from different room allotments and promotions, so the cheaper option changes by date and hotel. Every hotel review in this guide links to both — open them in two tabs and book whichever is lower."},
    {"q": "Do Shanghai hotels include breakfast?",
     "a": "Not always. Several hotels here sell room-only and breakfast-included rates side by side (JI Hotel and Central Hotel among them), so check the rate details before paying."},
]


def build_pillar() -> str:
    root = "../"
    # monthly city stats from the samples
    months = []
    for i, label in enumerate(["January", "February", "March"]):
        usds = [h["samples_usd"][i]["usd"] for h in HOTELS]
        cheapes = min(HOTELS, key=lambda h: h["samples_usd"][i]["usd"])
        pricies = max(HOTELS, key=lambda h: h["samples_usd"][i]["usd"])
        months.append({
            "label": label, "date": HOTELS[0]["samples"][i]["label"].replace("Wed, ", ""),
            "avg": round(sum(usds) / len(usds)), "cheapest": cheapes, "priciest": pricies,
            "cheap_usd": cheapes["samples_usd"][i]["usd"], "pricey_usd": pricies["samples_usd"][i]["usd"],
        })
    jan, feb, mar = months

    # Quick answers
    qa_cards = []
    for label, slug, note in QUICK_ANSWERS:
        h = BY_SLUG[slug]
        qa_cards.append(
            f'<a class="quick-card" href="{root}hotels/{h["slug"]}.html">'
            f'<span class="qlabel">{e(label)}</span>'
            f'<span class="qname">{e(h["short_name"])}</span>'
            f'<span class="qnote">{e(note)}</span>'
            f'<span class="qprice">{h["money"]} avg / night · score {h["score"]}</span></a>'
        )
    qa_html = "\n".join(qa_cards)

    # Area table
    area_rows = []
    for r in AREA_ROWS:
        picks = "<br>".join(
            f'<a href="{root}hotels/{s}.html">{e(BY_SLUG[s]["short_name"])}</a> — {BY_SLUG[s]["money"]}'
            for s in r["picks"]
        )
        area_rows.append(
            f'<tr id="area-{r["slug"]}"><td><b>{e(r["name"])}</b><br><span style="color:var(--muted);font-size:.8rem" lang="ko">{e(r["ko"])}</span></td>'
            f'<td>{e(r["best"])}</td><td>{e(r["metro"])}</td><td>{e(r["walk"])}</td>'
            f'<td class="hotel-cell">{picks}</td><td>{e(r["watch"])}</td></tr>'
        )
    area_table = (
        '<div class="table-wrap"><table>'
        "<thead><tr><th>Area</th><th>Best for</th><th>Metro</th><th>On foot from here</th>"
        "<th>Our picks</th><th>Watch out</th></tr></thead><tbody>"
        + "".join(area_rows) + "</tbody></table></div>"
    )

    # Overview table
    ov_rows = []
    for h in HOTELS:
        ov_rows.append(
            f'<tr><td class="num">{h["rank"]}</td>'
            f'<td class="hotel-cell"><b><a href="{root}hotels/{h["slug"]}.html">{e(h["short_name"])}</a></b>'
            f'<span>{e(h["best_for"])}</span></td>'
            f'<td>{e(h["area"])}</td>'
            f'<td class="num"><b>{h["money"]}</b><br><span style="color:var(--muted);font-size:.78rem">{krw(h["price_krw"])}</span></td>'
            f'<td class="num">{"${} flat".format(h["best_usd"]) if h["best_usd"] == h["worst_usd"] else "${}–${}".format(h["best_usd"], h["worst_usd"])}</td>'
            f'<td>{e(h["metro"]["station"])}<br><span style="color:var(--muted);font-size:.78rem">{h["metro"]["distance"]} · {h["metro"]["walk"]} walk</span></td>'
            f'<td class="num">{h["score"]}</td></tr>'
        )
    overview = (
        '<div class="table-wrap"><table>'
        "<thead><tr><th>#</th><th>Hotel</th><th>Area</th><th>Jan–Mar avg</th><th>Sampled range</th>"
        "<th>Nearest metro</th><th>Score</th></tr></thead><tbody>"
        + "".join(ov_rows) + "</tbody></table></div>"
    )

    # Pick list
    picks = []
    for h in HOTELS:
        picks.append(
            f'<div class="pick"><div class="num" aria-hidden="true">{h["rank"]}</div>'
            f'<div><h3><a href="{root}hotels/{h["slug"]}.html">{e(h["name"])}</a></h3>'
            f'<p class="pmeta">{e(h["area"])} · {e(h["metro"]["station"])} ({h["metro"]["distance"]}, {h["metro"]["walk"]} walk) · score {h["score"]}</p>'
            f'<p class="pblurb">{e(h["pillar_blurb"])}</p></div>'
            f'<div class="pright"><span class="pprice">{h["money"]} <small>avg / night</small></span>'
            f'<a class="plink" href="{root}hotels/{h["slug"]}.html">Read review →</a>'
            f'<span class="pmicro"><a href="{e(h["agoda_url"])}" target="_blank" rel="sponsored nofollow noopener">Agoda</a> · '
            f'<a href="{e(h["trip_url"])}" target="_blank" rel="sponsored nofollow noopener">Trip.com</a></span></div></div>'
        )
    picks_html = "\n".join(picks)

    # Budget tiers
    tiers = [
        ("Under $70", "Four picks", [h for h in HOTELS if h["usd"] < 70],
         "Four picks, two of them 4-star. Metropolo is the cheapest; Sushi Light Luxury is the one to choose if the Old City and the Bund are your priority."),
        ("$70–$100", "Four picks", [h for h in HOTELS if 70 <= h["usd"] < 100],
         "The sweet spot: new-build rooms in Pudong (Jianguo HIDDEN), a quiet 4-star on Nanjing Road (Yitel Premium), a clean chain by People's Square (JI Hotel) and the North Bund boutique (Treasury)."),
        ("$100 and up", "Two picks", [h for h in HOTELS if h["usd"] >= 100],
         "Pay more for space (Central Hotel's big rooms and gym) or for a 5-star with Disney and airport shuttles (Novotel Shanghai Clover)."),
    ]
    tier_html = []
    for title, sub, hs, note in tiers:
        items = "".join(
            f'<li><a href="{root}hotels/{h["slug"]}.html">{e(h["short_name"])}</a><b>{h["money"]}</b></li>'
            for h in sorted(hs, key=lambda x: x["usd"])
        )
        tier_html.append(
            f'<div class="tier"><h3>{e(title)}</h3><p class="tier-sub">{e(sub)}</p><ul>{items}</ul>'
            f'<p class="note" style="margin:12px 0 0;font-size:.84rem;color:var(--muted);line-height:1.55">{e(note)}</p></div>'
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
        "<thead><tr><th>Sampled weekday</th><th>Average of the 10 picks</th><th>Cheapest pick</th><th>Priciest pick</th></tr></thead>"
        f"<tbody>{month_rows}</tbody></table></div>"
    )

    # Related guidance
    faq_block = faq_html([{"q": f["q"], "a": f["a"]} for f in PILLAR_FAQ])

    hero = (
        f'<figure class="hero-figure"><img src="../{HERO_IMAGE}" width="1200" height="900" '
        f'alt="{e(HERO_ALT)}">{photo_credit(HERO_PHOTO)}</figure>'
    )

    main = f"""
<header class="article-head">
  <nav class="breadcrumb" aria-label="Breadcrumb">
    <a href="../index.html">Home</a><span class="sep" aria-hidden="true">›</span>
    <span aria-current="page">Shanghai guide</span>
  </nav>
  <p class="kicker">Shanghai · Budget hotel guide · 2027</p>
  <h1>Where to Stay in Shanghai on a Budget (2027): Best Areas &amp; 10 Tested Picks Under $150</h1>
  <p class="article-dek">Nine neighbourhoods, ten hotels, one question: where do you sleep so that Yu Garden, Nanjing Road and the Bund are a walk away — without paying more than $150 a night?</p>
  <p class="article-meta">
    <span>By <b>{e(SITE["author"])}</b></span>
    <span>Updated <b>December 26, 2026</b></span>
    <span>12 min read</span>
  </p>
  {disclosure_box()}
</header>

<div class="wrap wrap-article">
  {hero}

  <nav class="toc" aria-label="On this page">
    <strong>On this page</strong>
    <ol>
      <li><a href="#quick-answers">Quick answers</a></li>
      <li><a href="#areas">Best areas to stay in Shanghai</a></li>
      <li><a href="#picks">The 10 picks at a glance</a></li>
      <li><a href="#by-budget">Where to stay by budget</a></li>
      <li><a href="#prices">Winter prices &amp; when to go</a></li>
      <li><a href="#how-we-picked">How we picked</a></li>
      <li><a href="#faq">FAQ</a></li>
    </ol>
  </nav>

  <div class="prose">
    <p class="lead-para">Shanghai is the kind of city where the hotel you pick decides how your days flow. Stay in the wrong neighbourhood and half your trip disappears into taxis and metro transfers. Stay in the right one and Yu Garden's lanterns, Nanjing Road's neon and the Bund's skyline are all a walk apart.</p>
    <p>We compared ten hotels across nine areas — from the Old City to Shanghai Disney Resort — using real winter prices: the average of weekday samples on January 13, February 10 and March 10, 2027, taxes included. All ten average between ${min(h["usd"] for h in HOTELS)} and ${max(h["usd"] for h in HOTELS)} a night, and every one is well under $150. We also checked how far each hotel really is from the nearest metro station, and what recent guests actually complain about.</p>

    <h2 id="quick-answers">Quick answers</h2>
    {qa_html}

    <h2 id="areas">The best areas to stay in Shanghai (compared)</h2>
    <p><strong>Short answer:</strong> for a first trip, stay around <strong>Yuyuan Garden &amp; Old City</strong> or <strong>Nanjing Road</strong>. For a quieter, café-heavy stay pick <strong>Xintiandi &amp; Tianzifang</strong> or <strong>Huaihai Road</strong>. For skyline views and new builds, cross the river to <strong>Lujiazui</strong>. For Disney, look only at the <strong>Disney Resort</strong> area. Here is how the nine neighbourhoods in this guide compare.</p>
    {area_table}
    <p class="note">Distances are walking distances from the listing data of each hotel (December 2026). Metro line numbers follow the Shanghai Metro map.</p>

    <h3>Which area should you pick?</h3>
    <ul>
      <li><strong>First time in Shanghai:</strong> Yuyuan Garden &amp; Old City or Nanjing Road — the classic sights are walkable and Lines 2, 10 and 14 connect you to everything else.</li>
      <li><strong>Couples:</strong> North Bund for river-view rooms, or Xintiandi &amp; Tianzifang for cafés and bars in the evening.</li>
      <li><strong>Families with kids:</strong> the Disney Resort area (free shuttles, pool) — or People's Square if you're sightseeing in the city all day.</li>
      <li><strong>Three nights or more:</strong> Huaihai Road &amp; Jing'an is calmer, leafier and priced by the night for longer stays.</li>
      <li><strong>Late flight or early departure:</strong> Hongqiao Airport (SHA) — 10–15 minutes by car from the terminal.</li>
    </ul>

    <h2 id="picks">The 10 picks at a glance (all under $150)</h2>
    <p>Prices below are the <strong>January–March 2027 weekday average</strong>, taxes included. “Sampled range” shows the cheapest and priciest of the three dates we checked (Jan 13, Feb 10 and Mar 10, 2027). USD amounts are rounded from Korean won at ₩{USD_KRW:,} per dollar (December 25, 2026).</p>
    {overview}
    <p class="note">Rates change daily — use the booking links in each review for today's price.</p>

    <h3>The 10 hotels in detail</h3>
    <div class="pick-list">
{picks_html}
    </div>

    <h2 id="by-budget">Where to stay in Shanghai by budget</h2>
    {tier_grid}

    <h2 id="prices">What Shanghai hotels cost in winter (Jan–Mar 2027)</h2>
    <p>Across our ten picks, winter weekdays averaged about <strong>{money(jan["avg"])} in January</strong>, <strong>{money(feb["avg"])} in February</strong> and <strong>{money(mar["avg"])} in March</strong>. January came out cheapest. The February 10 sample falls right after Chinese New Year (February 6, 2027), and that week several hotels raised prices: Sushi Light Luxury jumped from $57 to $87 and Jianguo HIDDEN from $59 to $86. If your dates are fixed over the holiday, book earlier; if they are flexible, late January and early March looked calmer.</p>
    {month_table}

    <h3>Booking tips before you pay</h3>
    <ul>
      <li><strong>Compare both sites.</strong> Agoda and Trip.com often show different prices for the same room on the same night — open both in two tabs and book the lower one.</li>
      <li><strong>Check the room type, not just the price.</strong> Cheap categories can be windowless (Sushi Light Luxury) or compact (Metropolo); book the room you actually want.</li>
      <li><strong>Read the check-in time.</strong> Most hotels here start check-in at 14:00, but Jianguo and JI Hotel start at 16:00, and the North Bund boutique at 15:00.</li>
      <li><strong>Ask about breakfast.</strong> Several hotels sell room-only and breakfast-included rates side by side.</li>
    </ul>

    <h2 id="how-we-picked">How we picked (and what we don't do)</h2>
    <p>We don't accept free stays or paid placements — no hotel pays to be on this list. Here's the method behind every pick:</p>
    <ol>
      <li><strong>Winter rates, sampled.</strong> For each hotel we recorded weekday nightly prices on January 13, February 10 and March 10, 2027 (checked in December 2026, taxes included) and averaged them. USD figures use ₩{USD_KRW:,} per $1 (December 25, 2026) and are rounded.</li>
      <li><strong>Metro walk times from map data.</strong> Every pick is within about a 12-minute walk of a metro station — except The Yard (17 minutes), which is an airport hotel and labelled as one.</li>
      <li><strong>Guest feedback, read critically.</strong> Guest scores and review counts come from Trip.com (December 2026). Every review names the weak points, from windowless rooms to thin walls.</li>
      <li><strong>Area by area.</strong> We compare nine neighbourhoods so you can choose a base before you choose a hotel.</li>
    </ol>
    <p>The word “tested” in the title means each stay was checked against live listings, guest reviews, map distances and real 2027 winter rates — not that we slept in all ten beds. When we haven't stayed somewhere ourselves, we don't pretend we have.</p>

    <h2 id="faq">Shanghai hotel FAQ</h2>
    {faq_block}

    {disclosure_box()}
  </div>
</div>
"""

    article = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": "Where to Stay in Shanghai on a Budget (2027): Best Areas & 10 Tested Picks Under $150",
        "description": "Nine Shanghai neighbourhoods and 10 winter-checked hotels from $50 to $116 a night, with metro walk times, check-in times and honest downsides.",
        "datePublished": UPDATED,
        "dateModified": UPDATED,
        "author": ORG_LD,
        "publisher": ORG_LD,
        "image": BASE_URL + "/" + HERO_IMAGE,
        "mainEntityOfPage": BASE_URL + PILLAR_PATH,
        "inLanguage": "en",
    }
    crumbs = breadcrumb_ld([("Home", "/"), ("Shanghai hotel guide", PILLAR_PATH)])
    itemlist = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": "10 budget hotels in Shanghai (2027)",
        "itemListElement": [
            {"@type": "ListItem", "position": h["rank"], "name": h["name"], "url": BASE_URL + h["url"]}
            for h in HOTELS
        ],
    }

    return page_shell(
        title="Where to Stay in Shanghai on a Budget (2027): 10 Best Hotels Under $150",
        desc="Where to stay in Shanghai on a budget (2027): 9 areas and 10 winter-checked hotels from $50 to $116 a night — metro walk times, check-in times, honest downsides.",
        canonical_path=PILLAR_PATH, root=root, main_html=main, current="guide",
        jsonld_blocks=[article, crumbs, faq_ld(PILLAR_FAQ), itemlist],
        og_type="article", og_image=HERO_IMAGE,
    )


# --------------------------------------------------------------------------
# Hotel review pages
# --------------------------------------------------------------------------


def build_hotel(h: dict) -> str:
    root = "../"
    img = image_for(h, root)
    cover_info = h.get("cover") or {}
    if img.endswith(".svg"):
        hero_alt = f"{h['short_name']} — cover illustration"
        hero_credit = ""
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
    sample_rows = "".join(
        f'<tr><td>{e(s["label"])}, 2027</td><td class="num">{krw(s["krw"])}</td><td class="num"><b>{money(s["usd"])}</b></td></tr>'
        for s in h["samples_usd"]
    )
    highlights = "".join(f"<li>{e(x)}</li>" for x in h["highlights"])
    downsides = "".join(f"<li>{e(x)}</li>" for x in h["downsides"])
    who_for = "".join(f"<li>{e(x)}</li>" for x in h["who_for"])
    who_not = "".join(f"<li>{e(x)}</li>" for x in h["who_not"])
    rooms_html = "".join(f"<p>{e(p)}</p>" for p in h["rooms"])
    faq_block = faq_html(h["faq"])

    # related: pick 3 (rank neighbours)
    idx = HOTELS.index(h)
    rel = []
    for off in (1, 2, 3, -1, -2):
        cand = HOTELS[(idx + off) % len(HOTELS)]
        if cand is not h and cand not in rel:
            rel.append(cand)
        if len(rel) == 3:
            break
    related = "".join(
        f'<a class="mini-card" href="{root}hotels/{r["slug"]}.html">'
        f'<span class="m-area">{e(r["area"])}</span>'
        f'<span class="m-name">{e(r["short_name"])}</span>'
        f'<span class="m-price">{r["money"]} avg / night · score {r["score"]}</span>'
        f'<span class="m-more">Read review →</span></a>'
        for r in rel
    )

    metro_line = f'{e(h["metro"]["station"])} Station ({e(h["metro"]["lines"])})'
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

    main = f"""
<header class="article-head">
  <nav class="breadcrumb" aria-label="Breadcrumb">
    <a href="../index.html">Home</a><span class="sep" aria-hidden="true">›</span>
    <a href="../pillars/{PILLAR_SLUG}.html">Shanghai guide</a><span class="sep" aria-hidden="true">›</span>
    <span aria-current="page">{e(h["short_name"])}</span>
  </nav>
  <p class="kicker">{e(h["kicker"])}</p>
  <h1>{e(h["h1"])}</h1>
  <p class="article-dek">{e(h["dek"])}</p>
  <p class="article-meta">
    <span>By <b>{e(SITE["author"])}</b></span>
    <span>Updated <b>December 26, 2026</b></span>
    <span>{read_min} min read</span>
    <span>Rank <b>#{h["rank"]} of {len(HOTELS)}</b></span>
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
    <div class="fact"><span class="k">Nearest metro</span><span class="v">{metro_line}<small>{e(h["metro"]["distance"])} · about {e(h["metro"]["walk"])} walk</small></span></div>
    <div class="fact"><span class="k">Check-in / check-out</span><span class="v">{e(h["checkin"])} / {e(h["checkout"])}<small>Local time (China Standard Time)</small></span></div>
    <div class="fact"><span class="k">Address</span><span class="v">{e(h["address"])}<small lang="zh">{e(h["address_cn"])}</small></span></div>
    <div class="fact"><span class="k">Guest score</span><span class="v">{h["score"]} / 10<small>{h["reviews"]:,} Trip.com reviews · Dec 2026</small></span></div>
  </section>

  {cta_block}

  <div class="prose">
    <h2 id="why">Why stay at {e(h["short_name"])}</h2>
    <p class="lead-para">{e(h["verdict"])}</p>
    <ul class="check-list">{highlights}</ul>

    <h2 id="rooms">The rooms &amp; the building</h2>
    {rooms_html}

    <h2 id="location">Location: what's within walking distance</h2>
    <p><strong>{metro_line}</strong> is about {e(h["metro"]["distance"])} from the door — roughly {e(h["metro"]["walk"])} on foot. The hotel sits in <strong>{e(h["area"])}</strong> at {h["coords"][0]:.4f}, {h["coords"][1]:.4f}.</p>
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
    <p>The January–March weekday average is <strong>{h["money"]} a night</strong> ({krw(h["price_krw"])}, taxes included). Here are the three weekday samples behind that number, converted at ₩{USD_KRW:,} per US dollar (December 25, 2026):</p>
    <div class="table-wrap compact"><table>
      <thead><tr><th>Check-in date</th><th class="num">KRW / night</th><th class="num">USD (approx.)</th></tr></thead>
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
    <h2>More budget stays in Shanghai</h2>
    <div class="related-grid">{related}</div>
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
                "streetAddress": h["address"].split(", Huangpu")[0].split(", Pudong")[0].split(", Hongkou")[0].split(", Minhang")[0],
                "addressLocality": "Shanghai",
                "addressCountry": "CN",
            },
            "geo": {"@type": "GeoCoordinates", "latitude": h["coords"][0], "longitude": h["coords"][1]},
        },
    }
    crumbs = breadcrumb_ld([
        ("Home", "/"),
        ("Shanghai hotel guide", PILLAR_PATH),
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


def build_about() -> str:
    root = ""
    contact = SITE.get("contactEmail") or ""
    contact_html = (
        f'<p>Questions, corrections or partnership notes: <a href="mailto:{e(contact)}">{e(contact)}</a></p>'
        if contact else ""
    )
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
    <p>{e(SITE_NAME)} is a small, independent travel blog. We publish one guide per city: a comparison of neighbourhoods, plus detailed reviews of a short list of value hotels. Every review shows the winter weekday price, the real distance to the nearest metro station, check-in and check-out times, guest scores — and the downsides.</p>

    <h2>How we research</h2>
    <ul>
      <li><strong>Prices:</strong> weekday nightly rates sampled for three dates in each season, taxes included, then averaged. USD figures are rounded conversions of the local-currency price at the rate printed on each page.</li>
      <li><strong>Distances:</strong> walking distances and times from the hotel listing data (checked December 2026).</li>
      <li><strong>Guest scores:</strong> taken from Trip.com listings (December 2026) and quoted with review counts.</li>
      <li><strong>Downsides:</strong> summarised from recent guest reviews and listing details. When something is a common complaint, we say so.</li>
    </ul>
    <p>We do not accept free stays or payment for placement. If we ever take sponsored content, it will be labelled clearly at the top of the page.</p>

    <h2 id="photos">Photos</h2>
    <p>City and hotel photos on this site are illustrative stock photos from Pexels, used under the <a href="https://www.pexels.com/license/" target="_blank" rel="noopener">Pexels License</a>, which allows free commercial use. Each photo is credited under the image with its photographer's name. Unless the caption says otherwise, a photo shows the neighbourhood, a landmark or a typical room — it is not a photograph of the specific hotel being reviewed.</p>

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
        desc="How Asia Budget Stays researches hotels: sampled winter rates, real metro walk times, guest scores and honest downsides. Affiliate disclosure and privacy.",
        canonical_path="/about.html", root=root, main_html=main, current="about",
        jsonld_blocks=[about_ld],
    )


def build_404() -> str:
    root = ""
    main = """
<div class="center-page">
  <p class="eyebrow">404</p>
  <h1>That page took a wrong turn.</h1>
  <p>The link is broken or the page has moved. Start from the Shanghai hotel guide instead.</p>
  <p><a class="btn btn-primary" href="index.html">Back to the home page</a></p>
</div>
"""
    html_ = page_shell(
        title="Page not found — Asia Budget Stays",
        desc="The page you were looking for could not be found.",
        canonical_path="/404.html", root=root, main_html=main, current="",
    )
    # 404 should not be indexed
    return html_.replace('<meta name="robots" content="index, follow, max-image-preview:large">',
                         '<meta name="robots" content="noindex, follow">')


# --------------------------------------------------------------------------
# SVG artwork (original, copyright-free placeholders)
# --------------------------------------------------------------------------

PALETTES = {
    1: ("#6f1d1b", "#d35400", "#3b0f0e"),   # Yuyuan — lantern dusk
    2: ("#1f2b4d", "#3f6fb5", "#101a33"),   # Nanjing Rd — blue hour
    3: ("#16323f", "#2f7f9d", "#0a1c26"),   # People's Sq — river teal
    4: ("#1e3f38", "#2a8c7f", "#0d2420"),   # People's Sq alt — jade
    5: ("#3a1d4f", "#a4528a", "#23102f"),   # North Bund — plum
    6: ("#4d2a17", "#dd8a3c", "#2c160b"),   # Xintiandi — amber
    7: ("#2c451d", "#7aa64e", "#16260c"),   # Huaihai — leafy
    8: ("#0d3450", "#2c7fb8", "#061b2b"),   # Lujiazui — skyline blue
    9: ("#493817", "#b58b3e", "#2a1f0b"),   # Hongqiao — sand
    10: ("#1c2566", "#5b6ee0", "#0d1238"),  # Disney — magic indigo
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
        # a few lit windows
        for _ in range(rnd.randint(0, 3)):
            wx = x + rnd.randint(6, max(7, w - 16))
            wy = H - h + rnd.randint(10, max(12, h - 22))
            rects.append(f'<rect x="{wx}" y="{wy}" width="7" height="9" opacity="0.35"/>')
        x += w + rnd.randint(2, 16)
    return "".join(rects)


def _pearl_tower(x: int, base_y: int, height: int, fill: str) -> str:
    """A simplified Oriental Pearl Tower silhouette (spheres + spire)."""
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
    rnd = random.Random(h["rank"] * 7919)
    sx, sy, sr = 945 + rnd.randint(-60, 30), 190 + rnd.randint(-25, 25), 118
    horizon = 520
    skyline = _skyline(h["rank"] * 131 + 7, W, horizon + 160, 90, 300)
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
    area_line = f"Shanghai · {h['area']} · Jan–Mar avg"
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
  <text x="64" y="84" font-family="system-ui, -apple-system, 'Segoe UI', Arial, sans-serif" font-size="22" font-weight="700" letter-spacing="3" fill="#ffffff" opacity="0.9">{html.escape(h['area'].upper())}</text>
  <text x="1136" y="84" text-anchor="end" font-family="system-ui, -apple-system, 'Segoe UI', Arial, sans-serif" font-size="22" font-weight="700" letter-spacing="3" fill="#ffffff" opacity="0.9">NO. {h['rank']:02d} / {len(HOTELS):02d}</text>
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
  <g stroke="#f2b26b" stroke-linecap="round" opacity="0.35">
    <line x1="820" y1="700" x2="960" y2="700" stroke-width="5"/>
    <line x1="840" y1="730" x2="940" y2="730" stroke-width="4"/>
    <line x1="860" y1="760" x2="920" y2="760" stroke-width="3"/>
    <line x1="180" y1="712" x2="420" y2="712" stroke-width="4" opacity="0.6"/>
    <line x1="240" y1="748" x2="520" y2="748" stroke-width="3"/>
    <line x1="520" y1="792" x2="760" y2="792" stroke-width="3" opacity="0.7"/>
    <line x1="120" y1="824" x2="360" y2="824" stroke-width="3" opacity="0.5"/>
    <line x1="700" y1="842" x2="980" y2="842" stroke-width="2" opacity="0.5"/>
  </g>
  <g fill="#ffffff" opacity="0.7">
    <circle cx="150" cy="180" r="2.5"/><circle cx="420" cy="110" r="2"/><circle cx="560" cy="210" r="2.2"/>
    <circle cx="1040" cy="150" r="2"/><circle cx="720" cy="90" r="2.4"/><circle cx="240" cy="260" r="1.8"/>
  </g>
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

PILLAR_PIN = {
    "id": "pillar-shanghai-where-to-stay",
    "type": "pillar",
    "title": "Where to Stay in Shanghai on a Budget (2027): 10 Best Hotels Under $150",
    "description": "Planning a budget trip to Shanghai? Compare 9 neighborhoods — Yuyuan Garden, Nanjing Road, People's Square, Xintiandi, Lujiazui, North Bund, Disneyland and more — plus 10 researched hotels from $50 to $116 a night. Real metro walk times, check-in times, honest downsides and Jan–Mar 2027 weekday prices. Save this Shanghai hotel guide before you book!",
    "board": "Shanghai Travel Guide – Budget Hotels",
    "angle": "Full city guide (pillar)",
    "keywords": ["where to stay in shanghai", "shanghai on a budget", "shanghai hotels 2027",
                 "shanghai neighborhoods", "shanghai travel guide", "budget hotels shanghai"],
}


def pinterest_pins() -> dict:
    pins = []
    pillar_pin = dict(PILLAR_PIN)
    pillar_pin.update({
        "url": BASE_URL + PILLAR_PATH,
        "url_path": PILLAR_PATH,
        "image": "images/pins/pillar-shanghai-where-to-stay.jpg",
    })
    pins.append(pillar_pin)
    for h in HOTELS:
        p = h["pinterest"]
        pins.append({
            "id": f"hotel-{h['rank']:02d}-{h['slug']}",
            "type": "hotel",
            "hotel_slug": h["slug"],
            "hotel_name": h["name"],
            "title": p["title"],
            "description": p["description"],
            "board": p["board"],
            "angle": p.get("angle", ""),
            "keywords": [h["area"].lower(), h["metro"]["station"].lower(), "shanghai hotel",
                         "budget hotel shanghai", h["short_name"].lower()],
            "url": BASE_URL + h["url"],
            "url_path": h["url"],
            "image": f"images/pins/hotel-{h['rank']:02d}-{h['slug']}.jpg",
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

    return f"""# Pinterest 핀 세트 — Shanghai (2027)

생성일: {data['generated_at']} · 총 핀 {len(data['pins'])}개 (필라 1 + 호텔 10) · 사이트: {data['site']}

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

1. **계정·보드 먼저:** Pinterest 비즈니스 계정으로 전환 → 위 보드 5개를 만듭니다. 보드 설명에 "Where to stay in Shanghai on a budget, 2027 prices, metro walk times" 같은 키워드 문장을 넣어 주세요.
2. **업로드 순서:** 1~2주차에 핀 1(필라 글) → 핀 2~6(호텔 1~5번) → 3~4주차에 나머지. 하루 1~2개, 주 3~5개가 안전합니다.
3. **링크는 반드시 내 블로그 글:** 핀에 아고다·트립닷컴 제휴 링크를 직접 넣지 말고, 위 `url`(내 글)만 연결합니다. (Pinterest는 리다이렉트·단축 URL을 차단할 수 있고, 제휴 링크는 글 본문을 거쳐야 추적이 깔끔합니다.)
4. **제목·설명은 그대로 붙여넣기:** 제목은 100자, 설명은 500자 이내로 검증된 값입니다. 설명 끝의 해시태그는 그대로 둬도 됩니다.
5. **핀 3개 이상 돌리기:** 반응이 좋은 글은 같은 URL로 다른 이미지·문구(가격형 "From $50", 비교형 "Agoda vs Trip.com")를 만들어 추가 핀을 올리면 좋습니다. 첫 2주는 1글 1핀으로 시작해도 됩니다.
6. **리치 핀(Rich Pins):** 도메인 인증 후 켜면 글 제목·설명이 자동으로 핀에 붙습니다. (GitHub Pages 도메인 `{SITE['githubUser']}.github.io` 인증 필요)
7. **글자수 확인:** 수정할 때는 `python3 tools/build.py`를 다시 실행하세요. 100자·500자를 넘으면 빌드가 에러로 멈춥니다.

## 핀별 상세 (복사용)

{details}
"""


# --------------------------------------------------------------------------
# Sitemap, robots
# --------------------------------------------------------------------------


def build_sitemap() -> str:
    urls = [
        ("/", "1.0", "weekly"),
        (PILLAR_PATH, "0.9", "weekly"),
    ]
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
    write(f"pillars/{PILLAR_SLUG}.html", build_pillar())
    for h in HOTELS:
        write(f"hotels/{h['slug']}.html", build_hotel(h))
    write("about.html", build_about())
    write("404.html", build_404())
    write("sitemap.xml", build_sitemap())
    write("robots.txt", build_robots())
    write(".nojekyll", "")

    # Images
    for h in HOTELS:
        write(f"images/hotels/{h['slug']}/cover.svg", cover_svg(h))
    write("images/hero-shanghai.svg", hero_svg())
    write("assets/img/favicon.svg", FAVICON_SVG)
    write("assets/img/logo.svg", LOGO_SVG)

    # Pinterest
    pins = pinterest_pins()
    write("pinterest-pins.json", json.dumps(pins, ensure_ascii=False, indent=2) + "\n")
    write("pinterest-guide.md", pinterest_guide(pins))

    # Optional: real pin images are generated by tools/make_pins.py (PIL), run separately.

    # ---- Validation ----
    errors = []
    for pin in pins["pins"]:
        if pin["title_length"] > 100:
            errors.append(f"Pinterest title too long ({pin['title_length']}): {pin['id']}")
        if pin["description_length"] > 500:
            errors.append(f"Pinterest description too long ({pin['description_length']}): {pin['id']}")
    for h in HOTELS:
        for key in ("trip_url", "agoda_url"):
            u = h[key]
            if key == "trip_url":
                for need in [f"Allianceid={AFF['trip']['allianceId']}", f"SID={AFF['trip']['sid']}",
                             "locale=en-US", "curr=USD", h["trip_ad_id"]]:
                    if need not in u:
                        errors.append(f"{h['slug']} trip_url missing {need}")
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
    except Exception:  # Pillow is optional — dimension checks are skipped without it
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

    if HERO_PHOTO:
        for key in ("file", "alt", "photographer", "source_url"):
            if not HERO_PHOTO.get(key):
                errors.append(f"heroPhoto.{key} missing in site.config.json")
        _check_photo("heroPhoto", BASE / HERO_PHOTO.get("file", "images/hero-shanghai.jpg"), 4 / 3)
    for h in HOTELS:
        cover = h.get("cover") or {}
        if not cover:
            continue
        for key in ("file", "alt", "photographer", "source_url"):
            if not cover.get(key):
                errors.append(f"{h['slug']}: cover.{key} missing in data/hotels/{h['slug']}.json")
        _check_photo(h["slug"], BASE / "images" / "hotels" / h["slug"] / cover.get("file", "cover.jpg"), 16 / 9)

    # Internal link check on every generated HTML file
    html_files = ["index.html", f"pillars/{PILLAR_SLUG}.html", "about.html", "404.html"] + [
        f"hotels/{h['slug']}.html" for h in HOTELS
    ]
    link_re = re.compile(r'(?:href|src)="([^"#][^"]*)"')
    for rel in html_files:
        text = (BASE / rel).read_text(encoding="utf-8")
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
    if GA4_ID and not re.fullmatch(r"G-[A-Z0-9]{4,}", GA4_ID):
        errors.append(f"site.ga4MeasurementId is not a GA4 measurement ID: {GA4_ID!r}")

    print(f"Built {len(html_files)} pages, {len(HOTELS)} covers, {len(pins['pins'])} Pinterest pins.")
    print(f"FX: 1 USD = {USD_KRW:,} KRW (as of {FX['asOf']})")
    print(f"Affiliate: Trip Allianceid={AFF['trip']['allianceId']} SID={AFF['trip']['sid']} · Agoda cid={AFF['agoda']['cid']}")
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
