# 이미지 슬롯 규칙 · 사진 출처

## 지금 들어 있는 사진 (2026-12-26 적용 — Pexels 무료 상업용 사진)

모든 사진은 **Pexels License**(무료 상업적 이용 가능 · 출처 표시 의무 없음, 본 사이트는 사진마다 크레딧 표기)로 배포된 사진을 Pexels CDN(`images.pexels.com`)에서 내려받아 **가로 1200px 이하**로 크롭·최적화해 로컬 JPEG으로 저장한 것입니다. 외부 이미지 링크를 직접 불러오지 않으므로 GitHub Pages에서 링크가 끊기지 않습니다.

> ⚠️ 이 사진들은 **예시(illustrative) 스톡 사진**입니다. 도시·동네·랜드마크 또는 일반적인 호텔 객실/로비를 보여줄 뿐, 리뷰하는 해당 호텔의 실제 사진이 아닙니다. 사진 아래 figcaption에 `not the hotel itself / not this property` 문구와 작가 크레딧이 `build.py`가 자동으로 붙입니다.

- 라이선스 전문: <https://www.pexels.com/license/> — 무료 사용·상업적 사용 허용, 출처 표시 불필요(권장). 사진을 변형 없이 그대로 판매하거나 Pexels를 모방한 서비스를 만드는 용도는 금지.
- 크레딧 데이터 위치: 히어로 → `site.config.json`의 `site.heroPhoto`, 호텔 커버 → `data/hotels/<slug>.json`의 `cover` 블록.
- 원본 내려받기: `https://images.pexels.com/photos/<id>/pexels-photo-<id>.jpeg?auto=compress&cs=tinysrgb&w=2000` → Pillow로 크롭(hero 4:3, 커버 16:9) → 1200px 리사이즈 → JPEG quality 82, progressive, 메타데이터 제거(파일당 75~204KB).

### 히어로 (홈 · 필라 가이드 · og:image)

| 파일 | 크기 | 내용 | 작가 (Pexels 프로필) | 사진 페이지 (Pexels) | 원본 |
|---|---|---|---|---|---|
| `hero-shanghai.jpg` | 1200×900 (4:3) | 상하이 야경 스카이라인 — 동방명주·푸둥 고층 빌딩과 황푸강 반영 | Zhengyang TIAN · <https://www.pexels.com/@zhengyang-tian-2152549665/> | <https://www.pexels.com/photo/shanghai-skyline-at-night-with-oriental-pearl-tower-35919936/> | 6048×4032 |

### 호텔 커버 (`hotels/<slug>/cover.jpg` — 카드 썸네일 + 호텔 글 대표 이미지 + og:image, 1200×675, 16:9)

| # | 호텔 slug | 사진 내용 | 작가 (Pexels 프로필) | 사진 페이지 (Pexels) | 원본 |
|---|---|---|---|---|---|
| 1 | `sushi-light-luxury-hotel` | 예원(위위안) 야간 조명 전통 누각 (Yuyuan Garden) | Cem Gizep · <https://www.pexels.com/@cem-gizep-912970579/> | <https://www.pexels.com/photo/illuminated-traditional-chinese-pagoda-at-night-37604903/> | 7728×5152 |
| 2 | `yitel-premium-nanjingdonglu` | 난징둥루(난징 로드) 야간 네온 거리 | Margo Evardson · <https://www.pexels.com/@margo-evardson-2158292018/> | <https://www.pexels.com/photo/vibrant-nightlife-on-nanjing-road-shanghai-40884900/> | 2475×3712 |
| 3 | `central-hotel-shanghai` | 넓은 모던 호텔 로비 라운지 | Erik Mclean · <https://www.pexels.com/@introspectivedsgn/> | <https://www.pexels.com/photo/hotel-lobby-18426842/> | 4240×2832 |
| 4 | `ji-hotel-people-square-fujian-middle` | 모던 호텔 객실 (더블 베드·책상·우드 플로어) | Pixabay · <https://www.pexels.com/@pixabay/> | <https://www.pexels.com/photo/black-laptop-placed-on-table-271618/> | 5616×3748 |
| 5 | `bund-riverside-treasury-hotel` | 와이탄·황푸강 황혼 스카이라인 (노스 번드 콘셉트) | Olivia Cai · <https://www.pexels.com/@olivia-cai-2152171456/> | <https://www.pexels.com/photo/shanghai-skyline-at-dusk-with-bund-view-32062049/> | 6000×3368 |
| 6 | `jinjiang-metropolo-xintiandi` | 톈쯔팡 골목의 컬러 등불 (신천지·톈쯔팡 권역) | ha ha · <https://www.pexels.com/@hhaa/> | <https://www.pexels.com/photo/tianzifang-shopping-area-in-shanghai-19907280/> | 7866×7409 |
| 7 | `city-hotel-shanghai` | 징안사(징안 템플) 금빛 지붕과 마천루 (화이하이루·징안 권역) | Yudi Ding · <https://www.pexels.com/@yudi-ding-2155130552/> | <https://www.pexels.com/photo/golden-rooftops-of-jing-an-temple-in-shanghai-37238911/> | 3500×2334 |
| 8 | `jianguo-hidden-hotel-lujiazui` | 루자쭈이 스카이라인 주간 (상하이 타워·황푸강) | yu wang · <https://www.pexels.com/@yu-wang-2162261960/> | <https://www.pexels.com/photo/skyline-of-lujiazui-financial-district-shanghai-38185635/> | 6192×4128 |
| 9 | `the-yard-boutique-hotel` | 부티크 느낌의 모던 객실 (우드 헤드보드·데스크) | Pixabay · <https://www.pexels.com/@pixabay/> | <https://www.pexels.com/photo/person-showing-bedroom-interior-237371/> | 4000×2669 |
| 10 | `novotel-shanghai-clover` | 상하이 디즈니랜드 성 (맑은 하늘) | Paloma Lian · <https://www.pexels.com/@paloma-lian-420899116/> | <https://www.pexels.com/photo/enchanted-castle-at-shanghai-disneyland-on-a-bright-day-34402837/> | 2686×4029 |

### 그 밖의 파일 (변경 없음)

- `hotels/<slug>/cover.svg`, `hero-shanghai.svg` — 이전 자체 제작 SVG 일러스트. 사진이 없을 때 쓰는 **폴백**으로만 남겨 둠(현재 어떤 페이지에서도 참조하지 않음).
- `pins/<pin-id>.jpg` — 핀터레스트용 1000×1500(2:3) 핀 이미지 11장 (`tools/make_pins.py`로 생성)
- `../assets/img/favicon.svg`, `../assets/img/logo.svg` — 사이트 아이콘/로고

## 사진 교체·추가할 때

`hotels/<slug>/` 폴더에 `cover.jpg`(대표, 1200×675 · 16:9) 또는 `photo-1.jpg`(대표) ~ `photo-6.jpg`(갤러리, 4:3으로 잘림)를 넣고 `python3 tools/build.py`를 실행하면 자동 반영됩니다. `build.py`가 사진 존재·가로 1200px 이하·hero 4:3 / cover 16:9 비율·크레딧 필드를 검증합니다.

| 파일명 | 용도 | 규격 |
|---|---|---|
| `cover.jpg` (= `data/hotels/<slug>.json` → `cover.file`) | 카드 썸네일 + 호텔 글 대표 이미지 + og:image | **1200×675 (16:9)**, 가로 1200px 이하, JPG 250KB 이하 권장 |
| `photo-1.jpg` (기존 자동 인식 슬롯) | `cover` 블록이 없을 때 대표 이미지로 사용 | 1200×675 권장, 가로 1200px 이하 |
| `photo-2.jpg` ~ `photo-6.jpg` | 호텔 글 본문 갤러리 (4:3으로 잘림) | 1200×900 권장 |

- 확장자는 `.jpg` 외 `.jpeg`, `.webp`, `.png`도 인식합니다(대표 이미지는 `cover.jpg` 우선).
- 사진을 바꾸면 같은 호텔 JSON의 `cover.alt` / `cover.caption` / `photographer` / `photographer_url` / `source_url`도 함께 고쳐 주세요. `caption`에는 `not this property` 같은 예시 사진 안내를 유지합니다.
- 히어로를 바꾸려면 `images/hero-shanghai.jpg`(1200×900)와 `site.config.json`의 `site.heroPhoto`를 고치고 다시 빌드합니다.
- 공식 제휴 이미지(호텔 제공)나 직접 촬영한 사진만 넣어 주세요. 타인 SNS·트립 모먼트 사진은 장기적으로 삭제 요청(DMCA) 위험이 있습니다.
- 10곳 slug: `sushi-light-luxury-hotel`, `yitel-premium-nanjingdonglu`, `central-hotel-shanghai`, `ji-hotel-people-square-fujian-middle`, `bund-riverside-treasury-hotel`, `jinjiang-metropolo-xintiandi`, `city-hotel-shanghai`, `jianguo-hidden-hotel-lujiazui`, `the-yard-boutique-hotel`, `novotel-shanghai-clover`
