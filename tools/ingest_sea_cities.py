#!/usr/bin/env python3
"""
Ingest the Chiang Mai and Nha Trang hotel data into the Asia Budget Stays layout.

Usage (from the en-travel-blog folder):
    python3 tools/ingest_sea_cities.py [--src ../../city-hotels]

Inputs
  <src>/chiangmai/hotels.json + <src>/chiangmai-photos/<slug>/01..10.jpg + chiangmai/hero.jpg
  <src>/nhatrang/hotels.json  + <src>/nhatrang-photos/<slug>/01..10.jpg  + nhatrang/hero.jpg

Outputs (inside the en-travel-blog repo)
  data/cities/chiangmai.json, data/cities/nhatrang.json   city metadata + pillar guide content
  data/hotels/<slug>.json                                 20 hotel records (10 + 10)
  images/hero-chiangmai.jpg, images/hero-nhatrang.jpg     1200x900 (4:3) Pexels city heroes
  images/hotels/<slug>/cover.jpg                          1200x675 (16:9) real hotel photo
  images/hotels/<slug>/photo-2..photo-8.jpg               1000x750 (4:3) gallery photos
  images/README.md                                        photo provenance (all cities)

This script is idempotent. After it, run `python3 tools/build.py` and
`python3 tools/make_pins.py`.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re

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


def crop_ratio(im: Image.Image, ratio: float) -> Image.Image:
    w, h = im.size
    if w / h > ratio:
        new_w = int(round(h * ratio))
        left = (w - new_w) // 2
        im = im.crop((left, 0, left + new_w, h))
    elif w / h < ratio:
        new_h = int(round(w / ratio))
        top = (h - new_h) // 2
        im = im.crop((0, top, w, top + new_h))
    return im


def save_crop(src: pathlib.Path, dst: pathlib.Path, ratio: float, width: int,
              quality: int = 84) -> tuple[int, int]:
    im = Image.open(src).convert("RGB")
    im = crop_ratio(im, ratio).resize((width, int(round(width / ratio))), Image.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, "JPEG", quality=quality, optimize=True, progressive=True)
    return im.size


def norm_cm_dist(d: str) -> str:
    d = str(d).strip()
    m = re.fullmatch(r"(<)?\s*([\d.]+)\s*(km|m)", d)
    if not m:
        return d
    return f"{m.group(1) or ''}{m.group(2)} {m.group(3)}"


def nt_dist_m(text: str) -> float | None:
    """Convert a Trip.com 'ft' / 'mile' distance string to metres."""
    m = re.match(r"\s*([\d.]+)\s*(ft|miles?|km|m)\b", str(text))
    if not m:
        return None
    val, unit = float(m.group(1)), m.group(2)
    if unit == "ft":
        return val * 0.3048
    if unit.startswith("mile"):
        return val * 1609.344
    if unit == "km":
        return val * 1000.0
    return val


def fmt_m(m: float) -> str:
    if m < 1000:
        step = 10 if m >= 100 else 5
        return f"{int(round(m / step) * step)} m"
    return f"{m / 1000:.1f} km"


# --------------------------------------------------------------------------
# City metadata
# --------------------------------------------------------------------------

CM_CITY = {
    "slug": "chiangmai",
    "order": 6,
    "tripUrlSlug": "chiang-mai",
    "name": "Chiang Mai",
    "name_local": "เชียงใหม่",
    "nameLocalLang": "th",
    "country": "Thailand",
    "countryCode": "TH",
    "timezone": "Asia/Bangkok",
    "timezoneLabel": "Indochina Time (ICT)",
    "addressLang": None,
    "addressLabel": "Address",
    "currency": "KRW",
    "transitLabel": "Landmark",
    "transitFactLabel": "Nearest landmark on foot",
    "cardBlurb": "Temples, Nimman cafés and the Night Bazaar — 10 newly opened or renovated Chiang Mai hotels from $36 a night.",
    "cardTagline": "Five districts · Nimman to the Ping River",
    "heroImage": "images/hero-chiangmai.jpg",
    "heroPhoto": {
        "alt": "Wat Phra That Doi Suthep's golden chedi lit up at night under a crescent moon, Chiang Mai, Thailand",
        "caption": "Wat Phra That Doi Suthep's golden chedi at night — illustrative city photo (not a hotel).",
        "photographer": "Alberto Capparelli",
        "photographer_url": "https://www.pexels.com/@latuna/",
        "source": "Pexels",
        "source_url": "https://www.pexels.com/photo/wat-phra-that-doi-suthep-temple-in-thailand-10496888/",
    },
    "pillarSlug": "where-to-stay-in-chiangmai-on-a-budget",
    "source": "city-hotels/chiangmai/hotels.json",
}

NT_CITY = {
    "slug": "nhatrang",
    "order": 7,
    "tripUrlSlug": "nha-trang",
    "name": "Nha Trang",
    "name_local": "Nha Trang",
    "nameLocalLang": None,
    "country": "Vietnam",
    "countryCode": "VN",
    "timezone": "Asia/Ho_Chi_Minh",
    "timezoneLabel": "Indochina Time (ICT)",
    "addressLang": None,
    "addressLabel": "Address",
    "currency": "USD",
    "transitLabel": "Beach",
    "transitFactLabel": "Beach & airport",
    "cardBlurb": "Vietnam's beach city: a 6 km sandy bay, a rooftop-pool 5-star from $44 and two Cam Ranh resorts — 10 new or refreshed hotels from $34.",
    "cardTagline": "Beachfront, city centre & Cam Ranh resorts",
    "heroImage": "images/hero-nhatrang.jpg",
    "heroPhoto": {
        "alt": "Tran Phu Bridge across the Cai River with Nha Trang's coastal skyline and mountains behind, Vietnam",
        "caption": "Tran Phu Bridge and Nha Trang's coastal skyline — illustrative city photo (not a hotel).",
        "photographer": "Thanh-Thang Phan",
        "photographer_url": "https://www.pexels.com/@thanh-thang-phan-96601769/",
        "source": "Pexels",
        "source_url": "https://www.pexels.com/photo/panoramic-view-of-nha-trang-vietnam-coastal-cityscape-37278813/",
    },
    "pillarSlug": "where-to-stay-in-nhatrang-on-a-budget",
    "source": "city-hotels/nhatrang/hotels.json",
}

# --------------------------------------------------------------------------
# Area labels (short chips)
# --------------------------------------------------------------------------

CM_AREA_SHORT = {
    "nimman": "Nimmanhaemin",
    "huay-kaew": "Huay Kaew",
    "old-city": "Old City & Tha Phae Gate",
    "night-bazaar": "Night Bazaar & Chang Klan",
    "riverside": "Ping River",
}

NT_AREA_SHORT = {
    "tran-phu-beach-city-center": "Tran Phu Beach · City Centre",
    "tran-phu-beach-north": "Tran Phu Beach (north)",
    "tran-phu-beach-beachfront": "Tran Phu Beach (beachfront)",
    "city-center": "City Centre",
    "loc-tho-city-center": "City Centre (Loc Tho)",
    "pham-van-dong-beach": "Pham Van Dong Beach",
    "hon-chong-pham-van-dong": "Hon Chong · Pham Van Dong",
    "cam-ranh-resort": "Cam Ranh Peninsula",
}

# --------------------------------------------------------------------------
# Transit blocks for the cities without a metro
# --------------------------------------------------------------------------

# Chiang Mai: (nearest landmark, distance text, walk minutes)
CM_LANDMARK = {
    "nimman-bed-at-9": ("Nimmanhaemin Road", "250 m", 3),
    "stay-collection-nimman-chiangmai": ("One Nimman", "300 m", 4),
    "the-clover-hotel": ("Chiang Mai International Exhibition & Convention Centre", "910 m", 11),
    "holiday-garden-hotel-and-resort": ("MAYA Lifestyle Shopping Center", "630 m", 8),
    "na-u-hotel": ("Nong Buak Haad Park", "320 m", 4),
    "kodchasri-thani-heritage-collections": ("Chiang Mai Gate", "340 m", 4),
    "lantern-chiang-mai-night-bazaar-hotel": ("Anusarn Market", "330 m", 4),
    "por-kotchasarn": ("Tha Phae Gate", "<100 m", 1),
    "rimping-village": ("Khua Lek (Iron Bridge)", "290 m", 4),
    "river-view-village-chiang-mai": ("Kalare Night Bazaar", "470 m", 6),
}

# Nha Trang: (beach station, airport line text, distance text, walk text, walk minutes, note)
NT_TRANSIT = {
    "panama-nha-trang-hotel": (
        "Nha Trang Beach", "Cam Ranh Airport 37.5 km", "300 m", "4 min walk", 4,
        "Nha Trang has no metro. Nha Trang Beach is 300 m away (4 min on foot); Tram Huong Tower and the night market are a few blocks inland. Cam Ranh International Airport (CXR) is 37.5 km south and Nha Trang Railway Station is 2.0 km away.",
    ),
    "iconique-hotel-nha-trang": (
        "Nha Trang Beach", "Cam Ranh Airport 40.3 km", "300 m", "4 min walk", 4,
        "Nha Trang has no metro. The hotel sits at the northern end of Nha Trang Beach — 300 m (4 min on foot) from the sand and 640 m from Tram Huong Tower. Cam Ranh International Airport (CXR) is 40.3 km south and Nha Trang Railway Station is 2.8 km away.",
    ),
    "starcity-bayfront-nha-trang-hotel": (
        "Tran Phu Beach", "Cam Ranh Airport 36.6 km", "50 m", "1 min walk", 1,
        "Nha Trang has no metro. The hotel is directly across Trần Phú road from Tran Phu Beach — about 50 m (1 min on foot) — beside Vincom Plaza and 550 m from Tram Huong Tower. Cam Ranh International Airport (CXR) is 36.6 km south and Nha Trang Railway Station is 2.6 km away.",
    ),
    "novotel-nha-trang": (
        "Tran Phu Beach", "Cam Ranh Airport 37.0 km", "50 m", "1 min walk", 1,
        "Nha Trang has no metro. The hotel is on Trần Phú opposite Tran Phu Beach — about 50 m (1 min on foot) — and 120 m from Tram Huong Tower. Cam Ranh International Airport (CXR) is 37.0 km south and Nha Trang Railway Station is 2.0 km away.",
    ),
    "grand-tourane-nha-trang-hotel": (
        "Nha Trang Beach", "Cam Ranh Airport 37.5 km", "350 m", "5 min walk", 5,
        "Nha Trang has no metro. Nha Trang Beach is 350 m from the door (5 min on foot) — the hotel is one street back from the beachfront at 23 Hùng Vương, 300 m from Tram Huong Tower. Cam Ranh International Airport (CXR) is 37.5 km south and Nha Trang Railway Station is 2.2 km away.",
    ),
    "december-hotel-nha-trang": (
        "Nha Trang Beach", "Cam Ranh Airport 36.7 km", "400 m", "5 min walk", 5,
        "Nha Trang has no metro. Nha Trang Beach is 400 m away (5 min on foot) in Lộc Thọ, 730 m from Tram Huong Tower. Cam Ranh International Airport (CXR) is 36.7 km south and Nha Trang Railway Station is 3.0 km away.",
    ),
    "daphovina-hotel": (
        "Pham Van Dong Beach", "Cam Ranh Airport 42.3 km", "about 400 m", "5 min walk", 5,
        "Nha Trang has no metro. Pham Van Dong Beach is about a 5-minute walk (roughly 400 m) from this quiet northern address, 4.5 km north of Tram Huong Tower. Cam Ranh International Airport (CXR) is 42.3 km south and Nha Trang Railway Station is 4.8 km away.",
    ),
    "hon-chong-retreat-hotel": (
        "Bãi Dương · Hòn Chồng Beach", "Cam Ranh Airport 40.6 km", "230 m", "4 min walk", 4,
        "Nha Trang has no metro. Bãi Dương · Hòn Chồng Beach is 230 m away (4 min on foot), one row back from the water and 4.1 km north of Tram Huong Tower. Cam Ranh International Airport (CXR) is 40.6 km south and Nha Trang Railway Station is 4.4 km away.",
    ),
    "ana-mandara-cam-ranh": (
        "Private Cam Ranh beach", "Cam Ranh Airport 11.7 km", "on site", "1 min walk", 1,
        "Nha Trang has no metro. The resort has its own private beach directly in front of the rooms, 11.7 km from Cam Ranh International Airport (CXR) and 17.5 km (about 50 minutes by car) south of Tram Huong Tower and downtown Nha Trang. Ga Suối Cát railway station is 13.9 km away.",
    ),
    "amiana-resort-cam-ranh": (
        "Bai Dai Beach", "Cam Ranh Airport 19.3 km", "100 m", "2 min walk", 2,
        "Nha Trang has no metro. Bai Dai Beach is about 100 m from the hotel and private to the resort; a free shuttle runs daily to downtown Nha Trang, 14.9 km north. Cam Ranh International Airport (CXR) is 19.3 km away — about a 15-minute drive per Trip.com — and Ga Suối Cát railway station is 16.9 km away.",
    ),
}

# --------------------------------------------------------------------------
# Nha Trang hotels — authored English review copy
# (the source record has the facts; these blocks supply the review prose)
# --------------------------------------------------------------------------

NT_HOTELS: dict[str, dict] = {
    "panama-nha-trang-hotel": {
        "page_title": "PANAMA Nha Trang Review (2027): A $54 Rooftop-Pool 5-Star 300 m From the Beach",
        "meta_description": "PANAMA Nha Trang: opened 2024, 273 rooms, 5-star, Trip.com 9.4/10 (1,866 reviews). 300 m from Nha Trang Beach, 250 m from Tram Huong Tower. Jan–Mar avg ₩71,582 ($54). Downsides and booking links.",
        "h1": "PANAMA Nha Trang Review: A 2024-Built 5-Star With a Rooftop Pool 300 m From the Beach",
        "dek": "A 273-room 5-star on Hùng Vương — a 30th-floor rooftop pool, ocean-view balconies and the beach and night market on foot.",
        "kicker": "Tran Phu Beach · City Centre · Best for couples and families who want a brand-new rooftop-pool hotel near the beach and night market",
        "verdict": "PANAMA Nha Trang opened in 2024 as a 273-room 5-star on Hùng Vương, a few blocks back from Nha Trang Beach — about 300 m (4 minutes on foot) from the sand and 250 m from Tram Huong Tower. Guests score it 9.4 from 1,866 Trip.com reviews (location 9.6, cleanliness 9.4, 93% recommend; Agoda 9.1 from 6,893). The draw is the 30th-floor outdoor rooftop pool and pool bar, ocean-view balconies in several room categories and a breakfast buffet that 80% of guests rated especially highly. Every room has a bathtub. At a ₩71,582 ($54) average for Jan–Mar 2027 it is one of the best-value 5-stars in this guide — just ask for a high or inward-facing room if you sleep light, because beach-club and street noise can carry late.",
        "highlights": [
            "Trip.com 9.4/10 from 1,866 reviews — location 9.6, cleanliness 9.4, 93% recommend (Agoda 9.1 from 6,893).",
            "Opened 2024: 273 rooms, 5-star, on Hùng Vương — 300 m from Nha Trang Beach and 250 m from Tram Huong Tower.",
            "30th-floor outdoor rooftop pool, pool bar and gym, with city, sea and mountain views.",
            "Ocean-view balconies in several room types; every room has a bathtub.",
            "Breakfast buffet (06:30–09:30) that 80% of guests rated especially highly; the night market is on foot.",
        ],
        "rooms": [
            "Opened in 2024 with 273 rooms; every room has a bathtub, and some balcony rooms look straight out to sea. Room types on the Trip.com gallery include the Premier Double Room with Balcony and Ocean View, the Deluxe Twin Room with Balcony and City View and the Horizon Twin Room with Partial Sea View.",
            "Facilities include a 30th-floor outdoor rooftop pool with a pool bar, a restaurant (breakfast buffet 06:30–09:30), a bar and a gym. Location scores 9.6, and the sea-and-mountain views from the upper floors are a recurring theme in guest reviews.",
        ],
        "who_for": [
            "Couples and families who want a brand-new 5-star with a rooftop pool, 300 m from Nha Trang Beach.",
            "Travellers who want the night market and Tram Huong Tower on foot at around $54 a night.",
        ],
        "who_not": [
            "Light sleepers bothered by beach-club and street noise — ask for a high floor or an inward-facing room.",
            "Anyone who needs a walk-in shower only: bathrooms are bathtub-first.",
        ],
        "faq": [
            {"q": "How far is PANAMA Nha Trang from the beach?", "a": "About 300 m — a 4-minute walk to Nha Trang Beach. Tram Huong Tower is about 250 m away and Nha Trang Railway Station 2.0 km."},
            {"q": "Does PANAMA Nha Trang have a rooftop pool?", "a": "Yes — an outdoor pool on the 30th floor with a pool bar and views over the city, sea and mountains."},
            {"q": "How much does a room at PANAMA Nha Trang cost in 2027?", "a": "Our three weekday samples (13 Jan, 17 Feb and 10 Mar 2027) averaged ₩71,582 (about $54) a night, taxes and fees included — $51, $57 and $53 respectively."},
            {"q": "How far is PANAMA Nha Trang from Cam Ranh Airport?", "a": "Cam Ranh International Airport (CXR) is about 37.5 km south of the hotel; Nha Trang Railway Station is 2.0 km away."},
            {"q": "Is there anything to watch out for at PANAMA Nha Trang?", "a": "Two things: street and beach-club noise can carry late into the night, and bathrooms are bathtub-first with no separate shower."},
        ],
        "card_blurb": "2024-built 5-star: 30th-floor rooftop pool, 300 m from Nha Trang Beach — 9.4/10, $54 a night.",
        "tags": ["tran phu", "beach", "rooftop pool", "5-star", "opened 2024", "central", "night market"],
        "pillar_blurb": "2024-built 273-room 5-star with a 30th-floor rooftop pool, 300 m from Nha Trang Beach; Trip.com 9.4/1,866; Jan–Mar avg ₩71,582 ($54).",
        "pinterest": {
            "title": "PANAMA Nha Trang: $54 Rooftop-Pool 5-Star 300 m From the Beach",
            "description": "PANAMA Nha Trang opened in 2024 as a 273-room 5-star on Hùng Vương — 300 m from Nha Trang Beach, 250 m from Tram Huong Tower and a 30th-floor rooftop pool with sea views. See room photos, the 9.4/10 score from 1,866 reviews, the noise and bathtub caveats, and Jan–Mar 2027 rates (avg ₩71,582 / $54). #NhaTrangHotels #NhaTrang #VietnamTravel #NhaTrangBudget",
            "board": "Nha Trang Budget Hotels",
            "angle": "opened 2024 + rooftop pool + 300 m from beach",
        },
    },
    "iconique-hotel-nha-trang": {
        "page_title": "Iconique Hotel Nha Trang Review (2027): A 2025-Built 5-Star From $44 by the Beach",
        "meta_description": "Iconique Hotel Nha Trang: opened 2025, 141 rooms, 5-star, Trip.com 9.3/10 (653 reviews). 300 m from Nha Trang Beach, rooftop pool, sea-view balconies. Jan–Mar avg ₩58,652 ($44). Downsides and booking links.",
        "h1": "Iconique Hotel Nha Trang Review: A New 2025 5-Star 300 m From the Sand From $44",
        "dek": "A 141-room 5-star new build at the quiet northern end of Nha Trang Beach — rooftop pool, sea-view balconies and the lowest 5-star rate in this guide.",
        "kicker": "Tran Phu Beach (north) · Best for travellers who want a 2025-built 5-star by the beach for around $44 a night",
        "verdict": "Iconique Hotel Nha Trang opened in August 2025 with 141 rooms at 45 Trần Quang Khải, at the quieter northern end of Nha Trang Beach: the sea is across the road, about 300 m (4 minutes' walk) from the sand, and Tram Huong Tower is 640 m away. Guests rate it 9.3 from 653 Trip.com reviews (location 9.4, cleanliness 9.4, 92% recommend; Agoda 9.1 from 1,227). There is a rooftop pool with a poolside bar and restaurant, a spa, a gym and a kids' club; rooms include sea-view, partial-sea-view and balcony categories, and the breakfast spread — pho, beef stew, sushi, dumplings and pastries — gets consistent praise. At ₩58,652 ($44) average it is the cheapest 5-star in this guide. The catches: weak soundproofing (road traffic, plus a construction site about 100 m away), a small pool and slow lifts.",
        "highlights": [
            "Opened August 2025: 141 rooms, 5-star, right across from the sea at the northern end of Nha Trang Beach.",
            "Trip.com 9.3/10 from 653 reviews — location 9.4, cleanliness 9.4, 92% recommend (Agoda 9.1 from 1,227).",
            "Ocean, side-sea and beach views from rooms and balconies; the sound of waves.",
            "Rooftop pool, poolside bar and restaurant, spa, gym and kids' club.",
            "Breakfast spread of Vietnamese pho, beef stew, sushi, dumplings and fresh pastries — 212 guests praised it; 300 m (4 min) from the sand.",
        ],
        "rooms": [
            "Opened in August 2025 with 141 rooms, including ocean-view and partial-sea-view categories. Room types on the Trip.com gallery include the Senior Deluxe Double with Balcony and the Signature Partial Seaview with Balcony Double.",
            "Facilities include a rooftop outdoor pool with a poolside bar and restaurant, a spa, a gym and a kids' club. The breakfast area serves Vietnamese pho, beef stew, sushi, dumplings, fresh pastries and coffee.",
        ],
        "who_for": [
            "Travellers who want a brand-new 5-star steps from the beach for around $44 a night.",
            "Couples and families who value a sea view, a rooftop pool and a strong breakfast spread.",
        ],
        "who_not": [
            "Light sleepers — soundproofing is weak and a construction site was about 100 m away.",
            "Guests who want to be in the middle of the night-market strip: Tram Huong Tower is a 10-minute-plus walk.",
        ],
        "faq": [
            {"q": "How far is Iconique Hotel Nha Trang from the beach?", "a": "About 300 m — a 4-minute walk. The hotel sits at the northern end of Nha Trang Beach on Trần Quang Khải; Tram Huong Tower is about 640 m away."},
            {"q": "When did Iconique Hotel Nha Trang open?", "a": "In August 2025. It has 141 rooms, a rooftop pool, spa, gym and kids' club."},
            {"q": "How much does a night at Iconique Hotel Nha Trang cost?", "a": "Our Jan–Mar 2027 weekday samples averaged ₩58,652 (about $44): $44 on 13 Jan, $48 on 17 Feb and $40 on 10 Mar, taxes and fees included."},
            {"q": "What is the catch at Iconique Hotel Nha Trang?", "a": "Soundproofing is weak — road traffic and construction about 100 m away reach the balcony rooms — and the pool is small with slow lifts."},
        ],
        "card_blurb": "New 2025 5-star 300 m from the sand: rooftop pool, sea views — $44 a night, the best 5-star value.",
        "tags": ["tran phu", "beach", "5-star", "opened 2025", "rooftop pool", "ocean view"],
        "pillar_blurb": "2025-built 141-room 5-star by the north end of Nha Trang Beach, rooftop pool and sea-view balconies; Trip.com 9.3/653; Jan–Mar avg ₩58,652 ($44).",
        "pinterest": {
            "title": "Iconique Hotel Nha Trang: $44 New 2025 5-Star 300 m From the Beach",
            "description": "Iconique Hotel Nha Trang opened in August 2025 with 141 rooms at the quiet northern end of Nha Trang Beach — 300 m from the sand, a rooftop pool, sea-view balconies, spa and kids' club. See room photos, the 9.3/10 score from 653 reviews, the soundproofing caveat and Jan–Mar 2027 rates (avg ₩58,652 / $44). #NhaTrangHotels #NhaTrang #VietnamTravel #NhaTrangBudget",
            "board": "Nha Trang Budget Hotels",
            "angle": "new 2025 5-star + cheapest 5-star rate",
        },
    },
    "starcity-bayfront-nha-trang-hotel": {
        "page_title": "Starcity Bayfront Nha Trang Review (2027): Beachfront 5-Star From $52",
        "meta_description": "Starcity Bayfront Nha Trang: opened 2016, renovated 2022, 203 rooms, Trip.com 9.4/10 (701 reviews). 50 m from Tran Phu Beach, next to Vincom Plaza. Jan–Mar avg ₩69,716 ($52). Downsides and links.",
        "h1": "Starcity Bayfront Nha Trang Review: A 5-Star Across the Road From Tran Phu Beach for $52",
        "dek": "The closest beach address in this guide — 50 m from the sand and beside Vincom Plaza — in a 203-room tower renovated in 2022.",
        "kicker": "Tran Phu Beach (beachfront) · Best for travellers who want to step out of the hotel onto the beach, with Vincom Plaza and the night market on foot",
        "verdict": "Starcity Bayfront Nha Trang sits at 74 Trần Phú, directly across the road from Tran Phu Beach — about 50 m, a one-minute walk — and right beside Vincom Plaza. The 203-room 5-star opened in 2016 and was renovated in 2022. Trip.com guests rate it 9.4 from 701 reviews (location 9.7, cleanliness 9.4, 94% recommend; Agoda 8.9 from 6,928). Sea-view rooms, upper-floor rooms and the breakfast room look out over Nha Trang Bay; there is an outdoor pool with separate adult and children's pools, a poolside bar, a spa with sauna and steam room, and a breakfast buffet that 86% of guests rated especially highly. At ₩69,716 ($52) average it is the cheapest way to step out of a hotel onto the sand. Light sleepers should note the busy road, and the pool is smaller and deeper than pictures suggest.",
        "highlights": [
            "Trip.com 9.4/10 from 701 reviews — location 9.7, cleanliness 9.4, 94% recommend (Agoda 8.9 from 6,928).",
            "50 m (1 min walk) from Tran Phu Beach, directly opposite the sand, and next to Vincom Plaza.",
            "Sea-view rooms, upper-floor rooms and the breakfast room look out over Nha Trang Bay and the sunrise.",
            "Outdoor pool with separate adult and children's pools, sun loungers and a poolside bar; spa with sauna and steam room.",
            "Breakfast buffet overlooking the beach (86% of guests rated it especially highly), plus a gaming area.",
        ],
        "rooms": [
            "Opened in 2016 and renovated in 2022, with 203 rooms. Sea-view rooms and upper floors look over Nha Trang Bay, the beach and the sunrise; the breakfast area faces the sea too.",
            "Facilities include an outdoor pool with separate adult and children's pools, sun loungers and a poolside bar, a spa with sauna and steam room, a restaurant and a games area.",
        ],
        "who_for": [
            "Beach-first travellers who want the sand 50 m from the door.",
            "Shoppers and families who want Vincom Plaza and the night market on foot.",
        ],
        "who_not": [
            "Light sleepers — the hotel sits on the busy Trần Phú road.",
            "Families with small children expecting a shallow paddling pool: the pool is smaller and deeper than expected.",
        ],
        "faq": [
            {"q": "How far is Starcity Bayfront Nha Trang from the beach?", "a": "About 50 m — a one-minute walk. It is directly opposite Tran Phu Beach at 74 Trần Phú, next to Vincom Plaza."},
            {"q": "Does Starcity Bayfront Nha Trang have a pool?", "a": "Yes — an outdoor pool with separate adult and children's pools, sun loungers and a poolside bar, plus a spa with sauna and steam room."},
            {"q": "How much does a night at Starcity Bayfront cost in 2027?", "a": "Our weekday samples averaged ₩69,716 (about $52) a night: $54 on 13 Jan, $51 on 17 Feb and $52 on 10 Mar, taxes and fees included."},
            {"q": "What should I know before booking Starcity Bayfront?", "a": "It sits on the busy Trần Phú road, so noise can reach the rooms, and the pool is smaller and deeper than it looks — less suited to small children."},
        ],
        "card_blurb": "5-star right across from Tran Phu Beach (50 m), next to Vincom Plaza — $52 a night.",
        "tags": ["tran phu", "beachfront", "5-star", "renovated 2022", "vincom", "pool"],
        "pillar_blurb": "Beachfront 203-room 5-star (2016, renovated 2022) 50 m from Tran Phu Beach and beside Vincom Plaza; Trip.com 9.4/701; Jan–Mar avg ₩69,716 ($52).",
        "pinterest": {
            "title": "Starcity Bayfront Nha Trang: $52 5-Star Across From Tran Phu Beach",
            "description": "Starcity Bayfront Nha Trang sits directly across Trần Phú road from Tran Phu Beach (50 m) beside Vincom Plaza — a 203-room 5-star opened in 2016 and renovated in 2022. See sea-view room photos, the 9.4/10 score from 701 reviews, the road-noise caveat and Jan–Mar 2027 rates (avg ₩69,716 / $52). #NhaTrangHotels #NhaTrang #VietnamTravel #BeachfrontHotel",
            "board": "Nha Trang Budget Hotels",
            "angle": "beachfront 50 m + Vincom Plaza",
        },
    },
    "novotel-nha-trang": {
        "page_title": "Novotel Nha Trang Review (2027): A Beachfront 4-Star Renovated in 2025 From $80",
        "meta_description": "Novotel Nha Trang: opened 2008, renovated 2025, 154 rooms, Trip.com 9.4/10 (564 reviews). On the Tran Phu beachfront, 120 m from Tram Huong Tower, 17th-floor ocean terrace. Jan–Mar avg ₩106,640 ($80). Downsides and links.",
        "h1": "Novotel Nha Trang Review: Beachfront Chain Comfort, Renovated in 2025, From $80",
        "dek": "An international 4-star right on Trần Phú with a rooftop ocean-view terrace and the night market five minutes away — rates swing by $25 across our dates, so pick your dates carefully.",
        "kicker": "Tran Phu Beach (beachfront) · Best for travellers who value international-chain consistency and a beachfront address",
        "verdict": "Novotel Nha Trang is the international-chain option on the beachfront: 50 Trần Phú, 50 m from the sand and about 120 m from Tram Huong Tower. The 154-room 4-star opened in 2008 and was renovated in 2025. Guests score it 9.4 from 564 Trip.com reviews (location 9.7, cleanliness 9.5, 92% recommend; Agoda 8.9 from 3,959). What you get is consistency — friendly staff rated higher than 81% of properties in the area, an outdoor pool, a 17th-floor ocean-view terrace with a complimentary sunbed, and the night market 850 ft away. At ₩106,640 ($80) average it is the priciest city-centre pick here, and rates swing from $69 to $94 across our three dates. Some guests still find the rooms and corridors dated despite the renovation, and breakfast is considered average.",
        "highlights": [
            "Trip.com 9.4/10 from 564 reviews — location 9.7, cleanliness 9.5, 92% recommend (Agoda 8.9 from 3,959).",
            "Beachfront on Trần Phú: 50 m from the sand and about 120 m from Tram Huong Tower.",
            "Renovated in 2025; the 154-room building dates from 2008.",
            "17th-floor ocean-view terrace with a complimentary sunbed, an outdoor pool and a restaurant.",
            "International-chain service: staff are rated higher than 81% of properties in the area.",
        ],
        "rooms": [
            "Opened in 2008 and renovated in 2025, with 154 rooms. The building is a familiar mid-rise tower on Trần Phú; the 17th-floor terrace has an ocean view and a complimentary sunbed for guests.",
            "Facilities include an outdoor pool, a restaurant (breakfast is included in some rates; guests call it average) and 24-hour front desk service. Guests rate cleanliness 9.5 and location 9.7.",
        ],
        "who_for": [
            "Travellers who value international-chain consistency on a beachfront address.",
            "Guests who want the night market and Tram Huong Tower in easy walking distance.",
        ],
        "who_not": [
            "Budget travellers — at about $80 a night it is the priciest city-centre hotel in this guide.",
            "Travellers who want a brand-new building; this one dates from 2008.",
        ],
        "faq": [
            {"q": "How far is Novotel Nha Trang from the beach?", "a": "About 50 m — the hotel is on Trần Phú, directly in front of the beach, and about 120 m from Tram Huong Tower."},
            {"q": "Was Novotel Nha Trang recently renovated?", "a": "Yes — Trip.com lists a 2025 renovation. The building itself opened in 2008."},
            {"q": "How much does Novotel Nha Trang cost in 2027?", "a": "Our three weekday samples averaged ₩106,640 (about $80): $94 on 13 Jan, $69 on 17 Feb and $77 on 10 Mar, taxes included. Rates move with demand."},
            {"q": "What is the catch at Novotel Nha Trang?", "a": "Some guests still find the rooms and corridors dated despite the 2025 renovation, and breakfast is considered average."},
        ],
        "card_blurb": "Beachfront Novotel on Trần Phú, renovated 2025: 17th-floor ocean terrace — $80 a night.",
        "tags": ["tran phu", "beachfront", "4-star", "novotel", "renovated 2025", "ocean terrace"],
        "pillar_blurb": "Beachfront Novotel (2008, renovated 2025) on Trần Phú with a 17th-floor ocean terrace; Trip.com 9.4/564; Jan–Mar avg ₩106,640 ($80).",
        "pinterest": {
            "title": "Novotel Nha Trang: $80 Beachfront 4-Star Renovated in 2025",
            "description": "Novotel Nha Trang is the international-chain pick right on Trần Phú — 50 m from the sand, 120 m from Tram Huong Tower, with a 17th-floor ocean-view terrace and a pool. See the 2025 renovation, the 9.4/10 score from 564 reviews, rate swings from $69 to $94, and Jan–Mar 2027 samples (avg ₩106,640 / $80). #NhaTrangHotels #NhaTrang #VietnamTravel #BeachfrontHotel",
            "board": "Nha Trang Budget Hotels",
            "angle": "beachfront + Novotel + 2025 renovation",
        },
    },
    "grand-tourane-nha-trang-hotel": {
        "page_title": "Grand Tourane Nha Trang Review (2027): A $44 4-Star With a 21st-Floor Infinity Pool",
        "meta_description": "Grand Tourane Nha Trang: opened 2023, 152 rooms, 4-star, Trip.com 9.1/10 (2,449 reviews). 350 m from Nha Trang Beach, 21st-floor infinity pool, bathtub and separate shower. Jan–Mar avg ₩58,652 ($44). Downsides and links.",
        "h1": "Grand Tourane Nha Trang Review: A 2023-Built 4-Star With a Rooftop Infinity Pool for $44",
        "dek": "One street back from the beach, with a 21st-floor infinity pool, a 20th-floor spa and roomy rooms with separate bathtub and shower — the value pick of the city centre.",
        "kicker": "City Centre · Best for value travellers who want a rooftop infinity pool and roomy rooms for about $44",
        "verdict": "Grand Tourane Nha Trang opened in 2023 with 152 rooms on Hùng Vương, one street back from the beach: Nha Trang Beach is about 350 m (5 minutes' walk) and Tram Huong Tower 300 m. The 4-star's selling points are high up — a 21st-floor infinity pool with ocean and sunset views, a rooftop bar and a spa on the 20th floor. Rooms are roomy by city standards and the bathrooms have a bathtub and a separate shower. With 2,449 Trip.com reviews and a 9.1 score (location 9.5, 88% recommend; Agoda 8.9 from 5,451) it has the biggest review base in this guide, and at ₩58,652 ($44) average it is the value pick of the city centre. Cleanliness (8.8) is the lowest sub-score, guests have reported weak shower pressure and the rooftop pool closing without notice, and front-desk flexibility on early check-in has been limited.",
        "highlights": [
            "Opened 2023: 152 rooms, 4-star, one street back from the beach — 350 m (5 min) from Nha Trang Beach.",
            "21st-floor infinity pool, rooftop bar and 20th-floor spa, with sunset and city views.",
            "Bathrooms with a bathtub and a separate shower.",
            "Trip.com 9.1/10 from 2,449 reviews — location 9.5 (Agoda 8.9 from 5,451), the biggest review base in this guide.",
            "Room types on the gallery include doubles with balconies and a room with two double beds.",
        ],
        "rooms": [
            "Opened in 2023 with 152 rooms. Bathrooms have a bathtub and a separate shower; the gallery shows doubles with balconies facing the pool and a room with two double beds for friends or families.",
            "Facilities include the 21st-floor infinity pool, a rooftop bar, a 20th-floor spa and a restaurant. Rooms include a desk, a large window or balcony and air-conditioning.",
        ],
        "who_for": [
            "Value travellers who want a rooftop infinity pool and a 4-star room for about $44.",
            "Guests who prefer a bathtub and a separate shower.",
        ],
        "who_not": [
            "Guests who expect spotless housekeeping — cleanliness scores 8.8, the lowest sub-score.",
            "Travellers who need a guaranteed pool opening: guests have reported maintenance closures without warning.",
        ],
        "faq": [
            {"q": "How far is Grand Tourane Nha Trang from the beach?", "a": "About 350 m — a 5-minute walk to Nha Trang Beach. It is at 23 Hùng Vương, one street back from the beachfront, about 300 m from Tram Huong Tower."},
            {"q": "Does Grand Tourane Nha Trang have an infinity pool?", "a": "Yes — an infinity pool on the 21st floor with ocean and sunset views, plus a rooftop bar and a spa on the 20th floor."},
            {"q": "How much does Grand Tourane Nha Trang cost in 2027?", "a": "Our weekday samples averaged ₩58,652 (about $44): $45 on 13 Jan, $43 on 17 Feb and $44 on 10 Mar, taxes and fees included."},
            {"q": "What is the catch at Grand Tourane Nha Trang?", "a": "Cleanliness (8.8) is the lowest score among the categories, guests have reported weak shower water pressure, and the rooftop pool has closed for maintenance without warning."},
        ],
        "card_blurb": "2023-built 4-star one street back from the beach: 21st-floor infinity pool — $44 a night.",
        "tags": ["city center", "4-star", "opened 2023", "infinity pool", "rooftop bar", "value"],
        "pillar_blurb": "2023-built 152-room 4-star one street back from Nha Trang Beach, with a 21st-floor infinity pool; Trip.com 9.1/2,449; Jan–Mar avg ₩58,652 ($44).",
        "pinterest": {
            "title": "Grand Tourane Nha Trang: $44 4-Star With a 21st-Floor Infinity Pool",
            "description": "Grand Tourane Nha Trang opened in 2023 with 152 rooms one street back from the beach — 350 m from Nha Trang Beach, a 21st-floor infinity pool, rooftop bar and spa, with bathtub and separate shower. See the room photos, 9.1/10 score from 2,449 reviews, the cleanliness caveat and Jan–Mar 2027 rates (avg ₩58,652 / $44). #NhaTrangHotels #NhaTrang #VietnamTravel #NhaTrangBudget",
            "board": "Nha Trang Budget Hotels",
            "angle": "infinity pool + value 4-star",
        },
    },
    "december-hotel-nha-trang": {
        "page_title": "December Hotel Review (2027): Nha Trang's 9.5-Rated 5-Star From $63",
        "meta_description": "December Hotel Nha Trang: opened 2022, 246 rooms, 5-star, Trip.com 9.5/10 (441 reviews) — the highest score in town. 400 m from Nha Trang Beach, rooftop infinity pool. Jan–Mar avg ₩84,379 ($63). Downsides and links.",
        "h1": "December Hotel Review: Nha Trang's Highest-Rated 5-Star, With a Sunset Infinity Pool From $63",
        "dek": "A 246-room tower in Lộc Thọ with the top Trip.com score in this guide, a rooftop infinity pool for sunset and the beach five minutes' walk away.",
        "kicker": "City Centre (Loc Tho) · Best for travellers who want the highest guest score in town and a rooftop infinity pool at sunset",
        "verdict": "December Hotel has the highest Trip.com score in this guide — 9.5 from 441 reviews, with cleanliness 9.6, location 9.6, service 9.5 and 96% of guests recommending it (Agoda 9.1 from 7,931). The 246-room 5-star opened in 2022 at 289 Nguyễn Thiện Thuật in Lộc Thọ, about 400 m (5 minutes' walk) from Nha Trang Beach and 730 m from Tram Huong Tower. The rooftop infinity pool is the postcard: sunsets over the sea with the city's lights below. Rooms come in sea-view, city-view and mountain-view types — some suites sit on the 26th floor — and 90% of guests rated breakfast especially highly. At ₩84,379 ($63) average it sits in the middle of this guide's price range. Check-in starts at 15:00, and guests mention thin sound insulation from corridors and between floors.",
        "highlights": [
            "Trip.com 9.5/10 from 441 reviews — the highest score in this guide; cleanliness 9.6, location 9.6, 96% recommend (Agoda 9.1 from 7,931).",
            "Opened 2022: 246 rooms, 5-star, 400 m (5 min) from Nha Trang Beach and 730 m from Tram Huong Tower.",
            "Rooftop infinity pool with sunset views; rooms come in sea-view, city-view and mountain-view types (some suites on the 26th floor).",
            "Breakfast rated especially highly by 90% of guests; spa, restaurant and gym on site.",
            "Front desk staffed 24/7; guests are greeted on arrival.",
        ],
        "rooms": [
            "Opened in 2022 with 246 rooms — sea-view, city-view and mountain-view types, with suites on the upper floors (some on the 26th floor). Gallery rooms include a Double Room Sea View with Balcony, a Suite with Sea View and a Double Room Mountain View with Balcony.",
            "Facilities include the rooftop infinity pool, a spa, a restaurant (breakfast rated especially highly by 90% of guests) and a gym. The front desk is staffed 24/7.",
        ],
        "who_for": [
            "Travellers who want the highest guest score in Nha Trang and a rooftop infinity pool for sunset.",
            "Guests who want the beach, night market and city centre within walking distance.",
        ],
        "who_not": [
            "Light sleepers — guests mention thin sound insulation from corridors and between floors.",
            "Anyone arriving before 15:00 and expecting an early check-in: check-in starts at 15:00.",
        ],
        "faq": [
            {"q": "How far is December Hotel from the beach?", "a": "About 400 m — a 5-minute walk to Nha Trang Beach. Tram Huong Tower is about 730 m away."},
            {"q": "Does December Hotel have a rooftop pool?", "a": "Yes — a rooftop infinity pool with sunset views over the sea and city."},
            {"q": "How much does December Hotel cost in 2027?", "a": "Our weekday samples averaged ₩84,379 (about $63): $69 on 13 Jan, $63 on 17 Feb and $58 on 10 Mar, taxes and fees included."},
            {"q": "What is the catch at December Hotel?", "a": "Guests mention thin sound insulation between floors and from the corridor (drain noise, noisy groups), breakfast is solid rather than spectacular, and check-in starts at 15:00."},
        ],
        "card_blurb": "9.5-rated 5-star in Lộc Thọ: rooftop infinity pool, beach 400 m — $63 a night.",
        "tags": ["loc tho", "5-star", "opened 2022", "infinity pool", "sunset", "highest score"],
        "pillar_blurb": "2022-built 246-room 5-star in Lộc Thọ with a rooftop infinity pool and the guide's top score; Trip.com 9.5/441; Jan–Mar avg ₩84,379 ($63).",
        "pinterest": {
            "title": "December Hotel Nha Trang: $63 5-Star With Nha Trang's Top 9.5 Score",
            "description": "December Hotel has Nha Trang's highest Trip.com score in this guide — 9.5/10 from 441 reviews — with a rooftop infinity pool for sunsets, sea-view and mountain-view rooms and the beach 400 m away. See room photos, what guests say about breakfast and soundproofing, and Jan–Mar 2027 rates (avg ₩84,379 / $63). #NhaTrangHotels #NhaTrang #VietnamTravel #NhaTrangBudget",
            "board": "Nha Trang Budget Hotels",
            "angle": "9.5 score + sunset infinity pool",
        },
    },
    "daphovina-hotel": {
        "page_title": "Daphovina Hotel Review (2027): A $34 4-Star on Nha Trang's Quiet North Shore",
        "meta_description": "Daphovina Hotel Nha Trang: opened 2019, renovated 2023, 135 rooms, Trip.com 9.4/10 (424 reviews). 5 min walk to Pham Van Dong Beach, rooftop infinity pool and sky bar. Jan–Mar avg ₩45,722 ($34) — the cheapest pick. Downsides and links.",
        "h1": "Daphovina Hotel Review: Nha Trang's Cheapest Pick — a 4-Star With a Rooftop Pool From $34",
        "dek": "A quiet, well-kept 135-room hotel in the north of the city with a rooftop infinity pool, a sky bar and sunset views — 10–15 minutes by taxi from the centre.",
        "kicker": "Pham Van Dong Beach (north) · Best for budget travellers who want a quiet northern beach and a rooftop pool for about $34",
        "verdict": "Daphovina Hotel is the cheapest pick in this guide: ₩45,722 ($34) average for a weekday night in Jan–Mar 2027. The 135-room 4-star opened in 2019 and was renovated in 2023 at 32 Bắc Sơn in the quiet north of Nha Trang, a 5-minute walk from Pham Van Dong Beach and about 4.5 km (10–15 minutes by taxi) from the city centre and night market. The rooftop infinity pool, sky bar and high-floor balconies face the sunset over the sea; guests also praise spacious, bright rooms with private balconies and a buffet breakfast that changes daily (86% rated it especially highly). Trip.com score: 9.4 from 424 reviews (service 9.4, 92% recommend; Agoda 9.1 from 1,135). Trade-offs: you are away from the sights, and the hotel's beach loungers are a short walk along the sand and must be booked a day ahead.",
        "highlights": [
            "Cheapest pick in this guide: Jan–Mar weekday average ₩45,722 ($34).",
            "Opened 2019, renovated 2023: 135 rooms, 4-star, on the quiet northern shore — 5 min walk to Pham Van Dong Beach.",
            "Rooftop infinity pool, sky bar and high-floor balconies with sunset, city and sea views.",
            "Guests praise spacious, bright rooms with private balconies (12 guests called the rooms comfortable and spacious).",
            "Trip.com 9.4/10 from 424 reviews — service 9.4, cleanliness 9.3, 92% recommend (Agoda 9.1 from 1,135); 86% rated breakfast especially highly.",
        ],
        "rooms": [
            "Opened in 2019 and renovated in 2023, with 135 rooms. Guests describe the rooms as spacious and bright, with comfortable bedding, a private balcony, good ventilation and a quiet, cool feel.",
            "Facilities include a rooftop infinity pool and an open-air sky bar with panoramic city and sea views, plus a buffet breakfast that changes daily. High-floor balconies face the sunset and Nha Trang's northern lights.",
        ],
        "who_for": [
            "Budget travellers who want a 4-star with a rooftop pool for about $34 a night.",
            "Guests who prefer a quiet northern beach over the busy city-centre strip.",
        ],
        "who_not": [
            "Travellers who want to walk to the night market and sights — the centre is 4.5 km away.",
            "Guests who want beach loungers directly opposite the hotel: the hotel's loungers are a short walk along the sand and must be booked a day ahead.",
        ],
        "faq": [
            {"q": "How far is Daphovina Hotel from the beach?", "a": "Pham Van Dong Beach is about a 5-minute walk (roughly 400 m). The hotel is in the quiet north of Nha Trang, about 4.5 km from the city centre and night market."},
            {"q": "Does Daphovina Hotel have a pool?", "a": "Yes — a rooftop infinity pool with sunset views over the sea and city, plus an open-air sky bar."},
            {"q": "How much does Daphovina Hotel cost in 2027?", "a": "Our weekday samples averaged ₩45,722 (about $34): $33 on 13 Jan, $37 on 24 Feb (17 Feb was sold out) and $33 on 10 Mar, taxes and fees included."},
            {"q": "What is the catch at Daphovina Hotel?", "a": "It is 10–15 minutes by taxi to the centre and night market, and the hotel's beach loungers are a walk along the sand and must be reserved a day ahead."},
        ],
        "card_blurb": "Quiet northern shore 4-star with a rooftop infinity pool — from $34, the cheapest pick.",
        "tags": ["north nha trang", "pham van dong", "4-star", "renovated 2023", "rooftop pool", "cheapest"],
        "pillar_blurb": "Quiet north-shore 135-room 4-star (2019, renovated 2023) with a rooftop infinity pool and sky bar; Trip.com 9.4/424; Jan–Mar avg ₩45,722 ($34).",
        "pinterest": {
            "title": "Daphovina Hotel: $34 4-Star With a Rooftop Pool on Nha Trang's Quiet North Shore",
            "description": "Daphovina Hotel is Nha Trang's cheapest pick in this guide — a 135-room 4-star renovated in 2023 on the quiet northern shore, 5 minutes' walk from Pham Van Dong Beach, with a rooftop infinity pool, sky bar and sunset views. See room photos, the 9.4/10 score from 424 reviews and Jan–Mar 2027 rates (avg ₩45,722 / $34). #NhaTrangHotels #NhaTrang #VietnamTravel #NhaTrangBudget",
            "board": "Nha Trang Budget Hotels",
            "angle": "cheapest pick + quiet north shore pool",
        },
    },
    "hon-chong-retreat-hotel": {
        "page_title": "Hon Chong Retreat Hotel Review (2027): A $36 Renovated 4-Star Near Hon Chong Beach",
        "meta_description": "Hon Chong Retreat Hotel: opened 2025, renovated 2026, 154 rooms, Trip.com 9.3/10 (209 reviews), Agoda 9.5. 230 m from Bãi Dương · Hòn Chồng Beach, rooftop pool. Jan–Mar avg ₩47,588 ($36). Downsides and links.",
        "h1": "Hon Chong Retreat Hotel Review: A Freshly Renovated 4-Star 230 m From Hon Chong Beach From $36",
        "dek": "A 154-room hotel one row back from the northern beach with a rooftop pool and partial sea views — newly renovated in 2026 and priced from $36.",
        "kicker": "Hon Chong · Pham Van Dong Beach · Best for travellers who want a freshly renovated 4-star near Hon Chong beach at a low price",
        "verdict": "Hon Chong Retreat Hotel opened in 2025 and was renovated in 2026 — a 154-room 4-star on Bãi Dương 6B, one row back from the northern beach. Bãi Dương · Hòn Chồng Beach is about 230 m (4 minutes' walk) away; central Nha Trang and Tram Huong Tower are 4.1 km south. Guests score it 9.3 from 209 Trip.com reviews (service 9.5, cleanliness 9.4, 90% recommend) and Agoda rates it 9.5 from 956 — the highest Agoda score in this guide. There is an outdoor rooftop pool, partial sea-view rooms (the gallery includes a Suite Apartment with Sea View), a breakfast that 83% of guests rated especially highly and car rental at the desk. At ₩47,588 ($36) average it is one of the two cheapest hotels here. Check-out is at 11:00, an hour earlier than most, and because the hotel is on the second row some “partial sea view” rooms have the water partly blocked.",
        "highlights": [
            "Opened 2025 and renovated 2026: 154 rooms, 4-star, 230 m (4 min) from Bãi Dương · Hòn Chồng Beach.",
            "Rooftop outdoor pool and partial sea-view rooms; the gallery includes a Suite Apartment with Sea View.",
            "Trip.com 9.3/10 from 209 reviews — service 9.5, cleanliness 9.4, 90% recommend; Agoda 9.5 from 956.",
            "Breakfast rated especially highly by 83% of guests; car rental is available at the hotel.",
            "Check-out is at 11:00 — an hour earlier than most hotels here.",
        ],
        "rooms": [
            "Opened in 2025 and renovated in 2026 with 154 rooms, including partial-sea-view rooms; the gallery includes a Suite Apartment with Sea View.",
            "Facilities include an outdoor rooftop pool, a restaurant (83% rated breakfast especially highly) and a conference room; car rental is available at the hotel.",
        ],
        "who_for": [
            "Travellers who want a freshly renovated 4-star near Hon Chong beach at a low price.",
            "Guests who want a rooftop pool and a quieter northern neighbourhood.",
        ],
        "who_not": [
            "Guests who want a seafront room: the hotel is on the second row, so partial sea views can be partly blocked.",
            "Anyone who likes a late check-out — check-out is at 11:00.",
        ],
        "faq": [
            {"q": "How far is Hon Chong Retreat Hotel from the beach?", "a": "About 230 m — a 4-minute walk to Bãi Dương · Hòn Chồng Beach. It is on the second row, one block back from the water."},
            {"q": "Does Hon Chong Retreat Hotel have a rooftop pool?", "a": "Yes — an outdoor rooftop pool, and rooms include partial-sea-view categories such as the Suite Apartment with Sea View."},
            {"q": "How much does Hon Chong Retreat Hotel cost in 2027?", "a": "Our weekday samples averaged ₩47,588 (about $36): $35 on 13 Jan, $37 on 17 Feb and $35 on 10 Mar, taxes and fees included."},
            {"q": "What is the catch at Hon Chong Retreat Hotel?", "a": "It is on the second row, so partial-sea-view rooms can have the water partly blocked, check-out is at 11:00, and the alley setting can feel hot at midday."},
        ],
        "card_blurb": "Renovated 2026 4-star 230 m from Hon Chong Beach: rooftop pool, partial sea views — $36.",
        "tags": ["hon chong", "pham van dong", "4-star", "opened 2025", "renovated 2026", "rooftop pool"],
        "pillar_blurb": "2025-built, 2026-renovated 154-room 4-star 230 m from Bãi Dương · Hòn Chồng Beach; Trip.com 9.3/209; Jan–Mar avg ₩47,588 ($36).",
        "pinterest": {
            "title": "Hon Chong Retreat Hotel: $36 Renovated 4-Star 230 m From the Beach",
            "description": "Hon Chong Retreat Hotel opened in 2025, was renovated in 2026, and sits 230 m from Bãi Dương · Hòn Chồng Beach on Nha Trang's quiet north shore — rooftop pool, partial sea views, Agoda 9.5. See photos, the 9.3/10 Trip.com score, the 11:00 check-out caveat and Jan–Mar 2027 rates (avg ₩47,588 / $36). #NhaTrangHotels #NhaTrang #VietnamTravel #NhaTrangBudget",
            "board": "Nha Trang Budget Hotels",
            "angle": "renovated 2026 + Hon Chong beach",
        },
    },
    "ana-mandara-cam-ranh": {
        "page_title": "Ana Mandara Cam Ranh Review (2027): A $127 Beach Resort 12 km From the Airport",
        "meta_description": "Ana Mandara Cam Ranh: opened 2022, 216 rooms and villas, 5-star, Trip.com 9.1/10 (381 reviews). Private beach, 11.7 km from Cam Ranh Airport, 17.5 km from Nha Trang. Jan–Mar avg ₩169,291 ($127). Downsides and links.",
        "h1": "Ana Mandara Cam Ranh Review: A Quiet 5-Star Beach Resort 12 km From Cam Ranh Airport",
        "dek": "A 216-room resort with its own beach, a garden pool and a lily-pond spa on the Cam Ranh peninsula — close to the airport, about 50 minutes' drive from Nha Trang's centre.",
        "kicker": "Cam Ranh Peninsula (resort area) · Best for couples who want a quiet Cam Ranh resort close to the airport",
        "verdict": "Ana Mandara Cam Ranh is a 216-room 5-star resort that opened in 2022 on the Cam Ranh peninsula, 11.7 km from Cam Ranh International Airport and 17.5 km (about 50 minutes by car) south of downtown Nha Trang. It has its own private beach, an outdoor pool beside the beach and lawn with Cam Ranh Bay views, a spa set around a water-lily pond, and afternoon tea with scones, finger sandwiches and Vietnamese coffee. Sea-view rooms and villas face the water; breakfast gets top marks — 93% of guests rated it especially highly. Trip.com guests score it 9.1 from 381 reviews (Agoda 8.8 from 7,000); 85% recommend it, the lowest share in this guide. Dining beyond breakfast is limited, and a few guests flagged drain and housekeeping issues. At ₩169,291 ($127) average it is the second-priciest pick here — worth it if your trip is about a quiet beach rather than the city.",
        "highlights": [
            "Opened 2022: 216 rooms and villas, 5-star resort with a private beach on the Cam Ranh peninsula.",
            "11.7 km from Cam Ranh International Airport (CXR) — the closest resort to the airport in this guide; 17.5 km (about 50 min by car) from downtown Nha Trang.",
            "Beachside outdoor pool and garden with Cam Ranh Bay views; sea-view balconies, restaurant and pool area all face the water.",
            "Spa by a water-lily pond; afternoon tea with scones, finger sandwiches and Vietnamese coffee.",
            "Trip.com 9.1/10 from 381 reviews — 93% rated breakfast especially highly (Agoda 8.8 from 7,000).",
        ],
        "rooms": [
            "Opened in 2022 with 216 rooms and villas, including sea-view rooms. Sea-view balconies, the restaurant and the pool area all face Cam Ranh Bay and the sunset.",
            "Facilities include a private beach, an outdoor pool beside the beach and lawn, a spa by a water-lily pond, a restaurant and afternoon tea service. Breakfast is rated especially highly by 93% of guests.",
        ],
        "who_for": [
            "Couples who want a quiet beach resort close to Cam Ranh Airport (11.7 km).",
            "Guests who value a private beach, sea-view balconies and a spa over city sightseeing.",
        ],
        "who_not": [
            "Travellers whose trip centres on Nha Trang's city sights — downtown is about 50 minutes by car.",
            "Families who want lots of dining choices: options beyond breakfast are limited.",
        ],
        "faq": [
            {"q": "How far is Ana Mandara Cam Ranh from the airport?", "a": "About 11.7 km from Cam Ranh International Airport (CXR) — the closest resort to the airport in this guide. Downtown Nha Trang is 17.5 km away, about 50 minutes by car."},
            {"q": "Does Ana Mandara Cam Ranh have a private beach?", "a": "Yes — a private beach directly in front of the resort, with sea views from the sea-view rooms, restaurant and pool area."},
            {"q": "How much does Ana Mandara Cam Ranh cost in 2027?", "a": "Our weekday samples averaged ₩169,291 (about $127): $133 on 13 Jan, $124 on 17 Feb and $124 on 10 Mar, taxes and fees included."},
            {"q": "What is the catch at Ana Mandara Cam Ranh?", "a": "It is far from downtown Nha Trang, dining choices beyond breakfast are limited, and a few guests flagged drain and housekeeping issues."},
        ],
        "card_blurb": "Cam Ranh beach resort with a private beach and lily-pond spa, 12 km from the airport — $127.",
        "tags": ["cam ranh", "resort", "5-star", "private beach", "opened 2022", "near airport"],
        "pillar_blurb": "2022-built 216-room 5-star resort with a private Cam Ranh beach, 11.7 km from the airport; Trip.com 9.1/381; Jan–Mar avg ₩169,291 ($127).",
        "pinterest": {
            "title": "Ana Mandara Cam Ranh: $127 Private-Beach Resort 12 km From the Airport",
            "description": "Ana Mandara Cam Ranh is a 216-room 5-star resort that opened in 2022 on the Cam Ranh peninsula — its own private beach, a beachside pool with Cam Ranh Bay views, a lily-pond spa and afternoon tea, 11.7 km from the airport. See photos, the 9.1/10 score from 381 reviews and Jan–Mar 2027 rates (avg ₩169,291 / $127). #NhaTrangHotels #CamRanh #VietnamTravel #BeachResort",
            "board": "Nha Trang Budget Hotels",
            "angle": "private beach + near airport + spa",
        },
    },
    "amiana-resort-cam-ranh": {
        "page_title": "Amiana Resort Cam Ranh Review (2027): A $158 5-Star With a 5,000 m² Pool Complex",
        "meta_description": "Amiana Resort Cam Ranh: opened 2025, 523 rooms and villas, 5-star, Trip.com 9.2/10 (880 reviews). Private Bai Dai Beach, 5,000 m² saltwater pool complex, free Nha Trang shuttle. Jan–Mar avg ₩210,214 ($158). Downsides and links.",
        "h1": "Amiana Resort Cam Ranh Review: A 2025 5-Star With a 5,000 m² Pool Complex and Free Nha Trang Shuttle",
        "dek": "The biggest resort in this guide: 523 rooms, a saltwater pool complex, its own stretch of Bai Dai Beach and a free daily shuttle into Nha Trang.",
        "kicker": "Cam Ranh Peninsula (Bai Dai beach) · Best for families who want a big resort pool complex and a free shuttle into Nha Trang",
        "verdict": "Amiana Resort Cam Ranh opened in 2025 as the biggest resort in this guide: 523 rooms, suites and villas on Bai Dai Beach on the Cam Ranh peninsula, with a private beach about 100 m from the hotel. The headline is the 5,000 m² pool complex, including a saltwater pool and four outdoor pools, plus three restaurants, a spa and a bar. A free daily shuttle runs to and from downtown Nha Trang, which is 14.9 km away; Cam Ranh International Airport (CXR) is 19.3 km (about a 15-minute drive, per Trip.com). Guests rate it 9.2 from 880 Trip.com reviews (amenities 9.3, cleanliness 9.2, 89% recommend; Agoda 8.7 from 6,135). It is the priciest pick at ₩210,214 ($158) average. Some guests find the room floors and finishes look older than a new resort should, dinner and afternoon tea disappointed, and workers were seen around the villa area.",
        "highlights": [
            "Opened 2025: 523 rooms, suites and villas, 5-star resort on Bai Dai Beach, Cam Ranh.",
            "5,000 m² pool area with a saltwater pool and four outdoor pools; private beach about 100 m from the hotel.",
            "Free daily shuttle to and from downtown Nha Trang (14.9 km).",
            "Trip.com 9.2/10 from 880 reviews — cleanliness 9.2, amenities 9.3, 89% recommend (Agoda 8.7 from 6,135).",
            "Three restaurants, spa and bar; Deluxe King Sea View and Deluxe Twin Garden View rooms in the gallery.",
        ],
        "rooms": [
            "Opened in 2025 with 523 rooms, suites and villas, including garden-view and sea-view categories. Gallery rooms include the Deluxe King Room Sea View and the Deluxe Twin Room Garden View.",
            "Facilities include a 5,000 m² pool area with a saltwater pool and four outdoor pools, three restaurants, a spa, a bar and a private stretch of Bai Dai Beach. A free shuttle runs daily to and from downtown Nha Trang.",
        ],
        "who_for": [
            "Families who want a big resort pool complex and a private beach.",
            "Guests who want a free shuttle into Nha Trang without staying in the city.",
        ],
        "who_not": [
            "Travellers who want to walk to restaurants and nightlife — downtown is 30-plus minutes away except on the shuttle.",
            "Guests expecting a spotless new-build finish: some rooms look older than the 2025 opening suggests.",
        ],
        "faq": [
            {"q": "How far is Amiana Resort Cam Ranh from the airport and Nha Trang?", "a": "Cam Ranh International Airport (CXR) is about 19.3 km — roughly a 15-minute drive, per Trip.com. Downtown Nha Trang is 14.9 km away; a free shuttle runs daily."},
            {"q": "Does Amiana Resort Cam Ranh have a pool?", "a": "Yes — a 5,000 m² pool area with a saltwater pool and four outdoor pools, plus a private beach about 100 m from the hotel."},
            {"q": "How much does Amiana Resort Cam Ranh cost in 2027?", "a": "Our weekday samples averaged ₩210,214 (about $158): $158 on 13 Jan, $163 on 17 Feb and $152 on 10 Mar, taxes and fees included."},
            {"q": "What is the catch at Amiana Resort Cam Ranh?", "a": "Some guests find the room finishes look older than a new resort should, dinner and afternoon tea disappointed, and downtown Nha Trang is 30-plus minutes away except on the free shuttle."},
        ],
        "card_blurb": "2025-built Cam Ranh resort: 5,000 m² saltwater pool complex, private beach, free city shuttle — $158.",
        "tags": ["cam ranh", "resort", "5-star", "bai dai beach", "opened 2025", "family"],
        "pillar_blurb": "2025-built 523-room 5-star resort on Bai Dai Beach with a 5,000 m² pool complex and free Nha Trang shuttle; Trip.com 9.2/880; Jan–Mar avg ₩210,214 ($158).",
        "pinterest": {
            "title": "Amiana Resort Cam Ranh: $158 5-Star With a 5,000 m² Saltwater Pool Complex",
            "description": "Amiana Resort Cam Ranh opened in 2025 with 523 rooms and villas on Bai Dai Beach — a 5,000 m² pool complex with a saltwater pool and four outdoor pools, a private beach, three restaurants and a free daily shuttle into Nha Trang. See photos, the 9.2/10 score from 880 reviews and Jan–Mar 2027 rates (avg ₩210,214 / $158). #NhaTrangHotels #CamRanh #VietnamTravel #FamilyResort",
            "board": "Nha Trang Budget Hotels",
            "angle": "saltwater pool complex + free city shuttle",
        },
    },
}

# --------------------------------------------------------------------------
# Pillar content — Chiang Mai
# --------------------------------------------------------------------------


def chiangmai_pillar(src: dict) -> dict:
    cg = src.get("city_guide") or {}
    area_meta = {
        "nimman": ("Best for cafés, One Nimman and MAYA shopping", "님만해민"),
        "huay-kaew": ("Best for families and drivers — malls, a pool and Doi Suthep access", "후웨이 깨우"),
        "old-city": ("Best for first-timers — temples, the Sunday market and Old City cafés on foot", "올드시티·타패 게이트"),
        "night-bazaar": ("Best for night-market eating, shopping and walking to Tha Phae Gate", "나이트바자·창클란"),
        "riverside": ("Best for couples who want a quiet garden or river view near the night markets", "핑강변·짜른므앙"),
    }
    rows = []
    for a in cg.get("areas", []):
        best, ko = area_meta[a["slug"]]
        rows.append({
            "slug": a["slug"], "name": a["name"], "ko": a.get("name_kr") or ko,
            "best": best, "blurb": a["blurb"], "picks": list(a["hotel_slugs"]),
            "metro": None, "walk": None, "watch": None,
        })

    tips = list(cg.get("booking_tips", []))
    # The source tip said January was the cheapest month, but our ten-pick
    # averages (and every hotel's own samples) show March is cheapest — fix it.
    for i, tip in enumerate(tips):
        if tip.startswith("January is the cheapest month"):
            tips[i] = (
                "March was the cheapest month for our ten picks (about $65 average against $81 in January and $82 in February); "
                "the February samples fall just after Lunar New Year (Feb 6, 2027) and jumped 10–50% at several hotels."
            )
    return {
        "title": "Where to Stay in Chiang Mai on a Budget (2027): 10 Best Hotels From $36",
        "metaDescription": "Where to stay in Chiang Mai on a budget (2027): 5 areas — Nimman, Huay Kaew, the Old City, the Night Bazaar and the Ping riverside — and 10 newly opened or renovated hotels from $36 to $117 a night, with landmark walk times, airport drive times and honest downsides.",
        "kicker": "Chiang Mai · Budget hotel guide · 2027",
        "h1": "Where to Stay in Chiang Mai on a Budget (2027): Best Areas & 10 Tested Picks From $36",
        "dek": "Five districts, ten hotels, one question: where do you sleep so Old City temples, Nimman's cafés and the Night Bazaar are a short ride away — without paying more than $120 a night?",
        "lead": [
            cg.get("intro", ""),
            "We compared ten hotels across five Chiang Mai districts — Nimmanhaemin, Huay Kaew, the Old City, the Night Bazaar and the Ping riverside — using real winter prices: the average of weekday samples in January, February and March 2027, taxes and service fees included. All ten average between {min} and {max} a night, opened or were renovated in 2024–2026, and score 8.6–9.7 on Trip.com. Chiang Mai has no metro, so each review also prints the nearest landmark on foot and the airport or railway station drive time.",
        ],
        "quickAnswers": [
            {"label": "Best overall", "slug": "kodchasri-thani-heritage-collections", "note": "Old City base with a pool: Tha Phae Gate 460 m, 9.3/10 from 364 reviews, $78 average."},
            {"label": "Cheapest of the ten", "slug": "holiday-garden-hotel-and-resort", "note": "From $36 a night after a 2026 renovation — a big pool and MAYA mall 630 m away."},
            {"label": "Highest guest score", "slug": "nimman-bed-at-9", "note": "9.7/10 from 64 reviews, 250 m from Nimman Road — six rooms, no lift, $44."},
            {"label": "Best for first-timers", "slug": "por-kotchasarn", "note": "Less than 100 m from Tha Phae Gate, pool and free breakfast — $94 average."},
            {"label": "Best for families & drivers", "slug": "the-clover-hotel", "note": "2025-built 4-star with a pool and gym, 910 m from the convention centre — $68."},
            {"label": "Best riverside couples' stay", "slug": "river-view-village-chiang-mai", "note": "2026-opened 23-room riverside hotel with a pool, 470 m from the Night Bazaar — $117."},
        ],
        "quickFacts": [
            {"k": "Airport", "v": "Chiang Mai International Airport (CNX) — 3.7–10.5 km by road from the hotels with a Trip.com drive time, about 10–26 minutes by car."},
            {"k": "No metro or tram", "v": "Get around by red songthaew (shared pick-up truck), tuk-tuk, taxi or Grab; Nimman Road to Tha Phae Gate is about 3 km."},
            {"k": "Best value season", "v": "January–March: dry, sunny 30°C afternoons, cool nights and clear mountain views."},
            {"k": "Typical price", "v": "$36–$117 a night for Jan–Mar 2027 weekdays (ten picks)."},
        ],
        "highlights": None,
        "areas": {
            "heading": "The best areas to stay in Chiang Mai (compared)",
            "intro": "**Short answer:** for a first trip, stay inside the **Old City** or beside **Tha Phae Gate** — temples, the Sunday Walking Street and Old City cafés are on foot. For cafés and boutiques pick **Nimmanhaemin**; for malls and a pool on a budget, **Huay Kaew**; for night-market eating, the **Night Bazaar & Chang Klan**; and for a quiet riverside garden, the **Ping River**. Here is how the five districts in this guide compare.",
            "columns": "simple",
            "rows": rows,
            "note": "Distances and drive times come from each hotel's Trip.com listing data (December 2026). Chiang Mai has no metro or passenger railway service for getting around town — use red songthaews, tuk-tuks, Grab or a rental car.",
            "pickHeading": "Which area should you pick?",
            "pickBullets": [
                "**First time in Chiang Mai:** Old City & Tha Phae Gate — Kodchasri Thani has a pool 460 m from the gate, and POR Kotchasarn is less than 100 m from it.",
                "**Best value:** Holiday Garden Hotel & Resort from $36 a night with a big pool, and Nimman Bed @9 at $44 with the guide's top 9.7 score.",
                "**Cafés and nightlife:** Nimmanhaemin — Nimman Bed @9 and Stay Collection Nimman are 250–400 m from Nimmanhaemin Road.",
                "**Families and drivers:** Huay Kaew — The Clover Hotel (pool, gym, free bikes) and Holiday Garden with MAYA mall 630 m away.",
                "**Couples who want quiet:** the Ping riverside — Rimping Village (9.6) and River View Village, both under 1 km from the Night Bazaar.",
                "**Night markets:** the Night Bazaar & Chang Klan — Lantern (from $48) is 590 m from Kalare, and POR Kotchasarn is a short walk from Tha Phae Gate.",
            ],
        },
        "picks": {
            "heading": "The 10 picks at a glance (all under $120)",
            "intro": "Prices below are the **January–March 2027 weekday average**, taxes and service fees included. “Sampled range” shows the cheapest and priciest of the three dates we checked (Jan 13, Feb 10 and Mar 10, 2027 — or the nearest Wednesday in the same month where Trip.com did not list a hotel). USD amounts are rounded from Korean won at ₩{fx} per dollar (December 25, 2026).",
            "note": "Rates change daily — use the booking links in each review for today's price.",
            "detailHeading": "The 10 Chiang Mai hotels in detail",
        },
        "budget": {
            "heading": "Where to stay in Chiang Mai by budget",
            "tiers": [
                {"title": "Under $50", "sub": "Three picks",
                 "slugs": ["nimman-bed-at-9", "holiday-garden-hotel-and-resort", "lantern-chiang-mai-night-bazaar-hotel"],
                 "note": "Three picks under $50: a six-room Nimman guesthouse with a 9.7 score, the 2026-renovated Holiday Garden with a big pool and MAYA 630 m away, and the new Lantern Night Bazaar hotel with free breakfast."},
                {"title": "$50–$100", "sub": "Five picks",
                 "slugs": ["the-clover-hotel", "stay-collection-nimman-chiangmai", "kodchasri-thani-heritage-collections", "por-kotchasarn", "rimping-village"],
                 "note": "The middle band: a 2025-built 4-star with a pool and gym near the convention centre (The Clover), Nimman's 2024 pool hotel, two Old City / Tha Phae Gate favourites (Kodchasri Thani and POR Kotchasarn), and the 9.6-rated riverside garden hotel Rimping Village."},
                {"title": "$100 and up", "sub": "Two picks",
                 "slugs": ["na-u-hotel", "river-view-village-chiang-mai"],
                 "note": "Pay for the smallest, newest rooms: Na U Hotel's 13-room Old City boutique with bathtubs, and River View Village's 23-room riverside hotel with a pool and free breakfast."},
            ],
        },
        "prices": {
            "heading": "What Chiang Mai hotels cost in winter (Jan–Mar 2027)",
            "intro": "Across our ten Chiang Mai picks, winter weekdays averaged about **{jan} in January**, **{feb} in February** and **{mar} in March** — March came in cheapest by a wide margin. January and February were close, and the February samples fall just after Lunar New Year (6 February 2027). Where Trip.com's list did not show a hotel on a standard Wednesday, the nearest Wednesday in the same month was used (for example 17 February or 27 January) and each hotel's review names its dates. River View Village was the priciest pick in every month ($132 in January, falling to $96 in March) and Holiday Garden the cheapest ($31–$39).",
            "bookingTipsHeading": "Booking tips & money checkpoints",
            "bookingTips": tips,
        },
        "gettingAround": {
            "heading": "Getting around Chiang Mai",
            "text": "Chiang Mai has no metro, tram or useful passenger railway for sightseeing, so you get around by road. Red songthaews (shared pick-up trucks) run along the main roads into town for a few tens of baht a ride; tuk-tuks, metered taxis and the Grab app fill in the gaps. Nimmanhaemin Road is about 3 km from Tha Phae Gate and the Old City — 10–15 minutes by car or songthaew. Chiang Mai International Airport (CNX) is 3.7–10.5 km by road from the hotels in this guide (about 10–26 minutes by car); some hotels offer paid airport transfers.",
            "list": [
                "Red songthaews (shared pick-up trucks) run along the main roads; agree the fare before you get in, or book a Grab or metered taxi.",
                "Nimmanhaemin Road to Tha Phae Gate and the Old City is about 3 km — 10–15 minutes by car or songthaew.",
                "Chiang Mai International Airport (CNX) is 3.7–10.5 km by road from the hotels that list a Trip.com drive time — about 10–26 minutes by car.",
                "Chiang Mai Railway Station lies 1.3–4.3 km from our picks, but it is not useful for getting around the city.",
            ],
        },
        "whenToGo": {
            "heading": "When to go & what winter is like",
            "text": "January to March is Chiang Mai's cool, dry high season: sunny afternoons around 30°C, cool nights and clear views up Doi Suthep. It is also the season to compare dates — our ten picks averaged about {mar} in March against {feb} in February. February's sample falls just after Lunar New Year (6 February 2027), when several hotels raised rates for the holiday week.",
        },
        "howPicked": {
            "heading": "How we picked (and what we don't do)",
            "intro": "We don't accept free stays or paid placements — no hotel pays to be on this list. Here's the method behind every pick:",
            "items": [
                {"b": "New or newly renovated, checked on Trip.com.",
                 "t": "We screened Chiang Mai's Trip.com listings for properties carrying Trip.com's own Opened or Renovated badge (2024–2026) and kept only hotels scoring 8.5+ out of 10 with a real 1-night / 2-adult rate between ₩40,000 and ₩180,000 on our Jan–Mar 2027 samples. Every opened/renovated year, Trip.com hotel ID and Agoda hotel ID was checked against the live listings (address and guest-score match)."},
                {"b": "Winter rates, sampled.",
                 "t": "For each hotel we recorded weekday nightly prices in January, February and March 2027 (checked on Trip.com, 27 December 2026, taxes and service fees included) and averaged them. Where the standard Wednesday was not listed, the nearest Wednesday in the same month was used and named in the hotel's review. USD figures use ₩{fx} per $1 (December 25, 2026) and are rounded."},
                {"b": "Walk times and airport runs from listing data.",
                 "t": "Chiang Mai has no metro: every review prints the nearest landmark on foot (250 m–910 m) and the airport or railway station drive time listed on Trip.com."},
                {"b": "Guest feedback, read critically.",
                 "t": "Guest scores and review counts come from Trip.com (27 December 2026). Every review names the weak points, from no lifts to windowless rooms."},
                {"b": "Area by area.",
                 "t": "We compare five districts so you can choose a base before you choose a hotel."},
            ],
            "outro": "The word “tested” in the title means each stay was checked against live listings, guest reviews, map distances and real 2027 winter rates — not that we slept in all ten beds. When we haven't stayed somewhere ourselves, we don't pretend we have.",
        },
        "faqHeading": "Chiang Mai hotel FAQ",
        "faqs": [
            {"q": "Is $120 a night enough for a good hotel in Chiang Mai?",
             "a": "Yes. All ten hotels in this guide average between $36 and $117 a night for January–March weekdays — including a 2026-renovated resort with a big pool (Holiday Garden, $36) and a 13-room Old City boutique with bathtubs (Na U Hotel, $100). You can go cheaper still: Holiday Garden averaged $36 and Nimman Bed @9, with the guide's top 9.7 score, $44."},
            {"q": "Which area of Chiang Mai is best for first-time visitors?",
             "a": "The Old City and Tha Phae Gate. POR Kotchasarn is less than 100 m from Tha Phae Gate with a pool and free breakfast, and Kodchasri Thani is 460 m from the gate with a pool — both put Wat Chedi Luang, the Sunday Walking Street and Old City cafés on foot."},
            {"q": "Do I need a car in Chiang Mai?",
             "a": "No. Red songthaews (shared pick-up trucks), tuk-tuks, metered taxis and Grab cover the city; Nimmanhaemin Road is about 3 km (10–15 minutes) from the Old City. A car or Grab is only worth it if you plan day trips to Doi Suthep or the mountains — The Clover Hotel on Huay Kaew has free parking."},
            {"q": "Where should I stay near Nimmanhaemin Road?",
             "a": "Nimman Bed @9 (250 m from Nimman Road, 9.7/10, $44) and Stay Collection Nimman (400 m from Nimman Road and 300 m from One Nimman, with an outdoor pool, $78). Holiday Garden is 1.4 km away, 630 m from MAYA."},
            {"q": "What is the cheapest month to stay in Chiang Mai?",
             "a": "In our samples, March was cheapest: the ten picks averaged about $65 a night on March 10, against $81 on January 13 and $82 in February. February's sample falls just after Lunar New Year (6 February 2027), when several hotels raised rates."},
            {"q": "Do Chiang Mai hotels include breakfast?",
             "a": "Breakfast is included at Lantern Chiang Mai Night Bazaar Hotel, POR Kotchasarn and River View Village Chiang Mai. At the other seven it is paid or optional — check the rate details before you book."},
            {"q": "Should I book on Agoda or Trip.com?",
             "a": "Compare both. The two sites draw from different room allotments and promotions, so the cheaper option changes by date and hotel. Every hotel review in this guide links to both — open them in two tabs and book whichever is lower."},
        ],
    }


# --------------------------------------------------------------------------
# Pillar content — Nha Trang
# --------------------------------------------------------------------------


def nhatrang_pillar(src: dict) -> dict:
    rows = [
        {"slug": "tran-phu-beach", "name": "Tran Phu Beachfront & City Centre", "ko": "쩐푸 해변·시내",
         "best": "Best for first-timers who want the beach on foot",
         "blurb": "Nha Trang's main beachfront strip along Trần Phú and one street back — night market, Tram Huong Tower and Vincom Plaza on foot.",
         "picks": ["panama-nha-trang-hotel", "iconique-hotel-nha-trang", "starcity-bayfront-nha-trang-hotel", "novotel-nha-trang", "grand-tourane-nha-trang-hotel", "december-hotel-nha-trang"],
         "metro": None, "walk": None, "watch": None},
        {"slug": "pham-van-dong-beach", "name": "Pham Van Dong & Hon Chong", "ko": "팜반동·혼총",
         "best": "Best for a quieter beach and lower prices",
         "blurb": "The quieter northern beach (Bãi Dương / Hòn Chồng), about 4.5 km from central Nha Trang — 10–15 minutes by taxi.",
         "picks": ["daphovina-hotel", "hon-chong-retreat-hotel"],
         "metro": None, "walk": None, "watch": None},
        {"slug": "cam-ranh-resort", "name": "Cam Ranh Peninsula", "ko": "깜란 리조트 단지",
         "best": "Best for resort stays near the airport",
         "blurb": "The resort strip on the Cam Ranh peninsula beside Cam Ranh International Airport (CXR), 10–20 km from the airport and 15–17 km south of downtown Nha Trang.",
         "picks": ["ana-mandara-cam-ranh", "amiana-resort-cam-ranh"],
         "metro": None, "walk": None, "watch": None},
    ]
    return {
        "title": "Where to Stay in Nha Trang on a Budget (2027): 10 Best Hotels From $34",
        "metaDescription": "Where to stay in Nha Trang on a budget (2027): the Tran Phu beachfront, the city centre, the quiet north shore and the Cam Ranh resorts — 10 new or newly renovated 4–5 star hotels from $34 to $158 a night, with beach walk times and honest downsides.",
        "kicker": "Nha Trang · Budget hotel guide · 2027",
        "h1": "Where to Stay in Nha Trang on a Budget (2027): Best Areas & 10 Tested Picks From $34",
        "dek": "Four zones, ten hotels, one question: do you sleep on Tran Phu's beachfront, one street back in the city centre, on the quiet northern shore or out at Cam Ranh — without overpaying?",
        "lead": [
            "Nha Trang is built around one long beach: a curved bay of sand and islands off Trần Phú, with the night market, Tram Huong Tower and the restaurant strip a few minutes' walk behind it. Pick a hotel on the sand and you are 1–5 minutes from the water; pick the quiet north shore or a Cam Ranh resort and you trade the city for a pool and a quieter piece of coast.",
            "We compared ten hotels across Nha Trang's four stay zones — the Tran Phu beachfront strip, the city-centre blocks one street back, the northern Pham Van Dong / Hon Chong shore, and the Cam Ranh resort peninsula near the airport — using real winter prices: weekday samples on January 13, February 17 (after Tết) and March 10, 2027, taxes and fees included. All ten are 4- or 5-star hotels scoring 9.1+ on Trip.com that opened or were renovated between 2022 and 2026, and they average between {min} and {max} a night.",
        ],
        "quickAnswers": [
            {"label": "Best overall", "slug": "panama-nha-trang-hotel", "note": "2024-built 5-star: 30th-floor rooftop pool, 300 m from Nha Trang Beach, 9.4/10 from 1,866 reviews — $54 average."},
            {"label": "Cheapest of the ten", "slug": "daphovina-hotel", "note": "Quiet northern shore: rooftop infinity pool from $34, 5 min walk to Pham Van Dong Beach."},
            {"label": "Highest guest score", "slug": "december-hotel-nha-trang", "note": "9.5/10 from 441 reviews, rooftop infinity pool, 5 min walk to the beach — $63."},
            {"label": "Best beachfront step-out", "slug": "starcity-bayfront-nha-trang-hotel", "note": "Tran Phu Beach across the road (50 m), Vincom Plaza next door — $52."},
            {"label": "Best for families & big pools", "slug": "amiana-resort-cam-ranh", "note": "5,000 m² pool complex, private Bai Dai Beach, free shuttle to Nha Trang — $158."},
            {"label": "Best international chain", "slug": "novotel-nha-trang", "note": "Beachfront Novotel, renovated 2025, 17th-floor ocean terrace — $80."},
        ],
        "quickFacts": [
            {"k": "Airport", "v": "Cam Ranh International Airport (CXR) — 36.6–42.3 km from the six city-centre hotels; 11.7–19.3 km from the two Cam Ranh resorts."},
            {"k": "No metro", "v": "Taxis and Grab are the easiest way around; Nha Trang Railway Station is 2.0–4.8 km from the city hotels."},
            {"k": "Best value season", "v": "January–March: dry, sunny days around 27–30°C and calmer seas; avoid Tết (6 February 2027) and the days around it."},
            {"k": "Typical price", "v": "$34–$158 a night for Jan–Mar 2027 weekdays (ten picks)."},
        ],
        "highlights": None,
        "areas": {
            "heading": "The best areas to stay in Nha Trang (compared)",
            "intro": "**Short answer:** for a first trip, stay on the **Tran Phu beachfront strip** — the sand, night market and Tram Huong Tower are on foot. For a quieter beach and lower prices pick **Pham Van Dong & Hon Chong** in the north; for a resort-only stay near the airport pick the **Cam Ranh Peninsula**. Here is how the three zones in this guide compare.",
            "columns": "simple",
            "rows": rows,
            "note": "Distances are straight-line distances from each hotel's Trip.com listing data (December 2026), and beach walk times come from the same listings. Nha Trang has no metro — use taxis, Grab or the airport bus.",
            "pickHeading": "Which area should you pick?",
            "pickBullets": [
                "**First time in Nha Trang:** the Tran Phu beachfront strip — Starcity Bayfront is 50 m from the sand, Novotel 50 m, and PANAMA, Iconique, Grand Tourane and December are 300–400 m away.",
                "**Best value:** Iconique Hotel Nha Trang and Grand Tourane are around $44 a night — a 2025-built 5-star and a 4-star with a 21st-floor infinity pool respectively.",
                "**Quiet beach and sunsets:** Pham Van Dong & Hon Chong in the north — Daphovina ($34) and Hon Chong Retreat ($36) both have rooftop pools and are about 5 minutes from the sand.",
                "**Resort escape near the airport:** the Cam Ranh peninsula — Ana Mandara is 11.7 km from CXR and Amiana 19.3 km, with a free shuttle into Nha Trang.",
                "**Families:** Amiana Resort Cam Ranh for the 5,000 m² pool complex, or Starcity Bayfront for the separate children's pool right across from the beach.",
            ],
        },
        "picks": {
            "heading": "The 10 picks at a glance (all under $160)",
            "intro": "Prices below are the **January–March 2027 weekday average**, taxes and fees included. “Sampled range” shows the cheapest and priciest of the three dates we checked (13 January, 17 February — after Tết — and 10 March 2027; Daphovina on 24 February). USD amounts are as shown on Trip.com (www.trip.com, USD) and converted to Korean won at ₩{fx} per dollar (December 25, 2026).",
            "note": "Rates change daily — use the booking links in each review for today's price.",
            "detailHeading": "The 10 Nha Trang hotels in detail",
        },
        "budget": {
            "heading": "Where to stay in Nha Trang by budget",
            "tiers": [
                {"title": "Under $50", "sub": "Four picks",
                 "slugs": ["daphovina-hotel", "hon-chong-retreat-hotel", "iconique-hotel-nha-trang", "grand-tourane-nha-trang-hotel"],
                 "note": "Four picks under $50: the quiet northern shore's Daphovina and Hon Chong Retreat — both 4-stars with rooftop pools — plus the 2025-built 5-star Iconique and the city-centre Grand Tourane with its 21st-floor infinity pool."},
                {"title": "$50–$100", "sub": "Four picks",
                 "slugs": ["starcity-bayfront-nha-trang-hotel", "panama-nha-trang-hotel", "december-hotel-nha-trang", "novotel-nha-trang"],
                 "note": "The beachfront band: Starcity Bayfront across from the sand, PANAMA's 30th-floor rooftop pool, December Hotel's 9.5 score and rooftop infinity pool, and the beachfront Novotel renovated in 2025."},
                {"title": "$100 and up", "sub": "Two picks",
                 "slugs": ["ana-mandara-cam-ranh", "amiana-resort-cam-ranh"],
                 "note": "Both Cam Ranh beach resorts: Ana Mandara with a private beach 11.7 km from the airport, and Amiana with a 5,000 m² saltwater pool complex and a free shuttle into Nha Trang."},
            ],
        },
        "prices": {
            "heading": "What Nha Trang hotels cost in winter (Jan–Mar 2027)",
            "intro": "Across our ten Nha Trang picks, winter weekdays averaged about **{jan} in January**, **{feb} in February** and **{mar} in March** — March was the cheapest of the three. Our February sample is Wednesday 17 February, after Tết (Lunar New Year falls on 6 February 2027): we excluded 10 February, when several Nha Trang hotels jumped to $140–$4,349 inside the Tết travel peak (Amiana $4,349, Grand Tourane $345). Daphovina was sold out on 17 February and is sampled on Wednesday 24 February instead. Amiana Resort Cam Ranh was the priciest pick on all three dates ($152–$163) and Daphovina the cheapest ($33–$37); Novotel Nha Trang swung from $94 on 13 January to $69 on 17 February.",
            "bookingTipsHeading": "Money tips & booking checkpoints",
            "bookingTips": [
                "**Avoid Tết week.** Vietnam's Lunar New Year falls on 6 February 2027 — on 10 February several Nha Trang hotels jumped to $140–$4,349. The days after Tết (17 February in our samples) were back to normal.",
                "**Compare Trip.com and Agoda.** Both list every hotel here; rates and promotions differ, so open both and book the cheaper one.",
                "**Check what the rate includes.** All sample prices are the lowest available room for 1 night / 2 adults, taxes and fees included — breakfast is included at some hotels and paid at others.",
                "**Beach access differs by zone.** City hotels are 50–400 m from the sand; the northern hotels are 230–400 m from Pham Van Dong / Hon Chong beach; the Cam Ranh resorts have a private beach (Ana Mandara) or sit 100 m from Bai Dai Beach (Amiana).",
                "**Watch check-in and check-out times.** December Hotel starts check-in at 15:00 and Hon Chong Retreat checks out at 11:00 — an hour earlier than most.",
            ],
        },
        "gettingAround": {
            "heading": "Getting around Nha Trang",
            "text": "Nha Trang has no metro, but the city is compact: the six city-centre hotels are all within a 5-minute walk of the beach, and most sights — Tram Huong Tower, the night market, Vincom Plaza, the Po Nagar towers — are a short taxi or Grab ride away. Metered taxis and the Grab app are the easiest way around. Cam Ranh International Airport (CXR) is 36.6–42.3 km from the city hotels and 11.7–19.3 km from the two Cam Ranh resorts; Nha Trang Railway Station on the north–south line is 2.0–4.8 km from the city hotels, and Amiana runs a free daily shuttle to downtown Nha Trang.",
            "list": [
                "Grab and metered taxis are the easiest way around town; the six city-centre hotels are 1–5 minutes' walk from the beach.",
                "Cam Ranh International Airport (CXR) is 36.6–42.3 km from the city hotels and 11.7–19.3 km from the Cam Ranh resorts — allow about 45–60 minutes by car from the city.",
                "Nha Trang Railway Station is 2.0–4.8 km from the city hotels and 13.9–16.9 km from the Cam Ranh resorts (via Ga Suối Cát).",
                "Amiana Resort Cam Ranh runs a free daily shuttle to and from downtown Nha Trang (14.9 km); Ana Mandara is about 50 minutes by car.",
            ],
        },
        "whenToGo": {
            "heading": "When to go & what winter is like",
            "text": "January to March is Nha Trang's dry, sunny season: daytime highs of about 27–30°C, lower humidity and calmer seas than the autumn monsoon. It is also when our samples are cheapest — the ten picks averaged about {mar} in March against {jan} in January. Vietnam's Tết (Lunar New Year) falls on 6 February 2027: on 10 February, inside the Tết travel peak, several Nha Trang hotels jumped to $140–$4,349, so we sampled the post-Tết Wednesday 17 February instead.",
        },
        "howPicked": {
            "heading": "How we picked (and what we don't do)",
            "intro": "We don't accept free stays or paid placements — no hotel pays to be on this list. Here's the method behind every pick:",
            "items": [
                {"b": "New or newly renovated 4–5 star hotels.",
                 "t": "We looked at Nha Trang's main stay zones — the Tran Phu beachfront strip, the city-centre blocks one street back, the quiet northern Pham Van Dong / Hon Chong shore and the Cam Ranh resort peninsula — and kept only 4- or 5-star hotels scoring 9.1+ on Trip.com that opened or were renovated between 2022 and 2026. Seven are new builds (2022–2025); three are established hotels refreshed in 2022–2025 (Starcity Bayfront 2022, Novotel 2025, Daphovina 2023). Every Trip.com hotel ID and Agoda hid was checked against the live hotel pages."},
                {"b": "Winter rates, sampled.",
                 "t": "For each hotel we recorded the lowest available room for 1 night / 2 adults on Wednesday 13 January, Wednesday 17 February and Wednesday 10 March 2027 (read on www.trip.com in USD on 27 December 2026, taxes and fees included) and averaged them. February uses the 17th, after Tết — 10 February sits inside the holiday peak. USD is converted to KRW at ₩{fx} per $1 (December 25, 2026)."},
                {"b": "Beach walk times and airport distances.",
                 "t": "Nha Trang has no metro: every review prints the walk to the beach and the distance to Cam Ranh International Airport (CXR), Nha Trang Railway Station and central Nha Trang."},
                {"b": "Guest feedback, read critically.",
                 "t": "Guest scores and review counts come from Trip.com (27 December 2026). Every review names the weak points, from road noise to thin walls."},
                {"b": "Zone by zone.",
                 "t": "We compare four stay zones so you can choose a base before you choose a hotel."},
            ],
            "outro": "The word “tested” in the title means each stay was checked against live listings, guest reviews, map distances and real 2027 winter rates — not that we slept in all ten beds. When we haven't stayed somewhere ourselves, we don't pretend we have.",
        },
        "faqHeading": "Nha Trang hotel FAQ",
        "faqs": [
            {"q": "Is $160 a night enough for a good hotel in Nha Trang?",
             "a": "Yes. All ten hotels in this guide average between $34 and $158 a night for January–March 2027 weekdays — from a 4-star with a rooftop pool (Daphovina, $34) and a brand-new 5-star 300 m from the beach (Iconique, $44) to two Cam Ranh beach resorts ($127 and $158)."},
            {"q": "Which area of Nha Trang is best for first-time visitors?",
             "a": "The Tran Phu beachfront strip. PANAMA, Iconique, Starcity Bayfront, Novotel, Grand Tourane and December are all within a 5-minute walk of the sand, with the night market, Tram Huong Tower and Vincom Plaza on foot. For a quieter beach pick Pham Van Dong / Hon Chong in the north; for a resort-only trip pick the Cam Ranh peninsula near the airport."},
            {"q": "Where should I stay near Cam Ranh Airport?",
             "a": "The Cam Ranh peninsula: Ana Mandara Cam Ranh is 11.7 km from the terminal and Amiana Resort Cam Ranh 19.3 km (about a 15-minute drive). Both are 15–17 km south of downtown Nha Trang."},
            {"q": "Do Nha Trang hotels include breakfast?",
             "a": "Check the rate details — breakfast is included in some rates and paid in others. Guest reviews single out the breakfast at PANAMA Nha Trang, Iconique, Starcity Bayfront, December Hotel, Daphovina, Hon Chong Retreat and Ana Mandara as a highlight (83–93% of guests rated it especially highly)."},
            {"q": "When is the cheapest time to stay in Nha Trang?",
             "a": "In our samples, March was cheapest: the ten picks averaged about $67 a night on 10 March, against $72 on 13 January and $69 on 17 February. Avoid Tết (Lunar New Year, 6 February 2027) and the days around it — on 10 February several hotels jumped to $140–$4,349."},
            {"q": "Is there a beach you can walk to from every hotel?",
             "a": "From the six city hotels, yes — the beach is 50–400 m away (1–5 minutes on foot). The two northern hotels are 230–400 m from Pham Van Dong / Hon Chong beach, and the two Cam Ranh resorts sit on their own beach (Ana Mandara) or about 100 m from Bai Dai Beach (Amiana)."},
            {"q": "Should I book on Agoda or Trip.com?",
             "a": "Compare both. The two sites draw from different room allotments and promotions, so the cheaper option changes by date and hotel. Every hotel review in this guide links to both — open them in two tabs and book whichever is lower."},
        ],
    }


# --------------------------------------------------------------------------
# Hotel normalisation
# --------------------------------------------------------------------------


def norm_chiangmai_hotel(h: dict) -> dict:
    slug = h["slug"]
    station, dist, mins = CM_LANDMARK[slug]
    traffic = h["transport"].get("trip_com_traffic_note") or ""
    if "Airport" in traffic:
        traffic_sentence = f"Airport run: {traffic}."
    else:
        traffic_sentence = f"Railway station: {traffic}."
    note = (
        f"Chiang Mai has no metro. The nearest landmark is {station}, {dist} away ({mins} min on foot). "
        + traffic_sentence
    )
    photo = h.get("photo") or {}
    cover = {
        "file": "cover.jpg",
        "alt": photo.get("alt") or f"{h['short_name']}, Chiang Mai — hotel photo",
        "caption": photo.get("caption") or f"{h['short_name']} — hotel-supplied photo via Trip.com.",
        "credit": photo.get("credit") or f"{h['short_name']} / Trip.com listing gallery",
        "source": photo.get("source") or "Trip.com hotel gallery (hotel-supplied photo)",
        "source_url": photo.get("source_url") or "",
        "page_url": photo.get("page_url") or f"https://www.trip.com/hotels/chiang-mai-hotel-detail-{h['trip_hotel_id']}/{h['trip_slug']}/",
        "license": photo.get("license") or "Hotel-supplied promotional photo from the property's Trip.com listing.",
        "actual_hotel_photo": True,
    }
    pin = h.get("pinterest") or {}
    return {
        "rank": int(h["rank"]),
        "slug": slug,
        "name": h["name"],
        "full_name": h.get("full_name") or h["name"],
        "short_name": h["short_name"],
        "name_kr": h.get("name_kr"),
        "agoda_name": h.get("agoda_name") or h["name"],
        "trip_hotel_id": int(h["trip_hotel_id"]),
        "trip_slug": h["trip_slug"],
        "agoda_hid": str(h["agoda_hid"]),
        "area": h["area"],
        "area_slug": h["area_slug"],
        "area_short": CM_AREA_SHORT.get(h["area_slug"], h["area"]),
        "address": h["address"],
        "coords": h["coords"],
        "star": h.get("star"),
        "opened_year": h.get("opened_year"),
        "renovated_year": h.get("renovated_year"),
        "metro": {
            "station": station,
            "lines": "songthaew & Grab",
            "distance": dist,
            "walk": f"{mins} min walk",
            "note": note,
            "kind": "landmark",
        },
        "checkin": h["checkin"],
        "checkout": h["checkout"],
        "score": float(h["score"]),
        "reviews": int(h["reviews"]),
        "samples": [
            {"date": s.get("date", ""), "label": s["label"], "krw": int(s["krw"])}
            for s in h["samples"]
        ],
        "nearby": [
            {"name": n["name"], "dist": norm_cm_dist(n["dist"])}
            for n in h.get("nearby", [])
        ],
        "page_title": h["page_title"],
        "meta_description": h["meta_description"],
        "h1": h["h1"],
        "dek": h["dek"],
        "kicker": h["kicker"],
        "best_for": h["best_for"],
        "verdict": h["verdict"],
        "highlights": list(h["highlights"]),
        "rooms": [h["rooms"]] if isinstance(h["rooms"], str) else list(h["rooms"]),
        "downsides": list(h["downsides"]),
        "who_for": list(h["who_for"]),
        "who_not": list(h["who_not"]),
        "faq": [{"q": f["q"], "a": f["a"]} for f in h["faq"]],
        "tips": list(h.get("tips", [])),
        "card_blurb": h["card_blurb"],
        "tags": list(h.get("tags", [])),
        "pillar_blurb": h["pillar_blurb"],
        "pinterest": {
            "title": pin.get("title", h["short_name"]),
            "description": pin.get("description", ""),
            "board": pin.get("board", "Chiang Mai Budget Hotels"),
            "angle": pin.get("angle", ""),
        },
        "price_krw": int(h["price_krw"]),
        "city": "chiangmai",
        "cover": cover,
    }


def norm_nhatrang_hotel(h: dict, content: dict) -> dict:
    slug = h["slug"]
    station, lines, dist, walk, mins, note = NT_TRANSIT[slug]
    first = h["photos"][0]
    cover = {
        "file": "cover.jpg",
        "alt": f"{h['short_name']}, {h['area']}, Nha Trang — hotel photo",
        "caption": f"{h['short_name']} — hotel-supplied photo via Trip.com.",
        "credit": f"{h['short_name']} / Trip.com listing gallery",
        "source": "Trip.com hotel gallery (hotel-supplied photo)",
        "source_url": first.get("source_url", ""),
        "page_url": h.get("trip_page_url") or f"https://www.trip.com/hotels/nha-trang-hotel-detail-{h['trip_hotel_id']}/{h['trip_slug']}/",
        "license": "Hotel-supplied promotional photo from the property's Trip.com listing.",
        "actual_hotel_photo": True,
    }
    nearby = []
    for n in h.get("nearby", []):
        m = nt_dist_m(n.get("distance", ""))
        if m is None or m > 30000:  # drop clearly wrong distances (e.g. 340.5 miles)
            continue
        nearby.append({"name": n["name"], "dist": fmt_m(m), "_m": m})
    nearby.sort(key=lambda x: x["_m"])
    nearby = [{"name": n["name"], "dist": n["dist"]} for n in nearby[:8]]
    out = {
        "rank": int(h["rank"]),
        "slug": slug,
        "name": h["name"],
        "name_kr": h.get("name_ko"),
        "short_name": h["short_name"],
        "agoda_name": h.get("agoda_name") or h["name"],
        "trip_hotel_id": int(h["trip_hotel_id"]),
        "trip_slug": h["trip_slug"],
        "agoda_hid": str(h["agoda_hid"]),
        "area": h["area"],
        "area_slug": h["area_slug"],
        "area_short": NT_AREA_SHORT.get(h["area_slug"], h["area"]),
        "address": h["address"],
        "coords": h["coords"],
        "star": h.get("star"),
        "opened_year": h.get("opened"),
        "renovated_year": h.get("renovated"),
        "metro": {
            "station": station,
            "lines": lines,
            "distance": dist,
            "walk": walk,
            "note": note,
            "kind": "landmark",
        },
        "checkin": h["checkin"],
        "checkout": h["checkout"],
        "score": float(h["score"]),
        "reviews": int(h["reviews"]),
        "samples": [
            {"date": s.get("date", ""), "label": s["label"], "krw": int(s["krw"])}
            for s in h["samples"]
        ],
        "nearby": nearby,
        "price_krw": int(h["price_krw"]),
        "city": "nhatrang",
        "cover": cover,
    }
    for k in ("page_title", "meta_description", "h1", "dek", "kicker", "verdict",
              "highlights", "rooms", "who_for", "who_not", "faq",
              "card_blurb", "tags", "pillar_blurb", "pinterest"):
        out[k] = content[k]
    out["best_for"] = h["best_for_en"]
    out["downsides"] = list(h["downsides_en"])
    return out


# --------------------------------------------------------------------------
# Photos
# --------------------------------------------------------------------------


def photo_dims(path: pathlib.Path) -> tuple[int, int]:
    try:
        with Image.open(path) as im:
            return im.size
    except Exception:
        return (0, 0)


def choose_photos(folder: pathlib.Path, override: str | None = None) -> list[pathlib.Path]:
    """Pick cover + gallery photos: landscape first, up to 8 in total."""
    files = [folder / f"{i:02d}.jpg" for i in range(1, 11)]
    files = [f for f in files if f.exists()]
    land, port = [], []
    for f in files:
        w, h = photo_dims(f)
        (land if w / max(h, 1) >= 1.2 else port).append(f)
    ordered = land + port
    if override:
        pick = folder / override
        if pick.exists():
            ordered = [pick] + [f for f in ordered if f != pick]
    return ordered[:8]

# Cover photo override where the first landscape photo is not the best face of the hotel.
COVER_OVERRIDE = {
    "lantern-chiang-mai-night-bazaar-hotel": "08.jpg",  # dusk exterior of the hotel
}


def install_photos(src_dir: pathlib.Path, city: str, slug: str) -> list[str]:
    folder = src_dir / f"{city}-photos" / slug
    chosen = choose_photos(folder, COVER_OVERRIDE.get(slug))
    if not chosen:
        raise SystemExit(f"no photos for {city}/{slug}")
    out_dir = BASE / "images" / "hotels" / slug
    notes = []
    save_crop(chosen[0], out_dir / "cover.jpg", 16 / 9, 1200, quality=84)
    notes.append(f"cover <- {chosen[0].name}")
    for i, src in enumerate(chosen[1:8], start=2):
        save_crop(src, out_dir / f"photo-{i}.jpg", 4 / 3, 1000, quality=78)
        notes.append(f"photo-{i} <- {src.name}")
    return notes


def install_hero(src_dir: pathlib.Path, city: str, hero_file: str) -> None:
    src = src_dir / city / hero_file
    if not src.exists():
        raise SystemExit(f"missing hero source: {src}")
    save_crop(src, BASE / "images" / f"hero-{city}.jpg", 4 / 3, 1200, quality=85)


def write_images_readme() -> None:
    cities = [read_json(p) for p in sorted((BASE / "data" / "cities").glob("*.json"))]
    cities.sort(key=lambda c: c.get("order", 99))
    hotels = [read_json(p) for p in sorted((BASE / "data" / "hotels").glob("*.json"))]
    order = {c["slug"]: c.get("order", 99) for c in cities}
    hotels.sort(key=lambda h: (order.get(h.get("city"), 99), h["rank"]))
    pins = [p for p in (BASE / "images" / "pins").glob("*.jpg")]
    lines = [
        "# 사진 출처 · 라이선스 (images/)",
        "",
        f"갱신: 2026-12-27 · 도시 히어로 {len(cities)}장(Pexels 예시 사진) + 호텔 커버 {len(hotels)}장(실제 호텔 사진) "
        f"+ 치앙마이·나트랑 갤러리 사진(페이지당 최대 7장) + 핀 이미지 {len(pins)}장(생성물).",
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
    gallery = []
    for h in hotels:
        folder = BASE / "images" / "hotels" / h["slug"]
        extra = sorted(p.name for p in folder.glob("photo-*.jpg"))
        if extra:
            gallery.append((h, extra))
    if gallery:
        lines += [
            "",
            "## 2b. 갤러리 사진 — `images/hotels/<slug>/photo-2.jpg …` (1000×750, 4:3, 실제 호텔 사진)",
            "",
            "치앙마이·나트랑 호텔은 같은 트립닷컴 호텔 갤러리 사진 중 가로형 사진을 최대 7장(커버 포함 페이지당 최대 8장) "
            "4:3으로 크롭·축소해 본문 갤러리에 넣습니다. 원본 파일은 `work-scm/city-hotels/{chiangmai,nhatrang}-photos/<slug>/01–10.jpg`, "
            "출처 URL은 각 폴더의 `photos.json`에 있습니다.",
            "",
            "| 호텔 | 도시 | 갤러리 사진 |",
            "|---|---|---|",
        ]
        for h, extra in gallery:
            city_name = next((c["name"] for c in cities if c["slug"] == h.get("city")), h.get("city"))
            lines.append(f"| {h['short_name']} | {city_name} | {', '.join('`' + x + '`' for x in extra)} |")
    lines += [
        "",
        "## 3. 그 밖의 파일",
        "",
        "- `hotels/<slug>/cover.svg`, `hero-shanghai.svg` — 이전 자체 제작 SVG 일러스트. 사진이 없을 때만 쓰는 폴백(현재 어떤 페이지에서도 참조하지 않음).",
        "- `pins/<pin-id>.jpg` — 핀터레스트용 1000×1500(2:3) 핀 이미지 (`tools/make_pins.py`로 생성; 호텔·도시 실제 사진 + 텍스트 오버레이).",
        "- `../assets/img/favicon.svg`, `../assets/img/logo.svg` — 사이트 아이콘/로고.",
        "",
        "## 4. 사진 교체·추가",
        "",
        "- 호텔 대표 사진: `images/hotels/<slug>/cover.jpg`(1200×675) + `data/hotels/<slug>.json`의 `cover` 크레딧 → `python3 tools/build.py`.",
        "- 도시 히어로: `images/hero-<city>.jpg`(1200×900) + `data/cities/<city>.json`의 `heroPhoto` → `python3 tools/build.py`.",
        "- 도시별 원본 수집 폴더(`work-scm/city-hotels/`)에서 다시 반영: 기존 4개 도시는 `python3 tools/ingest_cities.py`, 치앙마이·나트랑은 `python3 tools/ingest_sea_cities.py` → `python3 tools/build.py`.",
        "- `build.py`가 사진 존재·가로 1200px 이하·hero 4:3 / cover 16:9 비율·크레딧 필드 누락을 검증합니다.",
        "",
    ]
    (BASE / "images" / "README.md").write_text("\n".join(lines), encoding="utf-8")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(DEFAULT_SRC), help="path to city-hotels folder")
    args = ap.parse_args()
    src_dir = pathlib.Path(args.src).resolve()
    data_cities = BASE / "data" / "cities"
    data_hotels = BASE / "data" / "hotels"
    data_cities.mkdir(parents=True, exist_ok=True)
    data_hotels.mkdir(parents=True, exist_ok=True)

    # ---- Chiang Mai ----
    cm_src = read_json(src_dir / "chiangmai" / "hotels.json")
    cm_hotels = []
    for h in cm_src["hotels"]:
        nh = norm_chiangmai_hotel(h)
        write_json(data_hotels / f"{h['slug']}.json", nh)
        cm_hotels.append(nh)
        notes = install_photos(src_dir, "chiangmai", h["slug"])
        print(f"chiangmai/{h['slug']}: {', '.join(notes)}")
    cm_hotels.sort(key=lambda x: x["rank"])
    install_hero(src_dir, "chiangmai", "hero.jpg")
    cm_city = dict(CM_CITY)
    cm_city["pillar"] = chiangmai_pillar(cm_src)
    cm_city["cityGuide"] = {
        "intro": cm_src["city_guide"].get("intro", ""),
        "areas": cm_src["city_guide"].get("areas", []),
        "bookingTips": cm_src["city_guide"].get("booking_tips", []),
    }
    write_json(data_cities / "chiangmai.json", cm_city)

    # ---- Nha Trang ----
    nt_src = read_json(src_dir / "nhatrang" / "hotels.json")
    nt_hotels = []
    for h in nt_src["hotels"]:
        content = NT_HOTELS.get(h["slug"])
        if not content:
            raise SystemExit(f"missing authored Nha Trang content for {h['slug']}")
        nh = norm_nhatrang_hotel(h, content)
        write_json(data_hotels / f"{h['slug']}.json", nh)
        nt_hotels.append(nh)
        notes = install_photos(src_dir, "nhatrang", h["slug"])
        print(f"nhatrang/{h['slug']}: {', '.join(notes)}")
    nt_hotels.sort(key=lambda x: x["rank"])
    install_hero(src_dir, "nhatrang", "hero.jpg")
    nt_city = dict(NT_CITY)
    nt_city["pillar"] = nhatrang_pillar(nt_src)
    nt_city["cityGuide"] = {
        "intro": "",
        "areas": nt_src.get("areas", []),
        "howWePicked": nt_src.get("how_we_picked", ""),
        "priceBasis": nt_src.get("price_basis", ""),
    }
    write_json(data_cities / "nhatrang.json", nt_city)

    write_images_readme()
    print(f"Done. chiangmai: {len(cm_hotels)} hotels · nhatrang: {len(nt_hotels)} hotels")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
