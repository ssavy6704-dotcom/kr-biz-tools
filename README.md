# kr-biz-tools

공개된 정부·공공기관 자료를 그대로 옮겨 만든 무료 계산기 모음 (국문).
Cloudflare Pages `https://kr-biz-tools.pages.dev/` 가 이 저장소의 `main` 브랜치를 자동 배포한다.

## 경로

| 경로 | 파일 | 내용 |
|---|---|---|
| `/` | `index.html` | 허브 — 계산기 2종 소개·링크, 기준과 출처, 운영 원칙 |
| `/solar/` | `solar/index.html` | 소규모 태양광 현물시장 vs 전환입찰(고정가격) 수익 계산기 |
| `/policy-fund/` | `policy-fund/index.html` | 소상공인 정책자금 자가진단 & 대출 상환 시뮬레이터 |
| `/robots.txt` | `robots.txt` | 전체 허용 + sitemap 안내 |
| `/sitemap.xml` | `sitemap.xml` | 위 3개 URL |
| `/404.html` | `404.html` | 없는 주소 안내(noindex) — 사이트맵에 넣지 않음 |

## 원본(제작 소스)

| 배포 파일 | 원본 |
|---|---|
| `index.html` | `projects/ai-income/kr-biz-tools-hub.html` |
| `solar/index.html` | `projects/ai-income/solar-bidding-calculator.html` |
| `policy-fund/index.html` | `projects/ai-income/policy-fund-simulator.html` |

원본을 고친 뒤 아래처럼 복사하고 `tests/site_test.py`를 돌린다.

```sh
cp projects/ai-income/kr-biz-tools-hub.html          repos/kr-biz-tools/index.html
cp projects/ai-income/solar-bidding-calculator.html  repos/kr-biz-tools/solar/index.html
cp projects/ai-income/policy-fund-simulator.html     repos/kr-biz-tools/policy-fund/index.html
python3 repos/kr-biz-tools/tests/site_test.py
```

## 검사

`python3 tests/site_test.py` — 세 페이지를 한 사이트로 보고 검사한다.

- 구조·메타: title/description 길이, canonical, og:url, robots
- 내부 링크가 실제 파일로 존재하는지
- 세 페이지 공통 내비게이션(`.sitenav`)과 현재 페이지 표시
- 외부 스크립트·스타일·이미지 없음 (자기 canonical 주소만 허용)
- 개인정보·소속기관·계좌 형태 문자열 없음
- 계산기 구성(탭·id·면책 문구)과 정책자금 코어 계산(quickjs 있을 때)
- robots.txt·sitemap.xml 정합성, 404 페이지(noindex·복귀 링크)

정책자금 계산 로직·UI 전체 검증은 `projects/ai-income/.src/test_pfs.py`(84건),
태양광 계산기는 `projects/ai-income/tests/solar_*_test.py`가 원본 파일을 대상으로 검사한다.

## 구성

Pure static HTML/CSS/JS. 빌드 단계 없음, 외부 에셋 없음. 입력값은 브라우저에서만 계산하고 서버로 보내지 않는다.
