# kr-biz-tools

공개된 정부·공공기관 자료를 그대로 옮겨 만든 무료 계산기·가이드 모음 (국문).
Cloudflare Pages `https://kr-biz-tools.pages.dev/` 가 이 저장소의 `main` 브랜치를 자동 배포한다.

## 경로

| 경로(최종 URL) | 파일 | 내용 |
|---|---|---|
| `/` | `index.html` | 허브 — 계산기 2종·가이드 2편 소개, 기준과 출처, 운영 원칙 |
| `/solar/` | `solar/index.html` | 소규모 태양광 현물시장 vs 전환입찰(고정가격) 수익 계산기 |
| `/policy-fund/` | `policy-fund/index.html` | 2027 중진공 vs 소진공 정책자금 판별기(공고 제2026-686호·제2026-705호, FAQ 5문항·FAQPage JSON-LD) + 2026 공개 기준 소상공인 정책자금 자가진단 & 대출 상환 시뮬레이터 |
| `/jeonse-2027/` | `jeonse-2027/index.html` | 2027 전세대출 규제 자가체크 — 비거주 1주택자 전세대출 제한, 1주택자 보증비율 축소(수도권·규제 70%, 그 외 80%), DSR 소득산정(20%·30% 초과 시 2·3개년 평균). FAQ 6문항·FAQPage JSON-LD |
| `/guides/` | `guides/index.html` | 실전 가이드 목록 |
| `/guides/solar-bidding-guide` | `guides/solar-bidding-guide.html` | 태양광 현물거래(SMP+REC) vs 고정가격계약 비교 실전 가이드 |
| `/guides/policy-fund-guide` | `guides/policy-fund-guide.html` | 소상공인·개인사업자 정책자금 및 특례보증 준비 가이드 |
| `/about` | `about.html` | 사이트 소개 — 대상, 제공 도구, 운영 원칙, 출처, 문의처 |
| `/privacy` | `privacy.html` | 개인정보처리방침 — 브라우저 내 계산, 쿠키·Google AdSense, Cloudflare 로그, 맞춤형 광고 해제 (시행일 2026-12-19) |
| `/terms` | `terms.html` | 이용약관 — 참고용 정보·자문 아님, 면책, 저작권, 변경 고지 (시행일 2026-12-19) |
| `/joseon-tazza/` | `joseon-tazza/index.html` | 《조선 타짜》 1분 화투 체험판 (별도 화풍, 공통 메뉴·푸터만 연결) |
| `/robots.txt` | `robots.txt` | 전체 허용 + Mediapartners-Google + sitemap 안내 |
| `/sitemap.xml` | `sitemap.xml` | 위 공개 URL 11개 (404 제외) |
| `/404.html` | `404.html` | 없는 주소 안내(noindex) — 사이트맵에 넣지 않음 |

> Cloudflare Pages가 `*.html` 요청을 확장자 없는 주소로 308 리다이렉트(pretty URL)하므로, canonical·og:url·sitemap·내부 링크는 모두 최종 200 주소(`/privacy`, `/guides/solar-bidding-guide` 등)를 쓴다. `.html` 주소로 들어와도 같은 페이지로 넘어간다.

모든 페이지 상단 메뉴(`.sitenav`): 홈 · 태양광 수익 계산기 · 소상공인 정책자금 · 2027 전세대출 체크 · 가이드 · 소개 · 개인정보처리방침 · 이용약관.

## 문의처 플레이스홀더

`privacy.html`·`terms.html`·`about.html`의 연락처는 모두 `contact@example.com` 플레이스홀더다.
정식 운영 전에 실제 수신 주소로 한 번에 교체한다.

```sh
grep -rn "contact@example.com" *.html
sed -i 's/contact@example\.com/실제주소@도메인/g' privacy.html terms.html about.html
python3 tests/site_test.py   # 이메일이 플레이스홀더만 남았는지 검사(E-2)가 실패로 바뀌면 교체 성공
```

## 원본(제작 소스)

| 배포 파일 | 원본 |
|---|---|
| `index.html` | `projects/ai-income/kr-biz-tools-hub.html` |
| `solar/index.html` | `projects/ai-income/solar-bidding-calculator.html` |
| `policy-fund/index.html` | `projects/ai-income/policy-fund-simulator.html` |

원본을 고친 뒤 아래처럼 복사하고 `tests/site_test.py`를 돌린다. (가이드·법적 고지 페이지는 이 저장소가 원본이다.)

```sh
cp projects/ai-income/kr-biz-tools-hub.html          repos/kr-biz-tools/index.html
cp projects/ai-income/solar-bidding-calculator.html  repos/kr-biz-tools/solar/index.html
cp projects/ai-income/policy-fund-simulator.html     repos/kr-biz-tools/policy-fund/index.html
python3 repos/kr-biz-tools/tests/site_test.py
```

## 검사

`python3 tests/site_test.py` — 모든 페이지를 한 사이트로 보고 검사한다.

- 구조·메타: title/description 길이, canonical, og:url, robots, 태그 짝, id 중복
- 내부 링크 전수: `/...` 링크와 `#해시` 대상이 실제 파일·id로 존재하는지
- 공통 내비게이션(`.sitenav`)·푸터 링크 5종(홈·가이드·소개·개인정보처리방침·이용약관)과 현재 페이지 표시
- 외부 스크립트·스타일·이미지 없음 (자기 canonical 주소만 허용)
- 개인정보·소속기관·계좌 형태 문자열 없음, 문의처는 플레이스홀더만
- 필수 고지 3페이지 내용(시행일, AdSense·쿠키·광고 해제, 자문 아님·면책·저작권 등)과 가이드 2편 분량(본문 1,200~2,600자)·표·FAQ·JSON-LD
- 계산기 구성(탭·id·면책 문구)과 정책자금 코어 계산(quickjs 있을 때), 2027 판별기 수치·일정·FAQ·FAQPage JSON-LD, 2027 전세대출 자가체크 페이지(보증비율·자가체크 로직·면책·FAQ·JSON-LD)
- robots.txt·sitemap.xml 정합성, 404 페이지(noindex·메뉴), 조선 타짜 페이지 메뉴·태그 짝

정책자금 계산 로직·UI 전체 검증은 `projects/ai-income/.src/test_pfs.py`(130건 — 2026 계산기 84건 + 2027 판별기 46건),
태양광 계산기는 `projects/ai-income/tests/solar_*_test.py`가 원본 파일을 대상으로 검사한다.

## 구성

Pure static HTML/CSS/JS. 빌드 단계 없음, 외부 에셋 없음. 입력값은 브라우저에서만 계산하고 서버로 보내지 않는다.
광고(Google AdSense)는 심사 승인 후 `solar/index.html`의 `.ad-slot` 등에 script를 삽입한다. 승인 전까지 외부 스크립트는 넣지 않는다.
