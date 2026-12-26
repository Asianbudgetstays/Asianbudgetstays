#!/usr/bin/env python3
"""
Ingest the sourced city-hotel data (Seoul, Jeju, Busan, Singapore) and the
Shanghai real hotel photos into the Asia Budget Stays data layout.

Usage (from the en-travel-blog folder):
    python3 tools/ingest_cities.py [--src ../../city-hotels]

Inputs
  <src>/shanghai-photos/photos.json + images/*.jpg     -> Shanghai hotel covers
  <src>/{seoul,jeju,busan,singapore}/hotels.json       -> data/cities/<city>.json
                                                          data/hotels/<slug>.json
  <src>/{seoul,jeju,busan,singapore}/images/*.jpg      -> images/hotels/<slug>/cover.jpg
                                                          images/hero-<city>.jpg

Outputs (all inside the en-travel-blog repo)
  data/cities/<city>.json     5 files (Shanghai + 4 new cities): city metadata,
                              heroPhoto credit and the pillar-guide content.
  data/hotels/<slug>.json     42 files (10 Shanghai updated in place, 32 new):
                              each with "city", "area_short", "address_local",
                              normalised "metro"/"transit" block and "cover".
  images/hero-<city>.jpg      1200x900 (4:3) city hero photos (Shanghai kept as is)
  images/hotels/<slug>/cover.jpg  1200x675 (16:9) real hotel photos for all 42

This script is idempotent: run it again and it rewrites the same files.
After it, run `python3 tools/build.py` to regenerate the site.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

from PIL import Image

BASE = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_SRC = BASE.parent / "city-hotels"

USD_KRW = 1333

# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------


def read_json(p: pathlib.Path):
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(p: pathlib.Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def save_crop(src: pathlib.Path, dst: pathlib.Path, ratio: float, width: int = 1200,
              quality: int = 84) -> tuple[int, int]:
    """Center-crop src to the target width/height ratio, resize to `width`, save JPEG."""
    im = Image.open(src).convert("RGB")
    w, h = im.size
    if w / h > ratio:
        new_w = int(round(h * ratio))
        left = (w - new_w) // 2
        im = im.crop((left, 0, left + new_w, h))
    elif w / h < ratio:
        new_h = int(round(w / ratio))
        top = (h - new_h) // 2
        im = im.crop((0, top, w, top + new_h))
    im = im.resize((width, int(round(width / ratio))), Image.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, "JPEG", quality=quality, optimize=True, progressive=True)
    return im.size


def first_int(text: str) -> int:
    import re
    m = re.search(r"\d+", str(text))
    return int(m.group()) if m else 0


def usd(krw_value: int) -> int:
    return round(krw_value / USD_KRW)


def usd_range(samples: list[dict]) -> tuple[int, int]:
    vals = [usd(s["krw"]) for s in samples]
    return min(vals), max(vals)


def monthly_stats(hotels: list[dict]) -> list[dict]:
    out = []
    for i, label in enumerate(["January", "February", "March"]):
        usds = [usd(h["samples"][i]["krw"]) for h in hotels]
        cheapest = min(hotels, key=lambda h: h["samples"][i]["krw"])
        priciest = max(hotels, key=lambda h: h["samples"][i]["krw"])
        out.append({
            "label": label,
            "date": hotels[0]["samples"][i]["label"].replace("Wed, ", ""),
            "avg": round(sum(usds) / len(usds)),
            "cheapest": cheapest["slug"], "cheap_usd": usd(cheapest["samples"][i]["krw"]),
            "priciest": priciest["slug"], "pricey_usd": usd(priciest["samples"][i]["krw"]),
        })
    return out


# --------------------------------------------------------------------------
# Per-city authored content (pillar guide copy, labels, area notes)
# --------------------------------------------------------------------------

# Korean / local-script names for area slugs (shown next to the English name).
AREA_LOCAL = {
    "shanghai": {
        "yuyuan": "예원", "nanjing-road": "난징동루", "people-square": "인민광장",
        "xintiandi": "신천지·톈쯔팡", "huaihai-road": "화이하이루·징안", "lujiazui": "루자쭈이",
        "north-bund": "북외탄", "hongqiao": "홍차오공항", "disney": "디즈니랜드",
    },
    "seoul": {
        "myeongdong": "명동", "euljiro-sewoon": "을지로·세운", "dongdaemun": "동대문",
        "insadong": "종로·인사동", "hongdae": "홍대·마포", "gangnam": "강남·역삼",
        "seoul-station": "서울역·남대문", "itaewon": "이태원·용산",
    },
    "jeju": {
        "tapdong": "탑동·동문시장", "yeondong": "연동·노형", "jeju-airport": "공항·도령로",
        "hamdeok": "함덕", "seongsan": "성산·우도", "aewol": "애월",
        "jungmun": "중문관광단지", "seogwipo-old-town": "서귀포 구도심",
    },
    "busan": {
        "haeundae": "해운대", "gwangalli": "광안리", "seomyeon": "서면",
        "busan-station": "부산역", "nampo": "남포동·영도",
    },
    "singapore": {},
}

AREA_SHORT = {
    "jeju": {
        "tapdong": "Tapdong & Dongmun", "yeondong": "Yeondong & Nohyeong",
        "jeju-airport": "Jeju Airport", "hamdeok": "Hamdeok Beach",
        "seongsan": "Seongsan & Udo", "aewol": "Aewol Coast",
        "jungmun": "Jungmun", "seogwipo-old-town": "Seogwipo Old Town",
    },
}

# Jeju has no subway: synthesise a "metro"-shaped transit block for the shared
# templates (station / lines / distance / walk) from each hotel's transport note.
JEJU_TRANSIT = {
    "hotel-whistlelark-jeju": {
        "station": "Tapdong / Jungang-ro bus stops", "lines": "Local & airport buses",
        "distance": "3.4 km to CJU airport", "walk": "10–15 min by car",
    },
    "jeju-bolton-hotel": {
        "station": "Yeondong 4-gil bus stops", "lines": "Local buses",
        "distance": "2.4 km to CJU airport", "walk": "about 10 min by car",
    },
    "lotte-city-hotel-jeju-airport": {
        "station": "Doryeong-ro bus stops", "lines": "Local buses",
        "distance": "1.8 km to CJU airport", "walk": "5–10 min by car",
    },
    "hamdeok-beach-stay-jeju": {
        "station": "Johamhaean-ro bus stop", "lines": "Buses 201 / 301",
        "distance": "16.3 km to CJU airport", "walk": "25–30 min by car",
    },
    "co-op-city-hotel-seongsan": {
        "station": "Seongsan Jungang-ro bus stop", "lines": "Express & coastal buses 101 / 201",
        "distance": "41 km to CJU airport", "walk": "70–90 min by car",
    },
    "dyne-oceano-hotel": {
        "station": "Aewolhaean-ro bus stop", "lines": "Bus 202 (coastal)",
        "distance": "13.1 km to CJU airport", "walk": "20–25 min by car",
    },
    "bloom-jeju-hotel": {
        "station": "Jungmun bus stop", "lines": "Airport limousine 600",
        "distance": "29.5 km to CJU airport", "walk": "50–60 min by car",
    },
    "hotel-bridge-seogwipo": {
        "station": "Seogwipo intercity bus stops", "lines": "Airport limousine 600",
        "distance": "29.9 km to CJU airport", "walk": "50–60 min by car",
    },
}

# --------------------------------------------------------------------------
# City pillar content
# --------------------------------------------------------------------------

SHANGHAI_PILLAR = {
    "title": "Where to Stay in Shanghai on a Budget (2027): 10 Best Hotels Under $150",
    "metaDescription": "Where to stay in Shanghai on a budget (2027): 9 areas and 10 winter-checked hotels from $50 to $116 a night — metro walk times, check-in times, honest downsides.",
    "kicker": "Shanghai · Budget hotel guide · 2027",
    "h1": "Where to Stay in Shanghai on a Budget (2027): Best Areas & 10 Tested Picks Under $150",
    "dek": "Nine neighbourhoods, ten hotels, one question: where do you sleep so that Yu Garden, Nanjing Road and the Bund are a walk away — without paying more than $150 a night?",
    "lead": [
        "Shanghai is the kind of city where the hotel you pick decides how your days flow. Stay in the wrong neighbourhood and half your trip disappears into taxis and metro transfers. Stay in the right one and Yu Garden's lanterns, Nanjing Road's neon and the Bund's skyline are all a walk apart.",
        "We compared ten hotels across nine areas — from the Old City to Shanghai Disney Resort — using real winter prices: the average of weekday samples on January 13, February 10 and March 10, 2027, taxes included. All ten average between {min} and {max} a night, and every one is well under $150. We also checked how far each hotel really is from the nearest metro station, and what recent guests actually complain about.",
    ],
    "quickAnswers": [
        {"label": "Best overall", "slug": "sushi-light-luxury-hotel", "note": "Old City base: Yu Garden 250 m, metro in 3 minutes."},
        {"label": "Cheapest pick", "slug": "jinjiang-metropolo-xintiandi", "note": "Flat $50 winter rate in a quiet 4-star near Tianzifang."},
        {"label": "Best 4-star value", "slug": "yitel-premium-nanjingdonglu", "note": "410 m from Nanjing Road Pedestrian Street."},
        {"label": "Best for couples", "slug": "bund-riverside-treasury-hotel", "note": "River-view rooms in a photogenic North Bund building."},
        {"label": "Best for families & Disney", "slug": "novotel-shanghai-clover", "note": "5-star, free airport and Disney shuttles."},
        {"label": "Best for a layover", "slug": "the-yard-boutique-hotel", "note": "10–15 minutes from Hongqiao Airport, free laundry."},
    ],
    "areas": {
        "heading": "The best areas to stay in Shanghai (compared)",
        "intro": "**Short answer:** for a first trip, stay around **Yuyuan Garden & Old City** or **Nanjing Road**. For a quieter, café-heavy stay pick **Xintiandi & Tianzifang** or **Huaihai Road**. For skyline views and new builds, cross the river to **Lujiazui**. For Disney, look only at the **Disney Resort** area. Here is how the nine neighbourhoods in this guide compare.",
        "columns": "detailed",
        "rows": [
            {"slug": "yuyuan", "name": "Yuyuan Garden & Old City", "ko": "예원",
             "best": "Old Shanghai atmosphere, lantern-lit nights, first-timers",
             "metro": "Lines 10 & 14 · Yuyuan Garden",
             "walk": "Yu Garden 250 m · the Bund 680 m",
             "picks": ["sushi-light-luxury-hotel"],
             "watch": "Crowded lanes on weekends and holidays; some rooms have no window"},
            {"slug": "nanjing-road", "name": "Nanjing Road", "ko": "난징동루",
             "best": "First-timers, shopping, Bund evenings",
             "metro": "Lines 2 & 10 · Nanjing East Road",
             "walk": "Pedestrian street 400–610 m · the Bund 1.0–1.3 km",
             "picks": ["yitel-premium-nanjingdonglu", "central-hotel-shanghai"],
             "watch": "Always busy; two of our picks have their lobby on an upper floor"},
            {"slug": "people-square", "name": "People's Square", "ko": "인민광장",
             "best": "Museums and the city's best transfer station (Lines 1, 2 & 8)",
             "metro": "Lines 1, 2 & 8 · People's Square",
             "walk": "Nanjing Road 640 m · the Bund 1.0 km",
             "picks": ["ji-hotel-people-square-fujian-middle"],
             "watch": "Our pick's check-in starts at 16:00 — the latest on this list"},
            {"slug": "xintiandi", "name": "Xintiandi & Tianzifang", "ko": "신천지·톈쯔팡",
             "best": "Cafés, boutiques and quieter evenings",
             "metro": "Lines 9 & 13 · Madang Road",
             "walk": "Tianzifang 910 m · Xintiandi 1.9 km",
             "picks": ["jinjiang-metropolo-xintiandi"],
             "watch": "South of the classic sights; rooms are compact"},
            {"slug": "huaihai-road", "name": "Huaihai Road & Jing'an", "ko": "화이하이루·징안",
             "best": "Tree-lined streets, longer stays, local cafés",
             "metro": "Lines 1, 10 & 12 · South Shaanxi Road",
             "walk": "Huaihai Road 310 m · Jing'an Temple 1.4 km",
             "picks": ["city-hotel-shanghai"],
             "watch": "10–12 minute walk to the metro"},
            {"slug": "lujiazui", "name": "Lujiazui (Pudong)", "ko": "루자쭈이",
             "best": "Skyline views, Pudong museums, new-build hotels",
             "metro": "Lines 4 & 6 · Lancun Road",
             "walk": "Century Financial Plaza 690 m · Shanghai Museum East 1.3 km",
             "picks": ["jianguo-hidden-hotel-lujiazui"],
             "watch": "Across the river from the Bund; our pick has thin walls"},
            {"slug": "north-bund", "name": "North Bund", "ko": "북외탄",
             "best": "River views, couples, calmer nights",
             "metro": "Line 12 · Tilanqiao",
             "walk": "Huangpu River 830 m · Oriental Pearl Tower 1.7 km",
             "picks": ["bund-riverside-treasury-hotel"],
             "watch": "3 km from Nanjing Road; fewer cafés nearby"},
            {"slug": "hongqiao", "name": "Hongqiao Airport", "ko": "홍차오공항",
             "best": "Late arrivals, early flights, one-night layovers",
             "metro": "Line 12 · Donglan Road",
             "walk": "Hongqiao Airport (SHA) 6.9 km · 10–15 min by car",
             "picks": ["the-yard-boutique-hotel"],
             "watch": "Far from sightseeing; 17-minute walk to the metro"},
            {"slug": "disney", "name": "Shanghai Disney Resort", "ko": "디즈니랜드",
             "best": "Disney families, free shuttles, pool time",
             "metro": "Line 11 · Kangxin Highway",
             "walk": "Shanghai Disneyland 5.1 km · 15 min by car",
             "picks": ["novotel-shanghai-clover"],
             "watch": "Not walkable to the park; the 8:15 am shuttle needs an email booking"},
        ],
        "note": "Distances are walking distances from the listing data of each hotel (December 2026). Metro line numbers follow the Shanghai Metro map.",
        "pickHeading": "Which area should you pick?",
        "pickBullets": [
            "**First time in Shanghai:** Yuyuan Garden & Old City or Nanjing Road — the classic sights are walkable and Lines 2, 10 and 14 connect you to everything else.",
            "**Couples:** North Bund for river-view rooms, or Xintiandi & Tianzifang for cafés and bars in the evening.",
            "**Families with kids:** the Disney Resort area (free shuttles, pool) — or People's Square if you're sightseeing in the city all day.",
            "**Three nights or more:** Huaihai Road & Jing'an is calmer, leafier and priced by the night for longer stays.",
            "**Late flight or early departure:** Hongqiao Airport (SHA) — 10–15 minutes by car from the terminal.",
        ],
    },
    "picks": {
        "heading": "The 10 picks at a glance (all under $150)",
        "intro": "Prices below are the **January–March 2027 weekday average**, taxes included. “Sampled range” shows the cheapest and priciest of the three dates we checked (Jan 13, Feb 10 and Mar 10, 2027). USD amounts are rounded from Korean won at ₩{fx} per dollar (December 25, 2026).",
        "note": "Rates change daily — use the booking links in each review for today's price.",
        "detailHeading": "The 10 hotels in detail",
    },
    "budget": {
        "heading": "Where to stay in Shanghai by budget",
        "tiers": [
            {"title": "Under $70", "sub": "Four picks", "slugs": ["jinjiang-metropolo-xintiandi", "the-yard-boutique-hotel", "city-hotel-shanghai", "sushi-light-luxury-hotel"],
             "note": "Four picks, two of them 4-star. Metropolo is the cheapest; Sushi Light Luxury is the one to choose if the Old City and the Bund are your priority."},
            {"title": "$70–$100", "sub": "Four picks", "slugs": ["yitel-premium-nanjingdonglu", "ji-hotel-people-square-fujian-middle", "jianguo-hidden-hotel-lujiazui", "bund-riverside-treasury-hotel"],
             "note": "The sweet spot: new-build rooms in Pudong (Jianguo HIDDEN), a quiet 4-star on Nanjing Road (Yitel Premium), a clean chain by People's Square (JI Hotel) and the North Bund boutique (Treasury)."},
            {"title": "$100 and up", "sub": "Two picks", "slugs": ["novotel-shanghai-clover", "central-hotel-shanghai"],
             "note": "Pay more for space (Central Hotel's big rooms and gym) or for a 5-star with Disney and airport shuttles (Novotel Shanghai Clover)."},
        ],
    },
    "prices": {
        "heading": "What Shanghai hotels cost in winter (Jan–Mar 2027)",
        "intro": "Across our ten picks, winter weekdays averaged about **{jan} in January**, **{feb} in February** and **{mar} in March**. January came out cheapest. The February 10 sample falls right after Chinese New Year (February 6, 2027), and that week several hotels raised prices: Sushi Light Luxury jumped from $57 to $87 and Jianguo HIDDEN from $59 to $86. If your dates are fixed over the holiday, book earlier; if they are flexible, late January and early March looked calmer.",
        "bookingTipsHeading": "Booking tips before you pay",
        "bookingTips": [
            "**Compare both sites.** Agoda and Trip.com often show different prices for the same room on the same night — open both in two tabs and book the lower one.",
            "**Check the room type, not just the price.** Cheap categories can be windowless (Sushi Light Luxury) or compact (Metropolo); book the room you actually want.",
            "**Read the check-in time.** Most hotels here start check-in at 14:00, but Jianguo and JI Hotel start at 16:00, and the North Bund boutique at 15:00.",
            "**Ask about breakfast.** Several hotels sell room-only and breakfast-included rates side by side.",
        ],
    },
    "gettingAround": None,
    "whenToGo": None,
    "highlights": None,
    "quickFacts": None,
    "howPicked": {
        "heading": "How we picked (and what we don't do)",
        "intro": "We don't accept free stays or paid placements — no hotel pays to be on this list. Here's the method behind every pick:",
        "items": [
            {"b": "Winter rates, sampled.", "t": "For each hotel we recorded weekday nightly prices on January 13, February 10 and March 10, 2027 (checked in December 2026, taxes included) and averaged them. USD figures use ₩{fx} per $1 (December 25, 2026) and are rounded."},
            {"b": "Metro walk times from map data.", "t": "Every pick is within about a 12-minute walk of a metro station — except The Yard (17 minutes), which is an airport hotel and labelled as one."},
            {"b": "Guest feedback, read critically.", "t": "Guest scores and review counts come from Trip.com (December 2026). Every review names the weak points, from windowless rooms to thin walls."},
            {"b": "Area by area.", "t": "We compare nine neighbourhoods so you can choose a base before you choose a hotel."},
        ],
        "outro": "The word “tested” in the title means each stay was checked against live listings, guest reviews, map distances and real 2027 winter rates — not that we slept in all ten beds. When we haven't stayed somewhere ourselves, we don't pretend we have.",
    },
    "faqHeading": "Shanghai hotel FAQ",
    "faqs": [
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
    ],
}


def city_pillar_specs(city_slug: str, src: dict) -> dict:
    """Return the authored pillar content for the four new cities."""
    cg = src.get("city_guide") or src.get("cityGuide") or {}

    if city_slug == "seoul":
        return {
            "title": "Where to Stay in Seoul on a Budget (2027): 8 Best Hotels From $115",
            "metaDescription": "Where to stay in Seoul on a budget (2027): 8 areas — Myeongdong, Insadong, Hongdae, Gangnam and more — and 8 winter-checked hotels from $115 to $140 a night, with subway walk times, check-in times and honest downsides.",
            "kicker": "Seoul · Budget hotel guide · 2027",
            "h1": "Where to Stay in Seoul on a Budget (2027): Best Areas & 8 Tested Picks Under $150",
            "dek": "Eight neighbourhoods, eight hotels, one question: where do you sleep so that Myeongdong, the palaces and Hongdae are a subway ride away — without paying more than $145 a night?",
            "lead": [
                "Seoul rewards a well-chosen base. Stay in Myeongdong and the street-food lanes, Namdaemun Market and two subway lines are on your doorstep; stay in Insadong and the palaces open before breakfast. Stay in the wrong corner of the city and you spend an hour a day on the subway instead.",
                "We compared eight hotels across eight of Seoul's most useful visitor districts — Myeongdong, Euljiro & Sewoon, Dongdaemun, Jongno & Insadong, Hongdae & Mapo, Gangnam & Yeoksam, Seoul Station and Itaewon — using real winter prices: the average of weekday samples on January 13, February 10 and March 10, 2027, taxes included. All eight average between {min} and {max} a night, and every one is within a 9-minute walk of a subway station.",
            ],
            "quickAnswers": [
                {"label": "Best overall", "slug": "hotel-gracery-seoul", "note": "Myeongdong edge: Hoehyeon Station 350 m, Namdaemun Market 270 m, Japanese-style tub-and-shower rooms."},
                {"label": "Cheapest of the eight", "slug": "hotel-the-botanik-sewoon-myeongdong", "note": "From $85 on the January and February samples, with a washing machine in every room."},
                {"label": "Best for palaces", "slug": "nine-tree-by-parnas-seoul-insadong", "note": "300 m from Anguk Station; Gyeongbokgung, Bukchon and Insa-dong on foot."},
                {"label": "Best flat winter rate", "slug": "amanti-hotel-seoul", "note": "A quiet 4-star in Hongdae with the same $118–$119 price on all three sample dates."},
                {"label": "Best for airport rail & KTX", "slug": "four-points-by-sheraton-seoul-station", "note": "Linked to Seoul Station by underground passage — AREX, KTX and two subway lines."},
                {"label": "Best for business", "slug": "shilla-stay-gangnam-yeoksam", "note": "640 m from Yeoksam Station on Gangnam's Teheran-ro."},
            ],
            "areas": {"columns": "simple"},
            "picks": {
                "heading": "The 8 picks at a glance (all under $150)",
                "intro": "Prices below are the **January–March 2027 weekday average**, taxes included. “Sampled range” shows the cheapest and priciest of the three dates we checked (Jan 13, Feb 10 and Mar 10, 2027). USD amounts are converted from Korean won at ₩{fx} per dollar (December 25, 2026).",
                "note": "Rates change daily — use the booking links in each review for today's price.",
                "detailHeading": "The 8 Seoul hotels in detail",
            },
            "budget": {
                "heading": "Where to stay in Seoul by budget",
                "tiers": [
                    {"title": "Under $120", "sub": "Four picks", "slugs": ["hotel-the-botanik-sewoon-myeongdong", "imperial-palace-boutique-hotel-itaewon", "hotel-skypark-kingstown-dongdaemun", "amanti-hotel-seoul"],
                     "note": "Four picks under $120: Euljiro's apartment-style hotel, a renovated Itaewon boutique, a Dongdaemun 4-star 390 m from a three-line station and Hongdae's flat-priced Amanti."},
                    {"title": "$120–$135", "sub": "Three picks", "slugs": ["hotel-gracery-seoul", "shilla-stay-gangnam-yeoksam", "four-points-by-sheraton-seoul-station"],
                     "note": "The mid band: a Myeongdong bathtub hotel, a Gangnam corporate 4-star and the Marriott-branded hotel linked to Seoul Station."},
                    {"title": "$140 and up", "sub": "One pick", "slugs": ["nine-tree-by-parnas-seoul-insadong"],
                     "note": "Pay a little more to sleep beside the palaces in Insadong — the highest winter average in this guide at $140."},
                ],
            },
            "prices": {
                "heading": "What Seoul hotels cost in winter (Jan–Mar 2027)",
                "intro": "Across our eight Seoul picks, winter weekdays averaged about **{jan} in January**, **{feb} in February** and **{mar} in March**. January was the cheapest month by a wide margin and March 10 was the priciest — late-winter demand climbs as spring approaches (Nine Tree Insadong jumped from $101 to $163 and Four Points Seoul Station from $104 to $180). If your dates are flexible, January is the month to book. Two samples — Hotel Gracery's Feb 10 price and Hotel The Botanik's Mar 10 price — come from the hotel's Trip.com detail page (“lowest with free cancellation”) because they were not shown in list results.",
                "bookingTipsHeading": "Booking tips before you pay",
                "bookingTips": cg.get("booking_tips", []),
            },
            "gettingAround": {
                "heading": "Getting around Seoul",
                "text": "Seoul's subway is fast, cheap and English-signed on every line — a T-money card (convenience stores) or a contactless card taps you through for about ₩1,400–₩1,550 a ride. Incheon Airport (ICN) is linked to Seoul Station by the AREX express train (about 43 minutes) and to Hongik Univ. (Hongdae) by the all-stop AREX; Gimpo Airport (GMP) is on Lines 5 and 9. Every hotel in this guide is within a 9-minute walk of a station.",
                "list": [],
            },
            "whenToGo": None,
            "highlights": None,
            "quickFacts": None,
            "howPicked": {
                "heading": "How we picked (and what we don't do)",
                "intro": "We don't accept free stays or paid placements — no hotel pays to be on this list. Here's the method behind every pick:",
                "items": [
                    {"b": "Winter rates, sampled.", "t": "For each hotel we recorded weekday nightly prices on January 13, February 10 and March 10, 2027 (checked in December 2026, taxes included) and averaged them. USD figures use ₩{fx} per $1 (December 25, 2026) and are rounded."},
                    {"b": "Subway walk times from map data.", "t": "Every pick is within about a 9-minute walk of a subway station — and we print the metres and minutes."},
                    {"b": "Guest feedback, read critically.", "t": "Guest scores and review counts come from Trip.com (December 2026). Every review names the weak points, from renovation noise to compact rooms."},
                    {"b": "Area by area.", "t": "We compare eight neighbourhoods so you can choose a base before you choose a hotel."},
                ],
                "outro": "The word “tested” in the title means each stay was checked against live listings, guest reviews, map distances and real 2027 winter rates — not that we slept in all eight beds. When we haven't stayed somewhere ourselves, we don't pretend we have.",
            },
            "faqHeading": "Seoul hotel FAQ",
            "faqs": [
                {"q": "Is $150 a night enough for a good hotel in Seoul?",
                 "a": "Yes. All eight hotels in this guide average between $115 and $140 a night for January–March weekdays — including a 4-star near Myeongdong (Hotel Gracery Seoul, $131) and a Gangnam 4-star (Shilla Stay Yeoksam, $133). The cheapest pick, Hotel The Botanik Sewoon, was $85 on the January and February samples."},
                {"q": "Which area of Seoul is best for first-time visitors?",
                 "a": "Myeongdong and Jongno & Insadong. Myeongdong puts Namdaemun Market, the Myeongdong shopping street and Hoehyeon/City Hall stations on foot; Insadong puts Gyeongbokgung, Bukchon Hanok Village and Anguk Station within a 5–10 minute walk."},
                {"q": "Where should I stay to be near the airport train or KTX?",
                 "a": "Seoul Station. Four Points by Sheraton Seoul Station is linked to the station by underground passage — AREX airport trains, KTX high-speed rail and subway Lines 1 and 4 without going outside."},
                {"q": "Which Seoul hotel is best for longer stays or families?",
                 "a": "Hotel The Botanik Sewoon at Euljiro 3-ga — every room has a washing machine, dryer, kitchen sink and air dresser, and the average winter rate is $115."},
                {"q": "What is the cheapest month to stay in Seoul?",
                 "a": "In our samples, January was cheapest: the eight picks averaged about $107 a night on January 13, against $115 on February 10 and $155 on March 10."},
                {"q": "Should I book on Agoda or Trip.com?",
                 "a": "Compare both. The two sites draw from different room allotments and promotions, so the cheaper option changes by date and hotel. Every hotel review in this guide links to both — open them in two tabs and book whichever is lower."},
            ],
        }

    if city_slug == "jeju":
        qf = cg.get("quick_facts", {})
        return {
            "title": "Where to Stay in Jeju on a Budget (2027): 8 Best Hotels From $37",
            "metaDescription": "Where to stay in Jeju on a budget (2027): 8 areas — Jeju City, Hamdeok, Seongsan, Aewol, Jungmun and Seogwipo — and 8 winter-checked hotels from $40 to $109 a night, with airport drive times and honest downsides.",
            "kicker": "Jeju · Budget hotel guide · 2027",
            "h1": "Where to Stay in Jeju on a Budget (2027): Best Areas & 8 Tested Picks From $40",
            "dek": "Eight hotels around an island with no subway — Jeju City, Hamdeok, Seongsan, Aewol, Jungmun and Seogwipo — with airport drive times, winter prices from $40 and the room catches to check first.",
            "lead": [
                cg.get("intro", ""),
                "We compared eight hotels across the island's main visitor areas — from old Jeju City and the airport strip to Hamdeok, Seongsan, Aewol, Jungmun and Seogwipo — using real winter prices: the average of weekday samples on January 13, February 10 and March 10, 2027, taxes included. All eight average between {min} and {max} a night. Because Jeju has no trains or subway, each review also shows the nearest bus stop and the drive time from Jeju International Airport.",
            ],
            "quickAnswers": [
                {"label": "Best overall", "slug": "hotel-whistlelark-jeju", "note": "Old Jeju City seafront: Tapdong Plaza 140 m, Dongmun Market 670 m, airport 10–15 min by car."},
                {"label": "Cheapest of the eight", "slug": "hamdeok-beach-stay-jeju", "note": "560 m from Hamdeok Beach from around $37–$43 a night."},
                {"label": "Best for early flights", "slug": "lotte-city-hotel-jeju-airport", "note": "1.8 km from the terminal, Lotte Duty Free in the same building."},
                {"label": "Best for sunrise & Udo", "slug": "co-op-city-hotel-seongsan", "note": "1.3 km from Seongsan Ilchulbong and 20 minutes from the Udo ferry."},
                {"label": "Best for couples", "slug": "dyne-oceano-hotel", "note": "Heated rooftop infinity pool and a spa tub in every room on the Aewol coast."},
                {"label": "Best value in the resort district", "slug": "bloom-jeju-hotel", "note": "Inside the Jungmun Tourist Complex from $52, 590 m from Saekdal Beach."},
            ],
            "quickFacts": [
                {"k": "Airport", "v": qf.get("airport", "")},
                {"k": "No trains or subway", "v": qf.get("no_trains", "")},
                {"k": "Best value season", "v": qf.get("best_season_for_value", "")},
                {"k": "Typical price", "v": qf.get("typical_price", "")},
            ],
            "areas": {"columns": "simple"},
            "picks": {
                "heading": "The 8 picks at a glance (all under $115)",
                "intro": "Prices below are the **January–March 2027 weekday average**, taxes included. “Sampled range” shows the cheapest and priciest of the three dates we checked (Jan 13, Feb 10 and Mar 10, 2027). USD amounts are converted from Korean won at ₩{fx} per dollar (December 25, 2026).",
                "note": "Rates change daily — use the booking links in each review for today's price.",
                "detailHeading": "The 8 Jeju hotels in detail",
            },
            "budget": {
                "heading": "Where to stay in Jeju by budget",
                "tiers": [
                    {"title": "Under $50", "sub": "Three picks", "slugs": ["hamdeok-beach-stay-jeju", "hotel-bridge-seogwipo", "co-op-city-hotel-seongsan"],
                     "note": "Three picks under $50: a beach stay at Hamdeok, ocean-view rooms in Seogwipo and the sunrise base at Seongsan."},
                    {"title": "$50–$90", "sub": "Three picks", "slugs": ["bloom-jeju-hotel", "hotel-whistlelark-jeju", "dyne-oceano-hotel"],
                     "note": "The middle band: Jungmun's resort-district value, old-town sea views in Jeju City and the Aewol spa-tub hotel with a heated infinity pool."},
                    {"title": "$90 and up", "sub": "Two picks", "slugs": ["jeju-bolton-hotel", "lotte-city-hotel-jeju-airport"],
                     "note": "Pay for newness and convenience: a 2025-opened 4-star opposite Shilla Duty Free and the closest 4-star to the airport terminal."},
                ],
            },
            "prices": {
                "heading": "What Jeju hotels cost in winter (Jan–Mar 2027)",
                "intro": "Across our eight Jeju picks, winter weekdays averaged about **{jan} in January**, **{feb} in February** and **{mar} in March**. February 10 came out priciest — right after the Lunar New Year holiday — while January and March were almost level. Lotte City Hotel Jeju Airport was the priciest pick on all three dates ($100–$126) and Hamdeok Beach Stay the cheapest in January ($37).",
                "bookingTipsHeading": "Money tips before you pay",
                "bookingTips": cg.get("budget_tips", []),
            },
            "gettingAround": {
                "heading": "Getting around Jeju",
                "text": cg.get("getting_around", ""),
                "list": [],
            },
            "whenToGo": {"heading": "When to go & what winter is like", "text": cg.get("when_to_go", "")},
            "highlights": None,
            "howPicked": {
                "heading": "How we picked (and what we don't do)",
                "intro": "We don't accept free stays or paid placements — no hotel pays to be on this list. Here's the method behind every pick:",
                "items": [
                    {"b": "Winter rates, sampled.", "t": "For each hotel we recorded weekday nightly prices on January 13, February 10 and March 10, 2027 (checked in December 2026, taxes included) and averaged them. USD figures use ₩{fx} per $1 (December 25, 2026) and are rounded."},
                    {"b": "Airport drive times from map data.", "t": "Jeju has no subway, so each hotel shows its nearest bus stop, the distance from Jeju International Airport and the drive time — from 5–10 minutes near the terminal to 70–90 minutes in Seongsan."},
                    {"b": "Guest feedback, read critically.", "t": "Guest scores and review counts come from Trip.com (December 2026). Every review names the weak points, from seasonal pools to thin walls."},
                    {"b": "Area by area.", "t": "We compare eight areas around the island so you can choose a base before you choose a hotel."},
                ],
                "outro": "The word “tested” in the title means each stay was checked against live listings, guest reviews, map distances and real 2027 winter rates — not that we slept in all eight beds. When we haven't stayed somewhere ourselves, we don't pretend we have.",
            },
            "faqHeading": "Jeju hotel FAQ",
            "faqs": [
                {"q": "Is $120 a night enough for a good hotel in Jeju?",
                 "a": "Yes. All eight hotels in this guide average between $40 and $109 a night for January–March weekdays — including a sea-view 4-star in Jeju City (Hotel Whistlelark Jeju, $65) and the closest 4-star to the airport (Lotte City Hotel Jeju Airport, $109)."},
                {"q": "Where should I stay in Jeju without a car?",
                 "a": "Jeju City — Tapdong & Dongmun Market, Yeondong or the airport strip — where eateries, duty-free shops and the airport are close and buses run frequently. Elsewhere, the 600 airport limousine reaches Jungmun and Seogwipo and buses 201/202 hug the coasts; a rental car is far more convenient for Aewol, Hyeopjae and Seongsan."},
                {"q": "Which area is best for a beach trip?",
                 "a": "Hamdeok Beach (turquoise bay, 25–30 minutes from the airport) or Jungmun's Saekdal Beach in the south — both are walkable from our picks."},
                {"q": "What is the cheapest month to stay in Jeju?",
                 "a": "In our samples, January was cheapest: the eight picks averaged about $63 a night on January 13, against $70 on February 10 and $64 on March 10."},
                {"q": "Which Jeju hotel has a pool in winter?",
                 "a": "Dyne Oceano Hotel has a heated rooftop infinity pool. City hotels' outdoor pools are seasonal and closed in mid-winter (Hotel Whistlelark Jeju's rooftop pool, for example), so check pool-closure dates before booking a winter pool stay."},
                {"q": "Should I book on Agoda or Trip.com?",
                 "a": "Compare both. The two sites draw from different room allotments and promotions, so the cheaper option changes by date and hotel. Every hotel review in this guide links to both — open them in two tabs and book whichever is lower."},
            ],
        }

    if city_slug == "busan":
        return {
            "title": "Where to Stay in Busan on a Budget (2027): 8 Best Hotels From $54",
            "metaDescription": "Where to stay in Busan on a budget (2027): 5 areas — Haeundae, Gwangalli, Seomyeon, Busan Station and Nampo — and 8 winter-checked hotels from $54 to $113 a night, with metro walk times, check-in times and honest downsides.",
            "kicker": "Busan · Budget hotel guide · 2027",
            "h1": "Where to Stay in Busan on a Budget (2027): Best Areas & 8 Tested Picks From $54",
            "dek": "Five districts, eight hotels, one question: do you sleep by Haeundae's beach, Gwangalli's bridge view or Seomyeon's metro hub — without paying more than $115 a night?",
            "lead": [
                cg.get("intro", ""),
                "We compared eight hotels across five Busan districts — Haeundae Beach, Gwangalli Beach, Seomyeon, Busan Station and Nampo-dong — using real winter prices: the average of weekday samples on January 13, February 10 and March 10, 2027, taxes included. All eight average between {min} and {max} a night, and every one is within a 9-minute walk of a metro station.",
            ],
            "highlights": {"heading": "Why go to Busan", "items": cg.get("why_go", [])},
            "quickAnswers": [
                {"label": "Best overall", "slug": "best-western-haeundae-hotel", "note": "Haeundae Beach 210 m, aquarium 130 m, metro 6 minutes — from about $60 a night."},
                {"label": "Best ocean-view value", "slug": "gwanganli-hotel-1", "note": "Rooms facing Gwangan Bridge from about $54; the cheapest beds are female-only capsules."},
                {"label": "Best 4-star on the sand", "slug": "kent-hotel-gwangalli-by-kensington", "note": "Bridge views from the room and the rooftop lounge, around $80."},
                {"label": "Best for KTX", "slug": "ramada-encore-by-wyndham-busan-station", "note": "Busan Station is 100 m from the lobby; high floors look over the harbour."},
                {"label": "Best for shopping & transit", "slug": "arban-hotel", "note": "Seomyeon's Lines 1 & 2 interchange 6 minutes away, with some of the biggest rooms in the district."},
                {"label": "Best views for the price", "slug": "lavalse-hotel", "note": "A 381-room tower on Yeongdo with harbour-and-bridge views, 7 minutes from Nampo Station."},
            ],
            "areas": {"columns": "simple"},
            "picks": {
                "heading": "The 8 picks at a glance (all under $115)",
                "intro": "Prices below are the **January–March 2027 weekday average**, taxes included. “Sampled range” shows the cheapest and priciest of the three dates we checked (Jan 13, Feb 10 and Mar 10, 2027). USD amounts are converted from Korean won at ₩{fx} per dollar (December 25, 2026).",
                "note": "Rates change daily — use the booking links in each review for today's price.",
                "detailHeading": "The 8 Busan hotels in detail",
            },
            "budget": {
                "heading": "Where to stay in Busan by budget",
                "tiers": [
                    {"title": "Under $65", "sub": "Three picks", "slugs": ["gwanganli-hotel-1", "best-western-haeundae-hotel", "arban-hotel"],
                     "note": "Three picks under $65: Gwangalli's bridge-view budget hotel, the Best Western one block from Haeundae's sand and Seomyeon's big-room 4-star."},
                    {"title": "$65–$85", "sub": "Four picks", "slugs": ["sota-suite-busan-seomyeon", "lavalse-hotel", "kent-hotel-gwangalli-by-kensington", "ramada-encore-by-wyndham-busan-station"],
                     "note": "The middle band: a 2025 apartment-style Seomyeon hotel, Yeongdo's harbour views, a full-service 4-star on Gwangalli Beach and the KTX hotel at Busan Station."},
                    {"title": "$85 and up", "sub": "One pick", "slugs": ["shilla-stay-busan-haeundae"],
                     "note": "Shilla Stay Haeundae is the one brand-name 4-star with a rooftop infinity pool right on the beach — and the only pick above $85."},
                ],
            },
            "prices": {
                "heading": "What Busan hotels cost in winter (Jan–Mar 2027)",
                "intro": "Across our eight Busan picks, winter weekdays averaged about **{jan} in January**, **{feb} in February** and **{mar} in March** — rates barely move between the three months. Busan's Lunar New Year holiday (Seollal) falls on February 6–9, 2027, just before our February 10 sample, so expect a spike on the holiday dates themselves. The February 10 and March 10 prices come from Trip.com's price calendar, which rounds to the nearest ₩10,000, so treat them as close estimates.",
                "bookingTipsHeading": "Money tips & booking checkpoints",
                "bookingTips": cg.get("money_tips", []),
            },
            "gettingAround": {
                "heading": "Getting around Busan",
                "text": "Busan Metro has four lines and a T-money card (convenience stores) covers the metro and buses for about ₩1,400–₩1,700 a ride. Line 2 links Haeundae and Gwangan with Seomyeon; Line 1 links Busan Station, Nampo and Seomyeon. Gimhae International Airport (PUS) is about 10–20 km from every hotel here — use the airport limousine bus or the light rail to Sasang, then Line 2.",
                "list": cg.get("getting_around", []),
            },
            "whenToGo": {"heading": "When to go & what winter is like", "text": cg.get("when_to_go", "")},
            "quickFacts": None,
            "howPicked": {
                "heading": "How we picked (and what we don't do)",
                "intro": "We don't accept free stays or paid placements — no hotel pays to be on this list. Here's the method behind every pick:",
                "items": [
                    {"b": "Winter rates, sampled.", "t": "For each hotel we recorded weekday nightly prices on January 13, February 10 and March 10, 2027 (checked in December 2026, taxes included) and averaged them. USD figures use ₩{fx} per $1 (December 25, 2026) and are rounded."},
                    {"b": "Metro walk times from map data.", "t": "Every pick is within about a 9-minute walk of a Busan Metro station — and we print the metres and minutes."},
                    {"b": "Guest feedback, read critically.", "t": "Guest scores and review counts come from Trip.com (December 2026). Every review names the weak points, from street noise to dated bathrooms."},
                    {"b": "Area by area.", "t": "We compare five districts so you can choose a base before you choose a hotel."},
                ],
                "outro": "The word “tested” in the title means each stay was checked against live listings, guest reviews, map distances and real 2027 winter rates — not that we slept in all eight beds. When we haven't stayed somewhere ourselves, we don't pretend we have.",
            },
            "faqHeading": "Busan hotel FAQ",
            "faqs": [
                {"q": "Is $120 a night enough for a good hotel in Busan?",
                 "a": "Yes. All eight hotels average between $54 and $113 a night for January–March weekdays. Best Western Haeundae is around $60, a Gwangalli bridge-view room around $54, and only Shilla Stay Haeundae tops $100."},
                {"q": "Where should I stay in Busan for a first visit?",
                 "a": "Haeundae Beach for the beach, aquarium and food streets, or Seomyeon for the Lines 1 & 2 interchange, shopping and late-night food alleys — both are within a few minutes of a metro station."},
                {"q": "Which area has the best views?",
                 "a": "Gwangalli Beach faces Gwangan Bridge — Gwanganli Hotel 1 and Kent Hotel Gwangalli put the bridge in view — and Lavalse Hotel on Yeongdo has harbour-and-bridge panoramas from its tower."},
                {"q": "Where should I stay if I arrive by KTX?",
                 "a": "Busan Station: Ramada Encore Busan Station is 100 m from the lobby, with high floors looking over the harbour."},
                {"q": "What is the cheapest month to stay in Busan?",
                 "a": "Rates were nearly flat across our samples: about $74 on January 13, $77 on February 10 and $74 on March 10."},
                {"q": "Should I book on Agoda or Trip.com?",
                 "a": "Compare both. The two sites draw from different room allotments and promotions, so the cheaper option changes by date and hotel. Every hotel review in this guide links to both — open them in two tabs and book whichever is lower."},
            ],
        }

    if city_slug == "singapore":
        return {
            "title": "Where to Stay in Singapore on a Budget (2027): 8 Best Hotels From $132",
            "metaDescription": "Where to stay in Singapore on a budget (2027): 8 areas — Bugis, Chinatown, Clarke Quay, Orchard Road, Little India, HarbourFront, Marina Bay and Katong — and 8 winter-checked hotels from $132 to $225 a night, with MRT walk times and honest downsides.",
            "kicker": "Singapore · Budget hotel guide · 2027",
            "h1": "Where to Stay in Singapore on a Budget (2027): Best Areas & 8 Tested Picks From $132",
            "dek": "Eight districts, eight hotels, one question: where do you sleep so the MRT is 2–7 minutes away and a hawker centre is close — without paying Marina Bay prices?",
            "lead": [
                "Singapore is small, fast and expensive — and the hotel you pick decides whether that works for you. Stay in Bugis or Chinatown and the museums, shophouse streets and hawker centres are a walk away; stay in Orchard Road and the shopping belt is downstairs. Everything else is a 5–20 minute MRT ride.",
                "We compared eight hotels across eight of Singapore's most useful visitor districts — Bugis & Bras Basah, Chinatown & Tanjong Pagar, Clarke Quay, Orchard Road, Little India, HarbourFront, Marina Bay & Civic District and Katong & Joo Chiat — using real winter prices: the average of weekday samples on January 13, February 10 and March 10, 2027, taxes and service fees included. All eight average between {min} and {max} a night, and every one is within a 7-minute walk of an MRT station.",
            ],
            "quickAnswers": [
                {"label": "Best overall", "slug": "hotel-waterloo-singapore", "note": "Brand-new in 2026: Bras Basah MRT 260 m, rooftop pool, smart rooms — $181 average."},
                {"label": "Cheapest of the eight", "slug": "kinn-studios", "note": "A 23-room design hotel on Keong Saik Road, 290 m from Maxwell MRT — $132 average."},
                {"label": "Best for shopping", "slug": "yotel-singapore-orchard-road", "note": "On Orchard Road, 330 m from Orchard MRT, with a rooftop pool."},
                {"label": "Best for families", "slug": "paradox-singapore", "note": "5-star on the river: 30 m² rooms, a pool with a water slide, Clarke Quay MRT 100 m."},
                {"label": "Best for Sentosa & Universal Studios", "slug": "travelodge-harbourfront", "note": "Directly opposite VivoCity and the Sentosa Express, 460 m from HarbourFront MRT."},
                {"label": "Best for heritage food", "slug": "holiday-inn-express-singapore-katong", "note": "Peranakan shophouses, Katong laksa and East Coast Park, with free breakfast."},
            ],
            "areas": {"columns": "simple"},
            "picks": {
                "heading": "The 8 picks at a glance (all under $230)",
                "intro": "Prices below are the **January–March 2027 weekday average**, taxes and service fees included. “Sampled range” shows the cheapest and priciest of the three dates we checked (Jan 13, Feb 10 and Mar 10, 2027). USD amounts are as shown on Trip.com (www.trip.com, USD), converted to Korean won at ₩{fx} per dollar (December 25, 2026).",
                "note": "Rates change daily — use the booking links in each review for today's price.",
                "detailHeading": "The 8 Singapore hotels in detail",
            },
            "budget": {
                "heading": "Where to stay in Singapore by budget",
                "tiers": [
                    {"title": "Under $170", "sub": "Four picks", "slugs": ["kinn-studios", "travelodge-harbourfront", "yotel-singapore-orchard-road", "holiday-inn-express-singapore-katong"],
                     "note": "Four picks under $170: a small design hotel in Chinatown, the Sentosa gateway at HarbourFront, Orchard Road's rooftop-pool 4-star and Katong's breakfast-included 4-star."},
                    {"title": "$170–$200", "sub": "Two picks", "slugs": ["hotel-waterloo-singapore", "paradox-singapore"],
                     "note": "The mid band: 2026's brand-new 502-room hotel near Bras Basah MRT and a riverside 5-star with 30 m² rooms and a pool slide."},
                    {"title": "$200 and up", "sub": "Two picks", "slugs": ["holiday-inn-singapore-little-india", "carlton-hotel-singapore"],
                     "note": "Pay for a full-service 5-star in the Civic District (Carlton) or a new 4-star with a fifth-floor pool on the North East Line (Holiday Inn Little India)."},
                ],
            },
            "prices": {
                "heading": "What Singapore hotels cost in winter (Jan–Mar 2027)",
                "intro": "Across our eight Singapore picks, winter weekdays averaged about **{jan} in January**, **{feb} in February** and **{mar} in March**. January was the cheapest month; the February 10 sample fell just after Lunar New Year (February 6, 2027), when several hotels lifted rates — and March settled back part way. Carlton Hotel Singapore was the priciest pick on all three dates ($190–$258) and KINN Studios the cheapest on the February and March samples ($122–$123).",
                "bookingTipsHeading": "Booking tips before you pay",
                "bookingTips": cg.get("booking_tips", []),
            },
            "gettingAround": {
                "heading": "Getting around Singapore",
                "text": "The MRT is the cheapest and fastest way around: a stored-value EZ-Link or SimplyGo card (or a contactless bank card) taps through gates for about S$1–S$2.50 a ride. Changi Airport is on the East-West and Thomson-East Coast lines (about 30–40 minutes to the city centre); every hotel in this guide is within a 7-minute walk of a station on the Circle, North East, Downtown or Thomson-East Coast Line.",
                "list": [],
            },
            "whenToGo": {
                "heading": "When to go & what winter is like",
                "text": "Singapore's weather is hot year-round (26–32°C) — the “seasons” that move hotel prices are events and holidays. January is usually the quietest month of the year's first quarter, Lunar New Year (6 February 2027) and the days around it lift February rates, and March settles back before the mid-year school holidays.",
            },
            "highlights": None,
            "quickFacts": None,
            "howPicked": {
                "heading": "How we picked (and what we don't do)",
                "intro": "We don't accept free stays or paid placements — no hotel pays to be on this list. Here's the method behind every pick:",
                "items": [
                    {"b": "Winter rates, sampled.", "t": "For each hotel we recorded weekday nightly prices on January 13, February 10 and March 10, 2027 (checked in December 2026, taxes and service fees included) and averaged them. USD figures are as shown on Trip.com; KRW uses ₩{fx} per $1 (December 25, 2026)."},
                    {"b": "MRT walk times from map data.", "t": "Every pick is within about a 7-minute walk of an MRT station — and we print the metres and minutes."},
                    {"b": "Guest feedback, read critically.", "t": "Guest scores and review counts come from Trip.com (December 2026). Every review names the weak points, from 15 m² rooms to check-in deposits."},
                    {"b": "Area by area.", "t": "We compare eight districts so you can choose a base before you choose a hotel."},
                ],
                "outro": "The word “tested” in the title means each stay was checked against live listings, guest reviews, map distances and real 2027 winter rates — not that we slept in all eight beds. When we haven't stayed somewhere ourselves, we don't pretend we have.",
            },
            "faqHeading": "Singapore hotel FAQ",
            "faqs": [
                {"q": "Is $200 a night enough for a good hotel in Singapore?",
                 "a": "Yes. All eight hotels in this guide average between $132 and $225 a night for January–March weekdays, taxes included — including a brand-new 4-star near Bras Basah MRT (Hotel Waterloo Singapore, $181) and a riverside 5-star (Paradox Singapore, $200). KINN Studios averaged $132."},
                {"q": "Which area of Singapore is best for first-time visitors?",
                 "a": "Bugis & Bras Basah and Chinatown. Both put museums, heritage shophouses, hawker centres and an MRT station within a 10-minute walk, and both are two or three stops from Marina Bay."},
                {"q": "Where should I stay for Sentosa and Universal Studios?",
                 "a": "HarbourFront. Travelodge Harbourfront is directly opposite VivoCity, where the Sentosa Express monorail leaves for Sentosa — 460 m from HarbourFront MRT."},
                {"q": "Are Singapore hotel rooms small?",
                 "a": "Often, yes. In this price band check the floor area (m²) and whether the room has a window before you pay — Hotel Waterloo's rooms are about 15 m², while Paradox Singapore and Carlton Hotel Singapore offer 30 m² rooms."},
                {"q": "What is the cheapest month to stay in Singapore?",
                 "a": "In our samples, January was cheapest: the eight picks averaged about $171 a night on January 13, against $186 on February 10 and $181 on March 10."},
                {"q": "Should I book on Agoda or Trip.com?",
                 "a": "Compare both. The two sites draw from different room allotments and promotions, so the cheaper option changes by date and hotel. Every hotel review in this guide links to both — open them in two tabs and book whichever is lower."},
            ],
        }

    raise KeyError(city_slug)


# --------------------------------------------------------------------------
# City-level metadata (card copy, labels, hero credit)
# --------------------------------------------------------------------------

CITY_META = {
    "shanghai": {
        "order": 1,
        "name": "Shanghai",
        "name_local": "上海",
        "country": "China",
        "countryCode": "CN",
        "timezone": "Asia/Shanghai",
        "timezoneLabel": "China Standard Time (CST)",
        "addressLang": "zh",
        "currency": "KRW",
        "addressLabel": "Address",
        "transitLabel": "Metro",
        "transitFactLabel": "Nearest metro",
        "cardBlurb": "Lantern-lit Yu Garden, Nanjing Road and the Bund — 10 picks across nine neighbourhoods, from $50.",
        "cardTagline": "Nine neighbourhoods · Yu Garden to Disney",
    },
    "seoul": {
        "order": 2,
        "name": "Seoul",
        "name_local": "서울",
        "country": "South Korea",
        "countryCode": "KR",
        "timezone": "Asia/Seoul",
        "timezoneLabel": "Korea Standard Time (KST)",
        "addressLang": "ko",
        "currency": "KRW",
        "addressLabel": "Address",
        "transitLabel": "Subway",
        "transitFactLabel": "Nearest subway",
        "cardBlurb": "Palaces, street food and a subway stop within a 10-minute walk — 8 picks across Myeongdong, Insadong, Hongdae, Gangnam and more.",
        "cardTagline": "Eight districts · palaces to Gangnam",
    },
    "jeju": {
        "order": 3,
        "name": "Jeju",
        "name_local": "제주",
        "country": "South Korea",
        "countryCode": "KR",
        "timezone": "Asia/Seoul",
        "timezoneLabel": "Korea Standard Time (KST)",
        "addressLang": "ko",
        "currency": "KRW",
        "addressLabel": "Address",
        "transitLabel": "Transit",
        "transitFactLabel": "Nearest bus / airport",
        "cardBlurb": "An island with no subway: sea-view balconies, sunrise craters and airport-close stays — 8 picks from $40.",
        "cardTagline": "Eight areas around the island · from $40",
    },
    "busan": {
        "order": 4,
        "name": "Busan",
        "name_local": "부산",
        "country": "South Korea",
        "countryCode": "KR",
        "timezone": "Asia/Seoul",
        "timezoneLabel": "Korea Standard Time (KST)",
        "addressLang": "ko",
        "currency": "KRW",
        "addressLabel": "Address",
        "transitLabel": "Metro",
        "transitFactLabel": "Nearest metro",
        "cardBlurb": "Beach towers, Gwangan Bridge views and the KTX gateway — 8 picks across Haeundae, Gwangalli, Seomyeon, Busan Station and Nampo.",
        "cardTagline": "Five districts · beaches to harbour",
    },
    "singapore": {
        "order": 5,
        "name": "Singapore",
        "name_local": "Singapore",
        "country": "Singapore",
        "countryCode": "SG",
        "timezone": "Asia/Singapore",
        "timezoneLabel": "Singapore Time (SGT)",
        "addressLang": None,
        "currency": "USD",
        "addressLabel": "Address",
        "transitLabel": "MRT",
        "transitFactLabel": "Nearest MRT",
        "cardBlurb": "MRT-close design hotels, a riverside 5-star and heritage hawker streets — 8 picks across Bugis, Chinatown, Orchard Road and more.",
        "cardTagline": "Eight districts · Bugis to Katong",
    },
}


# --------------------------------------------------------------------------
# Hotel normalisation
# --------------------------------------------------------------------------

def norm_cover(city_slug: str, h: dict) -> dict:
    """Build a uniform cover block (file = cover.jpg in images/hotels/<slug>/)."""
    p = h.get("photo") or h.get("cover") or {}
    page_url = (
        p.get("page_url")
        or p.get("source_page")
        or h.get("trip_page_url")
        or f"https://www.trip.com/hotels/{city_slug}-hotel-detail-{h['trip_hotel_id']}/{h['trip_slug']}/"
    )
    return {
        "file": "cover.jpg",
        "alt": p.get("alt") or f"{h['short_name']} hotel photo",
        "caption": p.get("caption") or f"{h['short_name']} (hotel-supplied photo via Trip.com).",
        "credit": p.get("credit") or f"{h['short_name']} / Trip.com listing gallery",
        "source": p.get("source") or "Trip.com hotel gallery (hotel-supplied photo)",
        "source_url": p.get("source_url") or p.get("image_url") or "",
        "page_url": page_url,
        "license": p.get("license") or "Hotel-supplied promotional photo from the property's Trip.com listing.",
        "actual_hotel_photo": True,
    }


def norm_new_city_hotel(city_slug: str, h: dict) -> dict:
    """Normalise one hotel record from the 4 new cities' hotels.json."""
    out = json.loads(json.dumps(h))  # deep copy

    # Drop fields that differ across sources and are superseded below.
    for k in ("photo", "cover", "photo_file", "transport", "agoda_url", "trip_page_url",
              "trip_page_url_kr", "agoda_page_url", "price_usd", "subscores", "score_detail",
              "recommend_pct", "samples_note", "region", "phone", "opened", "room_count",
              "breakfast", "star_note", "review_summary", "tips"):
        out.pop(k, None)

    out["city"] = city_slug
    out["area_short"] = AREA_SHORT.get(city_slug, {}).get(h["area_slug"], h["area"])
    if h.get("address_kr"):
        out["address_local"] = h["address_kr"]
    out.pop("address_kr", None)

    # Transit: metro block for Seoul/Busan/Singapore; synthesised bus/airport block for Jeju.
    if city_slug == "jeju":
        tr = dict(JEJU_TRANSIT[h["slug"]])
        tr["kind"] = "bus"
        out["metro"] = tr
    else:
        m = dict(h["metro"])
        m["kind"] = "metro"
        out["metro"] = m

    out["cover"] = norm_cover(city_slug, h)

    # Keep sample prices as {date,label,krw}; USD is derived in build.py.
    out["samples"] = [
        {"date": s.get("date", ""), "label": s["label"], "krw": int(s["krw"])}
        for s in h["samples"]
    ]

    # pinterest block: keep title/description/board/angle
    pin = h.get("pinterest") or {}
    out["pinterest"] = {
        "title": pin.get("title", h.get("page_title", h["short_name"])),
        "description": pin.get("description", h.get("meta_description", "")),
        "board": pin.get("board", f"{city_slug.title()} Budget Hotels"),
        "angle": pin.get("angle", ""),
    }
    return out


def norm_shanghai_hotel(h: dict, photo_meta: dict | None) -> dict:
    out = json.loads(json.dumps(h))
    out["city"] = "shanghai"
    out["area_short"] = h["area"]
    out["metro"] = dict(h["metro"], kind="metro")
    out["address_local"] = h.get("address_cn", "")
    if photo_meta:
        out["cover"] = {
            "file": "cover.jpg",
            "alt": photo_meta["alt"],
            "caption": photo_meta["caption"],
            "credit": photo_meta.get("credit", ""),
            "source": photo_meta.get("source", "Trip.com hotel gallery (hotel-supplied photo)"),
            "source_url": photo_meta.get("source_url", ""),
            "page_url": photo_meta.get("page_url", ""),
            "license": photo_meta.get("license", ""),
            "actual_hotel_photo": True,
        }
    return out


# --------------------------------------------------------------------------
# Main ingest
# --------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(DEFAULT_SRC), help="path to city-hotels folder")
    args = ap.parse_args()
    src_dir = pathlib.Path(args.src).resolve()

    data_cities = BASE / "data" / "cities"
    data_hotels = BASE / "data" / "hotels"
    data_cities.mkdir(parents=True, exist_ok=True)

    cfg = read_json(BASE / "site.config.json")

    # ---------------- Shanghai ----------------
    sh_photos = read_json(src_dir / "shanghai-photos" / "photos.json")
    photo_by_slug = {p["slug"]: p for p in sh_photos["photos"]}

    sh_hotels = []
    for f in sorted(data_hotels.glob("*.json")):
        h = read_json(f)
        if h.get("city") not in (None, "shanghai"):
            continue
        pm = photo_by_slug.get(h["slug"])
        nh = norm_shanghai_hotel(h, pm)
        write_json(f, nh)
        sh_hotels.append(nh)
        # Replace the Pexels cover with the real hotel photo (1200x675, 16:9).
        src_img = src_dir / "shanghai-photos" / "images" / f"{h['slug']}.jpg"
        if pm and src_img.exists():
            save_crop(src_img, BASE / "images" / "hotels" / h["slug"] / "cover.jpg", 16 / 9, 1200)
        else:
            print("WARN: missing shanghai photo for", h["slug"])
    sh_hotels.sort(key=lambda x: x["rank"])

    # Shanghai city record
    sh_meta = CITY_META["shanghai"]
    hp = cfg["site"]["heroPhoto"]
    sh_city = {
        "slug": "shanghai",
        "order": sh_meta["order"],
        "name": sh_meta["name"],
        "name_local": sh_meta["name_local"],
        "country": sh_meta["country"],
        "countryCode": sh_meta["countryCode"],
        "timezone": sh_meta["timezone"],
        "timezoneLabel": sh_meta["timezoneLabel"],
        "addressLang": sh_meta["addressLang"],
        "addressLabel": sh_meta["addressLabel"],
        "currency": sh_meta["currency"],
        "transitLabel": sh_meta["transitLabel"],
        "transitFactLabel": sh_meta["transitFactLabel"],
        "cardBlurb": sh_meta["cardBlurb"],
        "cardTagline": sh_meta["cardTagline"],
        "heroImage": "images/hero-shanghai.jpg",
        "heroPhoto": {k: hp.get(k) for k in ("alt", "caption", "photographer", "photographer_url", "source", "source_url")},
        "pillarSlug": "where-to-stay-in-shanghai-on-a-budget",
        "pillar": SHANGHAI_PILLAR,
        "source": "en-travel-blog (existing Shanghai data) + city-hotels/shanghai-photos",
    }
    write_json(data_cities / "shanghai.json", sh_city)

    # ---------------- Four new cities ----------------
    for city_slug in ("seoul", "jeju", "busan", "singapore"):
        src = read_json(src_dir / city_slug / "hotels.json")
        meta = CITY_META[city_slug]

        hotels_norm = []
        for h in src["hotels"]:
            nh = norm_new_city_hotel(city_slug, h)
            write_json(data_hotels / f"{h['slug']}.json", nh)
            hotels_norm.append(nh)
            # copy + crop the hotel photo to 16:9 cover.jpg
            p = h.get("photo") or h.get("cover") or {}
            file_name = pathlib.Path(p.get("file", "")).name
            src_img = src_dir / city_slug / "images" / file_name
            if src_img.exists():
                save_crop(src_img, BASE / "images" / "hotels" / h["slug"] / "cover.jpg", 16 / 9, 1200)
            else:
                print("WARN: missing photo", src_img)
        hotels_norm.sort(key=lambda x: x["rank"])

        # city hero 1200x900 (4:3)
        hp = src["heroPhoto"]
        hero_file = pathlib.Path(hp.get("file", f"hero-{city_slug}.jpg")).name
        hero_src = src_dir / city_slug / "images" / hero_file
        hero_dst = BASE / "images" / f"hero-{city_slug}.jpg"
        if hero_src.exists():
            save_crop(hero_src, hero_dst, 4 / 3, 1200, quality=85)
        else:
            print("WARN: missing hero", hero_src)

        pillar = city_pillar_specs(city_slug, src)
        # Fill the area table rows from the source city guide + hotels
        cg = src.get("city_guide") or src.get("cityGuide") or {}
        area_rows = []
        for a in cg.get("areas", []):
            slug = a.get("slug")
            picks = []
            if a.get("hotel_slug"):
                picks = [a["hotel_slug"]]
            elif isinstance(a.get("hotels"), list) and a["hotels"]:
                picks = list(a["hotels"])
            elif slug:
                picks = [h["slug"] for h in hotels_norm if h["area_slug"] == slug]
            blurb = a.get("blurb") or a.get("vibe") or ""
            best = a.get("best_for") or ""
            if not best and "Best for " in blurb:
                blurb, best = blurb.rsplit("Best for ", 1)
                blurb = blurb.strip()
                best = "Best for " + best.rstrip(".").strip()
            area_rows.append({
                "slug": slug or (picks[0] if picks else ""),
                "name": a.get("name", ""),
                "ko": AREA_LOCAL.get(city_slug, {}).get(slug or "", a.get("korean", "")),
                "best": best,
                "blurb": blurb,
                "picks": picks,
                "metro": None, "walk": None, "watch": None,
            })
        pillar["areas"]["rows"] = area_rows
        pillar["areas"]["intro"] = AREAS_INTRO[city_slug]
        pillar["areas"]["note"] = AREAS_NOTE[city_slug]
        pillar["areas"]["pickHeading"] = "Which area should you pick?"
        pillar["areas"]["pickBullets"] = AREA_PICK_BULLETS[city_slug]
        pillar["areas"]["heading"] = f"The best areas to stay in {meta['name']} (compared)"

        city = {
            "slug": city_slug,
            "order": meta["order"],
            "name": meta["name"],
            "name_local": meta["name_local"],
            "country": meta["country"],
            "countryCode": meta["countryCode"],
            "timezone": meta["timezone"],
            "timezoneLabel": meta["timezoneLabel"],
            "addressLang": meta["addressLang"],
            "addressLabel": meta["addressLabel"],
            "currency": meta["currency"],
            "transitLabel": meta["transitLabel"],
            "transitFactLabel": meta["transitFactLabel"],
            "cardBlurb": meta["cardBlurb"],
            "cardTagline": meta["cardTagline"],
            "heroImage": f"images/hero-{city_slug}.jpg",
            "heroPhoto": {k: hp.get(k) for k in ("alt", "caption", "photographer", "photographer_url", "source", "source_url")},
            "pillarSlug": f"where-to-stay-in-{city_slug}-on-a-budget",
            "pillar": pillar,
            "cityGuide": {
                "intro": cg.get("intro", ""),
                "areas": cg.get("areas", []),
                "gettingAround": cg.get("getting_around") or cg.get("gettingAround"),
                "whenToGo": cg.get("when_to_go") or cg.get("whenToGo"),
                "tips": cg.get("booking_tips") or cg.get("budget_tips") or cg.get("money_tips") or [],
                "quickFacts": cg.get("quick_facts"),
                "whyGo": cg.get("why_go"),
                "priceBasis": cg.get("price_basis") or src.get("price_basis") or "",
            },
            "source": f"city-hotels/{city_slug}/hotels.json",
        }
        write_json(data_cities / f"{city_slug}.json", city)

        print(f"{city_slug}: {len(hotels_norm)} hotels, hero -> {hero_dst.relative_to(BASE)}")

    print(f"shanghai: {len(sh_hotels)} hotels updated with real photos")
    write_images_readme()
    print("Ingest done.")
    return 0


def write_images_readme() -> None:
    """Write images/README.md — full photo provenance for heroes + 42 hotel covers."""
    cities = []
    for p in sorted((BASE / "data" / "cities").glob("*.json")):
        cities.append(read_json(p))
    cities.sort(key=lambda c: c.get("order", 99))
    hotels = []
    for p in sorted((BASE / "data" / "hotels").glob("*.json")):
        hotels.append(read_json(p))
    order = {c["slug"]: c.get("order", 99) for c in cities}
    hotels.sort(key=lambda h: (order.get(h.get("city"), 99), h["rank"]))

    lines = [
        "# 사진 출처 · 라이선스 (images/)",
        "",
        "갱신: 2026-12-26 · 도시 히어로 5장(Pexels 예시 사진) + 호텔 커버 42장(실제 호텔 사진) + 핀 이미지 47장(생성물).",
        "",
        "## 1. 도시 히어로 — `images/hero-<city>.jpg` (1200×900, 4:3, Pexels License)",
        "",
        "Pexels License(무료 상업적 이용 가능·출처 표시 의무 없음) 사진을 4:3으로 크롭·리사이즈한 예시 사진입니다. "
        "도시나 랜드마크를 보여줄 뿐 특정 호텔 사진이 아니며, 사진 아래에 캡션과 작가 링크가 붙습니다.",
        "",
        "| 도시 | 파일 | 내용(alt) | 작가 · 프로필 | 원본 사진 페이지 |",
        "|---|---|---|---|---|",
    ]
    for c in cities:
        hp = c.get("heroPhoto") or {}
        lines.append(
            f"| {c['name']} | `{c['heroImage']}` | {hp.get('alt','')} | {hp.get('photographer','')} · <{hp.get('photographer_url','')}> | <{hp.get('source_url','')}> |"
        )

    lines += [
        "",
        "## 2. 호텔 커버 — `images/hotels/<slug>/cover.jpg` (1200×675, 16:9, 실제 호텔 사진)",
        "",
        "각 호텔의 **트립닷컴 호텔 갤러리 제공 사진**(호텔 제공 홍보 사진)을 16:9로 크롭·리사이즈한 것입니다. "
        "Pexels 스톡 사진이 아니며, 페이지의 사진 아래에 캡션과 `Photo: 호텔명 / Trip.com listing gallery` 링크가 표시됩니다. "
        "권리 안내: 호텔이 트립닷컴 리스팅에 게시한 홍보 사진으로, 해당 호텔·트립닷컴에 권리가 있습니다. 상업적 재배포 전에는 호텔 또는 트립닷컴 제휴 프로그램을 통해 재사용 허가를 확인하세요.",
        "",
        "| # | 도시 | 파일 | 호텔 | 사진 내용(alt) | 원본 이미지 | 호텔 페이지 |",
        "|---|---|---|---|---|---|---|",
    ]
    n = 0
    for h in hotels:
        n += 1
        cv = h.get("cover") or {}
        city_name = next((c["name"] for c in cities if c["slug"] == h.get("city")), h.get("city"))
        lines.append(
            f"| {n} | {city_name} | `images/hotels/{h['slug']}/cover.jpg` | {h['short_name']} | {cv.get('alt','')} | <{cv.get('source_url','')}> | <{cv.get('page_url','')}> |"
        )

    lines += [
        "",
        "## 3. 그 밖의 파일",
        "",
        "- `hotels/<slug>/cover.svg`, `hero-shanghai.svg` — 이전 자체 제작 SVG 일러스트. 사진이 없을 때만 쓰는 폴백(현재 어떤 페이지에서도 참조하지 않음).",
        "- `pins/<pin-id>.jpg` — 핀터레스트용 1000×1500(2:3) 핀 이미지 47장 (`tools/make_pins.py`로 생성; 도시별 그라디언트+스카이라인 일러스트, 사진 아님).",
        "- `../assets/img/favicon.svg`, `../assets/img/logo.svg` — 사이트 아이콘/로고.",
        "",
        "## 4. 사진 교체·추가",
        "",
        "- 호텔 대표 사진: `images/hotels/<slug>/cover.jpg`(1200×675) + `data/hotels/<slug>.json`의 `cover` 크레딧 → `python3 tools/build.py`.",
        "- 도시 히어로: `images/hero-<city>.jpg`(1200×900) + `data/cities/<city>.json`의 `heroPhoto` → `python3 tools/build.py`.",
        "- 원본 수집 폴더(`work-scm/city-hotels/`)에서 다시 반영하려면 `python3 tools/ingest_cities.py` → `python3 tools/build.py`.",
        "- `build.py`가 사진 존재·가로 1200px 이하·hero 4:3 / cover 16:9 비율·크레딧 필드 누락을 검증합니다.",
        "",
    ]
    (BASE / "images" / "README.md").write_text("\n".join(lines), encoding="utf-8")


AREAS_INTRO = {
    "seoul": "**Short answer:** for a first trip, stay in **Myeongdong** or **Jongno & Insadong** — shopping, street food and the palaces are walkable, and Lines 1–4 do the rest. For nightlife and cafés pick **Hongdae & Mapo**; for business or clinics pick **Gangnam & Yeoksam**; for late airport trains pick **Seoul Station**. Here is how the eight districts in this guide compare.",
    "jeju": "**Short answer:** Jeju is not one neighbourhood but a ring around a volcano — where you stay decides how much driving you do. First-timers and food travellers should base in **Tapdong & Dongmun Market** or **Yeondong** in Jeju City; beach-first trips belong at **Hamdeok** or **Jungmun**; sunrise hikers should sleep in **Seongsan**; and ocean-view staycations fit **Aewol** or **Seogwipo Old Town**. Here is how the eight areas compare.",
    "busan": "**Short answer:** for a first trip, stay at **Haeundae Beach** for the beach and aquarium, or **Seomyeon** for the Lines 1 & 2 interchange and food alleys. For night views pick **Gwangalli**; for KTX and day trips pick **Busan Station**; for old Busan's markets and harbour views pick **Nampo-dong**. Here is how the five districts in this guide compare.",
    "singapore": "**Short answer:** for a first trip, stay in **Bugis & Bras Basah** or **Chinatown** — museums, shophouses and hawker food within a 10-minute walk and two MRT lines nearby. For evening riverside dining pick **Clarke Quay**; for shopping pick **Orchard Road**; for Sentosa and Universal Studios pick **HarbourFront**; for culture and cheap food pick **Little India**; for a full-service 5-star near the sights pick **Marina Bay & Civic District**; and for coast and heritage food pick **Katong**. Here is how the eight districts compare.",
}

AREAS_NOTE = {
    "seoul": "Distances are walking distances from each hotel's listing data (December 2026). Subway line numbers follow the Seoul Metro map.",
    "jeju": "Distances and drive times come from each hotel's listing data (December 2026). Jeju has no subway — use buses 101/201/202, the 600 airport limousine, taxis or a rental car.",
    "busan": "Distances are walking distances from each hotel's listing data (December 2026). Metro line numbers follow the Busan Metro map.",
    "singapore": "Distances are walking distances from each hotel's listing data (December 2026). MRT line names follow the Singapore MRT map.",
}

AREA_PICK_BULLETS = {
    "seoul": [
        "**First time in Seoul:** Myeongdong or Jongno & Insadong — the classic sights are walkable and the subway is 3–5 minutes away.",
        "**Arriving late or leaving early:** Seoul Station for the AREX airport train and KTX, or Dongdaemun for airport-bus arrivals.",
        "**Longer stays & families:** Euljiro & Sewoon — every room has a washing machine, dryer and kitchen sink.",
        "**Nightlife & cafés:** Hongdae & Mapo, or Itaewon for restaurants and the Hannam-dong galleries.",
        "**Business & clinics:** Gangnam & Yeoksam on Teheran-ro.",
    ],
    "jeju": [
        "**First timers & food:** Tapdong & Dongmun Market — seafront walk, Black Pork Street and Dongmun Market on foot, 10–15 minutes from the airport.",
        "**Early flight or late arrival:** Jeju Airport & Doryeong-ro, or Yeondong & Nohyeong — 5–10 minutes from the terminal.",
        "**Beach-first trip:** Hamdeok Beach in the east, 25–30 minutes from the airport.",
        "**Sunrise hike & Udo:** Seongsan — 1.3 km from Seongsan Ilchulbong and 20 minutes from the ferry.",
        "**Ocean-view staycation:** Aewol on the west coast (20–25 minutes by car) or Jungmun in the south (50–60 minutes).",
        "**Resort district or Olle Market:** Jungmun Tourist Complex, or Seogwipo Old Town for Olle Market and the waterfalls.",
    ],
    "busan": [
        "**First time in Busan:** Haeundae Beach — 210 m to the sand from Best Western, with the aquarium and food streets on foot.",
        "**Night views & couples:** Gwangalli Beach for Gwangan Bridge views, drone shows and the café strip.",
        "**Shopping & cheap transit:** Seomyeon, the Lines 1 & 2 interchange with food alleys and department stores.",
        "**KTX / SRT stopover:** Busan Station — Ramada Encore is 100 m from the lobby.",
        "**Old Busan & street food:** Nampo-dong & Yeongdo Harbor — Jagalchi Market, BIFF Square and Busan Tower.",
    ],
    "singapore": [
        "**First time in Singapore:** Bugis & Bras Basah or Chinatown & Tanjong Pagar — museums, shophouses, hawker centres and the MRT on foot.",
        "**Families with kids:** HarbourFront (Sentosa Express from VivoCity) or Clarke Quay (5-star with a pool slide).",
        "**Shopping:** Orchard Road — Yotel sits 330 m from Orchard MRT.",
        "**Culture & affordable food:** Little India & Lavender — Farrer Park MRT is on the North East Line straight to Chinatown and HarbourFront.",
        "**Full-service 5-star near the sights:** Marina Bay & Civic District — city Hall, CHIJMES, the National Gallery and Suntec within 10 minutes.",
        "**East Coast & heritage food:** Katong & Joo Chiat — Peranakan shophouses, laksa and East Coast Park.",
    ],
}


if __name__ == "__main__":
    sys.exit(main())
