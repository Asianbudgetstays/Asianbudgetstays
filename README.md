# Asia Budget Stays — 영문 여행 블로그 (GitHub Pages 정적 사이트)

2026-12-27 갱신 · **7개 도시** — 상하이(10곳)·서울(8곳)·제주(8곳)·부산(8곳)·싱가포르(8곳)·치앙마이(10곳)·나트랑(10곳) = **필라 가이드 7편 + 호텔 리뷰 62편** (홈, about 포함 콘텐츠 페이지 71개) · 사이트 이름(브랜드)은 임시로 `Asia Budget Stays`로 정해 두었습니다 (`site.config.json`에서 한 번에 바꿀 수 있음).

빌드 도구 없이 GitHub Pages에 그대로 올리면 바로 열리는 순수 HTML/CSS/JS 사이트입니다. 외부 폰트 없음. 외부 스크립트는 Google Analytics 4(gtag.js, `site.config.json`의 `site.ga4MeasurementId`) 하나뿐이며, 이 값을 비우고 빌드하면 분석 스크립트가 전 페이지에서 빠집니다.

---

## 1. 폴더 구조

```
en-travel-blog/
├── index.html                      홈 (7개 도시 카드 + 62곳 호텔 파인더: 도시/지역 필터·검색·정렬, 다크/라이트)
├── pillars/
│   ├── where-to-stay-in-shanghai-on-a-budget.html
│   ├── where-to-stay-in-seoul-on-a-budget.html
│   ├── where-to-stay-in-jeju-on-a-budget.html
│   ├── where-to-stay-in-busan-on-a-budget.html
│   ├── where-to-stay-in-singapore-on-a-budget.html
│   ├── where-to-stay-in-chiangmai-on-a-budget.html
│   └── where-to-stay-in-nhatrang-on-a-budget.html    도시별 필라 가이드 7편 (권역 비교표 + 8~10곳 요약 + FAQ)
├── hotels/                         호텔 리뷰 62편 (<slug>.html — 상하이·치앙마이·나트랑 각 10 + 서울·제주·부산·싱가포르 각 8)
├── about.html                      소개 · 제휴 고지 · 개인정보 요약
├── 404.html
├── assets/
│   ├── css/style.css               전체 스타일 (라이트/다크 자동 + 수동 토글, 도시 카드 스타일 포함)
│   ├── js/site.js                  테마 토글, 홈 도시/지역 필터·검색·정렬 (?city=·?area= 딥링크)
│   └── img/favicon.svg, logo.svg
├── images/
│   ├── hero-<city>.jpg             도시 히어로 7장 (1200×900, Pexels 무료 상업용 · 출처는 images/README.md)
│   ├── hero-shanghai.svg           이전 자체 제작 일러스트 (사진이 없을 때만 쓰는 폴백)
│   ├── hotels/<slug>/cover.jpg     호텔별 실제 호텔 사진 62장 (1200×675, 트립닷컴 호텔 갤러리 제공 사진 · 크레딧은 각 호텔 JSON `cover`)
│   ├── hotels/<slug>/photo-2..8.jpg 치앙마이·나트랑 호텔 갤러리 사진 (1000×750, 4:3 · 페이지당 최대 7장)
│   ├── hotels/<slug>/cover.svg     이전 SVG 커버 (상하이 10곳 폴백 전용, 현재 미참조)
│   ├── pins/<pin-id>.jpg           핀터레스트용 1000×1500 핀 이미지 69장 (필라 7 + 호텔 62)
│   └── README.md                   사진 출처(작가·URL)·라이선스·교체 규칙
├── data/
│   ├── cities/<city>.json          도시 7곳 메타데이터 (히어로 크레딧, 도시 설명, 필라 본문·권역표·FAQ·예산 티어)
│   └── hotels/<slug>.json          호텔별 원문 데이터 62개 ("city"로 도시 연결, 가격·주소·장단점·FAQ·핀 문구·커버 사진 크레딧 `cover`)
├── site.config.json                사이트 이름·주소·제휴 ID·환율·아고다 인증 메타
├── tools/ingest_cities.py          기존 5개 도시 수집 데이터(city-hotels/)를 data/·images/로 정규화하는 스크립트
├── tools/ingest_sea_cities.py      치앙마이·나트랑 수집 데이터(city-hotels/)를 data/·images/로 정규화하는 스크립트
├── tools/build.py                  위 데이터로 전체 사이트를 다시 생성·검증하는 스크립트
├── tools/make_pins.py              핀 이미지(1000×1500 JPG) 생성 스크립트 (PIL)
├── pinterest-pins.json             핀 69개 세트 (제목 100자 이내, 설명 500자 이내, 보드, URL)
├── pinterest-guide.md              핀 운영 가이드 (복사용 문구 포함)
├── sitemap.xml, robots.txt, .nojekyll
└── README.md
```

- 도메인 주소 기준: `https://gyounghomin-bot.github.io/en-travel-blog/` (연결된 GitHub 계정 `gyounghomin-bot`, 리포 이름은 제안값 `en-travel-blog`)
- 모든 내부 링크는 상대 경로라서 리포 이름이 바뀌어도 페이지는 그대로 동작함.

---

## 2. GitHub Pages 배포 (예시 명령)

리포 루트가 이 폴더(`work-scm/en-travel-blog/`)가 되도록 올리면 됩니다.

```bash
cd work-scm/en-travel-blog
git init -b main
git add .
git commit -m "Launch Asia Budget Stays: Shanghai guide + 10 hotel reviews"

# Public 리포 생성 + 푸시 (무료 GitHub Pages는 public 리포만 가능)
gh repo create gyounghomin-bot/en-travel-blog --public --source=. --remote=origin --push

# GitHub Pages 켜기 (main 브랜치 루트)
gh api --method POST repos/gyounghomin-bot/en-travel-blog/pages \
  -f "source[branch]=main" -f "source[path]=/"
```

- 몇 분 뒤 `https://gyounghomin-bot.github.io/en-travel-blog/` 열림.
- 리포 이름을 다르게 정했다면 `site.config.json`의 `site.githubRepo`와 `site.baseUrl`을 고치고 `python3 tools/build.py` → `python3 tools/make_pins.py`를 다시 실행해 주세요. (canonical·sitemap·og:image·핀 URL이 한 번에 갱신됨)
- **주소를 `asiabudgetstays` 조직 등으로 옮길 때:** `site.config.json`의 `site.baseUrl` 한 곳만 바꾸면 됩니다 — 예: `https://asiabudgetstays.github.io`(조직 사이트) 또는 `https://asiabudgetstays.github.io/en-travel-blog`(조직 아래 프로젝트 리포). `site.githubUser`/`site.githubRepo`는 `pinterest-pins.json`의 안내 문구용으로만 쓰이니 함께 바꿔 주세요. 바꾼 뒤 `python3 tools/build.py`를 실행하면 canonical·og:image·sitemap.xml·robots.txt·JSON-LD·핀 URL까지 전부 새 주소로 바뀝니다. (모든 페이지 내부 링크와 이미지 경로는 상대 경로라 주소가 바뀌어도 그대로 동작합니다.) 설정 파일을 건드리지 않고 미리 보려면 `SITE_BASE_URL=https://asiabudgetstays.github.io python3 tools/build.py`로 한 번 빌드해 보고, 확인 후 `python3 tools/build.py`로 원래 설정대로 되돌리면 됩니다.

---

## 3. 제휴 링크 — 영문판으로 바뀐 점 & 일괄 교체 방법

`site.config.json` → `affiliate` 값만 고치고 `python3 tools/build.py`를 실행하면 전 페이지·사이트맵·핀 파일이 한꺼번에 갱신됩니다.

| 항목 | 현재 값 (기존 한국용 유지) | 바뀐 부분 |
|---|---|---|
| 트립닷컴 | `domain: www.trip.com` · `allianceId: 10691199` · `sid: 339206841` · `locale: en-US` · `curr: USD` | `kr.trip.com` → `www.trip.com`, 링크 끝에 `&locale=en-US&curr=USD` 추가 |
| 아고다 | `cid: 1982481` · `hl: en-us` · `currency: USD` · `pcs: 1` | 2026-12-26 새 사이트 등록 후 새 CID(1982481), `hl=en-us` + `currency=USD` 추가 |

- 호텔별 `trip_sub3`(광고ID `D2264xxxx`)는 `data/hotels/<slug>.json`의 `trip_ad_id`에 있습니다.
- 트립닷컴에서 **영문 사이트용 새 SID**를 발급받으면: `site.config.json`의 `trip.sid`를 바꾸고(필요시 `trip_ad_id`도 호텔별로 새로 발급받아 교체) → `python3 tools/build.py`.
- 아고다에서 **영문 사이트용 새 CID**를 받으면: `agoda.cid`를 바꾸고 `python3 tools/build.py`.
- 링크 생성 규칙 (build.py):
  - 트립: `https://www.trip.com/hotels/{city}-hotel-detail-{hotel_id}/{trip_slug}/?Allianceid=…&SID=…&trip_sub1=&trip_sub3={ad_id}&locale=en-US&curr=USD` (상하이 호텔만 `trip_sub3` 광고ID 포함, 나머지 4개 도시는 생략)
  - 아고다: `https://www.agoda.com/partners/partnersearch.aspx?pcs=1&cid=…&hl=en-us&currency=USD&hid={agoda_hid}`
  - 참고: 아고다 UI 언어는 방문자 브라우저의 언어(`Accept-Language`)를 기준으로 서버가 `/ko-kr/`·`/en-us/` 경로를 고르므로, 한국어 브라우저에서는 링크 파라미터(`hl`, `lang`, `/en-us/` 경로 등)로 영어를 강제할 수 없음(실측). `hl=en-us`는 아고다가 공식 Text Link 도구에서 생성하는 영어 기본값 링크이며, 해외 방문자(영어 브라우저)에게는 영어로 열림. `currency=USD`는 파라미터로 통화 강제 가능(실측).
- 모든 제휴 링크에는 `rel="sponsored nofollow noopener"` + `target="_blank"`가 붙어 있고, 모든 글 상단·하단에 FTC 문구가 들어갑니다:
  > Disclosure: This post contains affiliate links. If you book through them, we may earn a small commission at no extra cost to you.

---

## 4. 아고다 도메인 인증 대비

모든 HTML의 `<head>` 맨 끝에 `<!-- AGODA_VERIFICATION_META -->` 주석 자리가 있습니다.
- **자동:** 아고다 파트너센터에서 받은 메타태그 문자열을 `site.config.json`의 `site.agodaVerificationMeta`에 넣고 `python3 tools/build.py` → 모든 페이지에 자동 삽입됩니다.
- **수동:** 각 HTML 파일에서 `<!-- AGODA_VERIFICATION_META -->` 바로 아래 줄에 붙여넣어도 됩니다.
- HTML 파일 업로드 방식이면 인증 파일(예: `agoda-verification.html`)을 이 폴더 루트에 그대로 두면 됩니다.

---

## 4-1. Google Analytics 4 (GA4)

- GA4 계정/속성 `Asian Budget Stays`, 웹 데이터 스트림 `Asian Budget Stays` (`https://asianbudgetstays.github.io/Asianbudgetstays/`), 측정 ID **`G-PHJHZTT217`**.
- 측정 ID는 `site.config.json`의 `site.ga4MeasurementId`에 있습니다. `python3 tools/build.py`를 실행하면 모든 HTML 페이지(홈·필라 7편·호텔 62편·about·404 = 72개) `<head>` 끝에 gtag.js 스니펫이 자동 삽입되고, 빌드 검증이 72개 페이지 모두에 스니펫이 들어갔는지 확인합니다.
- 스니펫은 `gtag.js` 직접 설치 방식(`googletagmanager.com/gtag/js?id=G-…` + `gtag('config', 'G-…')`)입니다. GA4 관리 화면이 함께 제시한 GTM 컨테이너(`GTM-PNMV7QVF`)는 쓰지 않습니다.
- 끄려면 `site.ga4MeasurementId`를 빈 문자열로 두고 다시 빌드하면 됩니다.
- 방문자 수·조회수는 `https://analytics.google.com/` → 보고서 → `참여도 > 개요`(실시간은 `보고서 > 실시간`)에서 확인합니다.

---

## 5. 사진 (이미지 슬롯)

2026-12-26 도시 통합 빌드부터 사진 구성이 바뀌었습니다.

- **호텔 커버 62장 (실제 호텔 사진):** `images/hotels/<slug>/cover.jpg` (1200×675, 16:9) — 모두 그 호텔의 **트립닷컴 호텔 갤러리 제공 사진**(호텔 제공 홍보 사진)입니다. 상하이 10곳은 `city-hotels/shanghai-photos/`, 서울·제주·부산·싱가포르 32곳은 `city-hotels/<city>/images/`, 치앙마이·나트랑 20곳은 `city-hotels/{chiangmai,nhatrang}-photos/<slug>/` 원본을 16:9로 크롭해 넣었습니다. 치앙마이는 같은 원본에서 4:3 갤러리 사진(photo-2..8)도 만듭니다. 크레딧·캡션·원본 URL은 각 `data/hotels/<slug>.json` → `cover` (`actual_hotel_photo: true`, `source_url`, `page_url`, `credit`, `license`).
  - 호텔 페이지·카드의 사진 아래에 캡션 + `Photo: 호텔명 / Trip.com listing gallery` 링크가 자동으로 붙습니다 (`photo_credit()`).
  - `about.html`의 “Photos” 절에도 “호텔 사진은 트립닷컴 갤러리 제공 사진, 히어로는 Pexels 예시 사진”이라고 구분해 안내합니다.
- **도시 히어로 5장 (Pexels 예시 사진):** `images/hero-<city>.jpg` (1200×900, 4:3) — `hero-shanghai.jpg`(Pexels Zhengyang TIAN), `hero-seoul.jpg`(Hyeok Jang), `hero-jeju.jpg`(현우 조), `hero-busan.jpg`(Nezaket), `hero-singapore.jpg`(Gatsby Yang). Pexels License(무료 상업적 이용)이며, 캡션에 “illustrative city photo (not a hotel)”와 작가 링크가 붙습니다. 크레딧은 `data/cities/<city>.json` → `heroPhoto`.
- 이전 자체 제작 SVG(`cover.svg`, `hero-shanghai.svg`)는 사진이 없을 때 쓰는 폴백이고, 현재 어떤 페이지에서도 참조하지 않습니다. (`build.py`는 사진이 없는 호텔에만 `cover.svg`를 생성합니다.)
- 사진 출처·원본 URL·라이선스는 **`images/README.md`**에 정리되어 있습니다.
- 사진을 바꿀 때는 `images/hotels/<slug>/cover.jpg`(1200×675)와 같은 호텔 JSON의 `cover` 크레딧을 고친 뒤 `python3 tools/build.py`. `build.py`는 사진 존재·가로 1200px 이하·hero 4:3 / cover 16:9 비율·크레딧 필드 누락·`actual_hotel_photo` 수를 검증합니다.

---

## 6. 콘텐츠 수정·추가

- 호텔 문구·가격·주소·FAQ·핀 문구·커버 크레딧: `data/hotels/<slug>.json` 수정 → `python3 tools/build.py`.
- 도시 필라 본문·권역표·예산 티어·FAQ·히어로 크레딧: `data/cities/<city>.json`의 `pillar` / `heroPhoto` 수정 → `python3 tools/build.py`. (상하이 필라 문구도 이제 `data/cities/shanghai.json`에 있습니다.)
- 도시 추가: `data/cities/<new>.json` + `data/hotels/*.json`에 `"city": "<new>"` + 사진/히어로 → `python3 tools/build.py`.
- 도시별 원본 수집 데이터 재반영: `python3 tools/ingest_cities.py` (기본 원본 경로 `work-scm/city-hotels/`, `--src`로 변경) → `python3 tools/build.py` → `python3 tools/make_pins.py`.
- 사이트 이름·태그라인·작가명: `site.config.json`의 `site.*`.
- 환율: `site.config.json`의 `fx.usdKrw` (현재 1 USD = 1,333 KRW, 2026-12-25 기준). 바꾸면 모든 USD 표시가 다시 계산됩니다.
- 검증: `build.py`가 제휴 파라미터(`SID=339206841`, `cid=1982481`, 호텔별 `trip_hotel_id`/`trip_slug`/`agoda_hid`) 누락, GA4(`G-PHJHZTT217`)·Google verification 메타 누락, FTC 고지문 누락, 내부 깨진 링크, sitemap URL 수(71), 핀 제목 100자/설명 500자 초과, 사진 누락·크레딧 누락·1200px 초과·비율 불일치를 자동으로 잡아 에러로 멈춥니다.

---

## 7. Pinterest

- `pinterest-pins.json`: 핀 **69개** (도시 필라 7 + 호텔 62). 각 핀에 `title`(≤100자), `description`(≤500자), `board`, `city`, `city_name`, `url`, `image`, `keywords`, `title_length`, `description_length`. 상하이 핀 id는 기존 `pillar-shanghai-where-to-stay` / `hotel-01-…`~`hotel-10-…` 그대로 유지, 새 도시는 `pillar-<city>-where-to-stay` / `hotel-<city>-01-<slug>` 형식.
- `pinterest-guide.md`: 보드 17개 추천, 업로드 순서, 복사용 문구 69개.
- `images/pins/*.jpg`: 1000×1500(2:3) 핀 이미지 69장 — 호텔 커버(62장)·도시 히어로(7장) 실제 사진 기반, 하단 그라데이션에 뱃지·호텔명·가격·브랜드만 표기. 바로 업로드 가능 (`python3 tools/make_pins.py`).
- 핀 URL은 `https://asianbudgetstays.github.io/Asianbudgetstays/...` 기준. 리포 이름이 바뀌면 config 수정 후 재빌드.

---

## 8. 다시 빌드하기

```bash
cd work-scm/en-travel-blog
python3 tools/ingest_sea_cities.py  # (치앙마이·나트랑 데이터를 다시 반영할 때만)
python3 tools/build.py        # 페이지 72개(콘텐츠 71 + 404)·사이트맵·pinterest 파일 재생성 + 검증
python3 tools/make_pins.py    # (선택) 핀 이미지 69장 재생성 — Pillow 필요
python3 tools/ingest_cities.py  # (선택) 도시별 원본 수집 데이터 재정규화 + 사진 크롭
SITE_BASE_URL=https://asiabudgetstays.github.io python3 tools/build.py   # (선택) 새 주소 미리보기 빌드
```

### GitHub Pages 배포 (현재 운영 주소)

- 리포: `Asianbudgetstays/Asianbudgetstays` (remote `asianbudgetstays`), Pages 소스: `gh-pages` 브랜치 루트.
- 배포: `git push asianbudgetstays main && git push asianbudgetstays main:gh-pages`

## 9. 참고: 콘텐츠 근거

- 상하이 호텔 10곳 데이터: `work-scm/hotel_check_result.json`, `work-scm/hotel_info.json`, `work-scm/shanghai_affiliate_links.json` (2026-12-25 수집분) + 실제 호텔 사진 `work-scm/city-hotels/shanghai-photos/`.
- 서울·제주·부산·싱가포르 호텔 32곳 데이터·사진: `work-scm/city-hotels/{seoul,jeju,busan,singapore}/hotels.json` + `images/` (각 도시 소싱 작업 2026-12-26 수집 — 가격은 Trip.com 2026-12-26 조회, 2027-01-13·02-10·03-10 평일 기준).
- 게스트 평점·리뷰 수: 각 호텔 트립닷컴 페이지 (2026-12-26 조회).
- 환율: 2026-12-25 기준 1 USD ≈ 1,333 KRW.
