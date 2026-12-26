# 이미지 슬롯 규칙

## 지금 들어 있는 파일 (저작권 문제 없는 자체 제작 일러스트)

- `hero-shanghai.svg` — 홈·필라 가이드 대표 일러스트 (1200×900)
- `hotels/<slug>/cover.svg` — 호텔별 커버 일러스트 (1200×675, 16:9). 카드 썸네일 + 호텔 글 대표 이미지로 사용.
- `pins/<pin-id>.jpg` — 핀터레스트용 1000×1500(2:3) 핀 이미지 11장 (`tools/make_pins.py`로 생성)
- `../assets/img/favicon.svg`, `../assets/img/logo.svg` — 사이트 아이콘/로고

## 실제 사진으로 교체할 때

`hotels/<slug>/` 폴더에 아래 이름으로 넣고 `python3 tools/build.py`를 실행하면 자동 반영됩니다.

| 파일명 | 용도 | 권장 규격 |
|---|---|---|
| `photo-1.jpg` | 카드 썸네일 + 호텔 글 대표 이미지 | 1600×900 이상, 16:9 가로, JPG 300KB 이하 권장 |
| `photo-2.jpg` ~ `photo-6.jpg` | 호텔 글 본문 갤러리 (4:3으로 잘림) | 1200×900 이상, JPG |
| `og.jpg` (선택) | SNS 공유 미리보기 전용 (없으면 photo-1 사용) | 1200×630 |

- 확장자는 `.jpg` 외 `.jpeg`, `.webp`, `.png`도 인식합니다.
- 사진이 하나도 없으면 `cover.svg`가 그대로 유지됩니다.
- SNS 공유 미리보기(og:image)는 지금 `cover.svg`를 가리킵니다. `photo-1.jpg`를 넣고 다시 빌드하면 자동으로 `photo-1.jpg`로 바뀝니다.
- 공식 제휴 이미지(호텔 제공)나 직접 촬영한 사진만 넣어 주세요. 타인 SNS·트립 모먼트 사진은 장기적으로 삭제 요청(DMCA) 위험이 있습니다.
- 10곳 slug: `sushi-light-luxury-hotel`, `yitel-premium-nanjingdonglu`, `central-hotel-shanghai`, `ji-hotel-people-square-fujian-middle`, `bund-riverside-treasury-hotel`, `jinjiang-metropolo-xintiandi`, `city-hotel-shanghai`, `jianguo-hidden-hotel-lujiazui`, `the-yard-boutique-hotel`, `novotel-shanghai-clover`
