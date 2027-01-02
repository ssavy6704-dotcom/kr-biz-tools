#!/usr/bin/env python3
"""kr-biz-tools 배포본 정적 검증.

계산기·가이드·법적 고지 페이지를 하나의 사이트로 보고 검사한다.
 - 구조·메타: title/description/canonical/og:url·robots
 - 내부 링크: 페이지 안의 "/..." 링크와 해시 링크가 실제 파일·앵커로 존재하는지
 - 공통 내비게이션: 모든 페이지가 같은 메뉴(홈·가이드·소개·개인정보처리방침·이용약관 포함)와 현재 페이지 표시를 갖는지
 - 오프라인성: 외부 스크립트·스타일·이미지 없음
 - 공개 안전성: 개인정보·소속기관·계좌 정보가 페이지에 없는지
 - 필수 고지 페이지(privacy/terms/about) 내용과 가이드 2편 분량
 - robots.txt·sitemap.xml 정합성, 404·조선 타짜 페이지 메뉴
 - 계산기 코어 로직(quickjs 있으면 실행, 없으면 건너뜀)

Usage: python3 tests/site_test.py
"""
import os
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGIN = "https://kr-biz-tools.pages.dev"

# Cloudflare Pages 가 *.html 요청을 확장자 없는 주소로 308 리다이렉트하므로,
# canonical·og:url·sitemap·내부 링크는 모두 최종 200 주소(확장자 없음)를 쓴다.
PAGES = {
    "/": "index.html",
    "/solar/": "solar/index.html",
    "/policy-fund/": "policy-fund/index.html",
    "/jeonse-2027/": "jeonse-2027/index.html",
    "/guides/": "guides/index.html",
    "/guides/solar-bidding-guide": "guides/solar-bidding-guide.html",
    "/guides/policy-fund-guide": "guides/policy-fund-guide.html",
    "/guides/policy-fund-2027-checklist": "guides/policy-fund-2027-checklist.html",
    "/guides/solar-2026-2nd-scenarios": "guides/solar-2026-2nd-scenarios.html",
    "/about": "about.html",
    "/privacy": "privacy.html",
    "/terms": "terms.html",
}

# 페이지별 상단 메뉴에서 aria-current="page"가 붙어야 하는 링크
CURRENT = {
    "/": "/",
    "/solar/": "/solar/",
    "/policy-fund/": "/policy-fund/",
    "/jeonse-2027/": "/jeonse-2027/",
    "/guides/": "/guides/",
    "/guides/solar-bidding-guide": "/guides/",
    "/guides/policy-fund-guide": "/guides/",
    "/guides/policy-fund-2027-checklist": "/guides/",
    "/guides/solar-2026-2nd-scenarios": "/guides/",
    "/about": "/about",
    "/privacy": "/privacy",
    "/terms": "/terms",
}

REQUIRED_NAV = ["/", "/solar/", "/policy-fund/", "/jeonse-2027/", "/guides/", "/about", "/privacy", "/terms"]

fails = []
checks = 0


def ok(cond, label, detail=""):
    global checks
    checks += 1
    if cond:
        print(f"  PASS  {label}")
    else:
        print(f"  FAIL  {label}   {detail}")
        fails.append(label)


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def meta(html, attr, name):
    m = re.search(r'<meta\s+%s="%s"\s+content="([^"]*)"' % (attr, re.escape(name)), html)
    return m.group(1) if m else None


def link_href(html, rel):
    m = re.search(r'<link\b[^>]*rel="%s"[^>]*href="([^"]+)"' % re.escape(rel), html)
    if not m:
        m = re.search(r'<link\b[^>]*href="([^"]+)"[^>]*rel="%s"' % re.escape(rel), html)
    return m.group(1) if m else None


def visible_text(html):
    body = html.split("<body", 1)[1] if "<body" in html else html
    body = re.sub(r"<(script|style)\b.*?</\1>", " ", body, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", body)
    import html as H
    text = H.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


VOID = {"meta", "input", "br", "hr", "img", "link", "source", "col", "area", "base", "embed", "wbr"}


class Balance(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []
        self.ids = []

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k == "id" and v:
                self.ids.append(v)
        if tag not in VOID:
            self.stack.append((tag, self.getpos()))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.errors.append(f"여분 닫힘 </{tag}> @{self.getpos()}")
            return
        if self.stack[-1][0] != tag:
            self.errors.append(f"불일치 <{self.stack[-1][0]}> vs </{tag}> @{self.getpos()}")
            for i in range(len(self.stack) - 1, -1, -1):
                if self.stack[i][0] == tag:
                    del self.stack[i:]
                    break
        else:
            self.stack.pop()


def resolve_target(h):
    target = urlsplit(h).path
    rel = PAGES.get(target)
    if rel is None:
        rel = target.lstrip("/")
        if rel.endswith("/"):
            rel += "index.html"
        elif not rel.endswith(".html") and os.path.exists(os.path.join(ROOT, rel + ".html")):
            rel += ".html"          # Cloudflare Pages pretty URL
        elif not rel.endswith(".html"):
            rel += "/index.html"
    return rel


HTMLS = {}
BAL = {}

print("== A. 페이지 구조·메타 ==")
for path, rel in PAGES.items():
    full = os.path.join(ROOT, rel)
    if not os.path.exists(full):
        ok(False, f"{path} 파일 존재", rel)
        continue
    html = read(rel)
    HTMLS[path] = html
    ok(True, f"{path} 파일 존재 ({rel})")
    ok(html.lstrip().startswith("<!DOCTYPE html>"), f"{path} DOCTYPE")
    ok('<html lang="ko">' in html, f"{path} lang=ko")
    ok('charset="utf-8"' in html, f"{path} charset")
    ok('name="viewport"' in html, f"{path} viewport")

    title = re.search(r"<title>(.*?)</title>", html, re.S)
    t = title.group(1).strip() if title else ""
    ok(15 <= len(t) <= 80, f"{path} title 길이({len(t)})", t)

    desc = meta(html, "name", "description") or ""
    ok(60 <= len(desc) <= 220, f"{path} description 길이({len(desc)})", desc[:80])

    can = link_href(html, "canonical")
    ok(can == ORIGIN + path, f"{path} canonical", can)
    ok(meta(html, "property", "og:url") == ORIGIN + path, f"{path} og:url", meta(html, "property", "og:url"))
    ok(meta(html, "property", "og:site_name") == "kr-biz-tools", f"{path} og:site_name")
    ok((meta(html, "name", "robots") or "").startswith("index"), f"{path} robots index")
    ok(meta(html, "name", "twitter:card") == "summary", f"{path} twitter:card")

    b = Balance()
    b.feed(html)
    BAL[path] = b
    ok(not b.errors and not b.stack, f"{path} 태그 짝", (b.errors[:3], b.stack[:3]))
    dups = {i for i in b.ids if b.ids.count(i) > 1}
    ok(not dups, f"{path} id 중복 없음", dups)

print("\n== B. 내부 링크 (전 페이지 전수) ==")
all_html = list(PAGES.items()) + [("/404.html", "404.html"), ("/joseon-tazza/", "joseon-tazza/index.html")]
for path, rel in all_html:
    html = HTMLS.get(path) or read(rel)
    hrefs = re.findall(r'<a\b[^>]*href="([^"]+)"', html)
    internal = [h for h in hrefs if h.startswith("/") and not h.startswith("//")]
    broken = []
    for h in sorted(set(internal)):
        target = resolve_target(h)
        if not os.path.exists(os.path.join(ROOT, target)):
            broken.append(h)
    ok(not broken, f"{path} 내부 링크 {len(set(internal))}개 해석", broken)
    ok(len(set(internal)) >= 2, f"{path} 내부 링크 2개 이상", sorted(set(internal)))

    # 같은 페이지 안 해시 링크
    hashes = [h for h in hrefs if h.startswith("#") and len(h) > 1]
    ids = set(BAL[path].ids) if path in BAL else set(re.findall(r'\bid="([^"]+)"', html))
    missing = [h for h in sorted(set(hashes)) if h[1:] not in ids]
    ok(not missing, f"{path} 해시 링크 {len(set(hashes))}개 대상 존재", missing)

print("\n== C. 공통 내비게이션·푸터 ==")
FOOT_REQUIRED = ["/", "/guides/", "/about", "/privacy", "/terms"]
for path, rel in all_html:
    html = HTMLS.get(path) or read(rel)
    nav = re.search(r'<nav class="sitenav".*?</nav>', html, re.S)
    ok(nav is not None, f"{path} sitenav 존재")
    if not nav:
        continue
    nav = nav.group(0)
    for href in REQUIRED_NAV:
        ok(f'href="{href}"' in nav, f"{path} nav {href} 링크")
    footer = re.search(r"<footer\b.*?</footer>", html, re.S)
    ok(footer is not None, f"{path} footer 존재")
    if footer:
        ft = footer.group(0)
        for href in FOOT_REQUIRED:
            ok(f'href="{href}"' in ft, f"{path} footer {href} 링크")

for path, html in HTMLS.items():
    nav = re.search(r'<nav class="sitenav".*?</nav>', html, re.S)
    if not nav:
        continue
    current = re.findall(r'<a href="([^"]+)" aria-current="page"', nav.group(0))
    ok(current == [CURRENT[path]], f"{path} nav 현재 표시", current)

print("\n== D. 오프라인성(외부 리소스 없음) ==")
for path, rel in all_html:
    html = HTMLS.get(path) or read(rel)
    refs = re.findall(r'<(?:script|link|img|iframe|source)\b[^>]*?(?:src|href)="([^"]+)"', html)
    external = [u for u in refs if u.startswith("http") or u.startswith("//")]
    external = [u for u in external if not u.startswith(ORIGIN)]  # 자기 canonical·og만 허용
    ok(not external, f"{path} 외부 리소스 없음", external)
    # 본문에 외부 스크립트(애드센스 등) 없음 — 승인 후 별도 삽입
    ok("<script src=" not in html and "googlesyndication" not in html, f"{path} 외부 스크립트 없음")

print("\n== E. 공개 안전성(개인정보·소속) ==")
PRIVATE = ["김대진", "전북은행", "ssavy6704", "jbbank", "hwangyeongju", "010-5385", "5385-3321",
           "kakao", "naver.com", "gmail.com", "임실", "따보기"]
for path, rel in all_html:
    html = HTMLS.get(path) or read(rel)
    hits = [p for p in PRIVATE if p in html]
    ok(not hits, f"{path} 개인·소속 정보 없음", hits)
    ok(not re.search(r"\d{3}-\d{2}-\d{5}", html), f"{path} 주민번호 형태 없음")
    ok(not re.search(r"\d{2,6}-\d{2,6}-\d{4,8}", html), f"{path} 계좌번호 형태 없음")
    ok(not re.search(r"01[016789][-\s]?\d{3,4}[-\s]?\d{4}", html), f"{path} 휴대전화 번호 없음")

print("\n== E-2. 연락처 플레이스홀더 ==")
for path in ["/privacy", "/terms", "/about"]:
    html = HTMLS.get(path, "")
    ok("contact@example.com" in html, f"{path} 문의처 플레이스홀더")
    mails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", html))
    ok(mails == {"contact@example.com"}, f"{path} 이메일은 플레이스홀더만", mails)

print("\n== E-3. 필수 고지 페이지 내용 ==")
pv = HTMLS.get("/privacy", "")
for needle, label in [
    ("시행일 2026년 12월 19일", "시행일"),
    ("브라우저", "브라우저 내 계산 고지"),
    ("서버로 전송되지 않", "서버 미전송 고지"),
    ("Google AdSense", "AdSense 고지"),
    ("쿠키", "쿠키 고지"),
    ("adssettings.google.com", "맞춤형 광고 해제(Google 광고 설정)"),
    ("Cloudflare", "Cloudflare 접속 로그"),
    ("Google Analytics", "Google Analytics 언급"),
    ("contact@example.com", "문의처"),
]:
    ok(needle in pv, f"privacy: {label}")
tm = HTMLS.get("/terms", "")
for needle, label in [
    ("시행일 2026년 12월 19일", "시행일"),
    ("무료", "무료 정보 제공"),
    ("자문", "자문 아님 고지"),
    ("면책", "면책 조항"),
    ("저작권", "저작권"),
    ("약관의 변경", "약관 변경 고지"),
    ("contact@example.com", "문의처"),
]:
    ok(needle in tm, f"terms: {label}")
ab = HTMLS.get("/about", "")
for needle, label in [
    ("소상공인", "소상공인 대상 소개"),
    ("태양광", "태양광 도구 소개"),
    ("운영 원칙", "운영 원칙"),
    ("입력값은 저장하지 않습니다", "입력값 미저장 원칙"),
    ("출처", "출처 기반 원칙"),
    ("정기적으로 갱신", "정기 갱신 원칙"),
    ("contact@example.com", "문의처"),
    ("/solar/", "solar 도구 링크"),
    ("/policy-fund/", "policy-fund 도구 링크"),
]:
    ok(needle in ab, f"about: {label}")

print("\n== E-4. 가이드 4편 ==")
GUIDES = [
    ("/guides/solar-bidding-guide", "/solar/", 1200, 2600),
    ("/guides/policy-fund-guide", "/policy-fund/", 1200, 2600),
    ("/guides/policy-fund-2027-checklist", "/policy-fund/", 1500, 5000),
    ("/guides/solar-2026-2nd-scenarios", "/solar/", 1500, 5000),
]
for path, link, lo, hi in GUIDES:
    g = HTMLS.get(path, "")
    art = re.search(r"<article\b.*?</article>", g, re.S)
    txt = visible_text(art.group(0) if art else g)
    compact = re.sub(r"\s+", "", txt)
    ok(lo <= len(compact) <= hi, f"{path} 본문 분량({len(compact)}자)", len(compact))
    ok(f'href="{link}"' in g, f"{path} 도구 링크 {link}")
    ok("<table" in g and "<caption" in g, f"{path} 표·표제 포함")
    ok(g.count('class="callout"') >= 1, f"{path} 핵심 요약 포함")
    ok(len(re.findall(r'<details>', g)) >= 3, f"{path} FAQ 3개 이상")
    ok('type="application/ld+json"' in g, f"{path} FAQPage JSON-LD")
    ok((meta(g, "name", "robots") or "").startswith("index"), f"{path} 색인 허용")

gi = HTMLS.get("/guides/", "")
ok(all(p in gi for p, _, _, _ in GUIDES), "가이드 허브 4편 링크")

print("\n== E-5. 추가 가이드 핵심 수치·요건 ==")
pc = HTMLS.get("/guides/policy-fund-2027-checklist", "")
for needle, label in [
    ("2027-01-04(월) 10:00", "소진공 접수 개시 1/4 10:00"),
    ("90일", "확인서 유효기간 90일"),
    ("제3자", "제3자 부당개입"),
    ("대출금 회수", "대출금 회수 제재"),
    ("제2026-686호", "중진공 공고번호"),
    ("1/4~5", "중진공 서울·지방 일정"),
    ("1/6~7", "중진공 경기·인천 일정"),
    ("성장성·잠재력 평가", "성장성·잠재력 평가 신설"),
    ("Kofind", "Kofind 자동제출"),
    ("1년", "허위 작성 1년 제한"),
    ("3년", "제3자 부당개입 3년 제한"),
    ("대출 중개·자문이 아닙니다", "면책 문구"),
]:
    ok(needle in pc, f"정책자금 체크리스트: {label}")
chk = re.search(r"실수 방지 체크리스트 10항목.*?</ol>", pc, re.S)
ok(chk is not None and chk.group(0).count("<li>") == 10, "정책자금 체크리스트 10항목",
   chk.group(0).count("<li>") if chk else 0)
ok(pc.count("<details>") == 5, "정책자금 체크리스트 FAQ 5개", pc.count("<details>"))
ok('href="/guides/policy-fund-guide"' in pc and 'href="/guides/solar-2026-2nd-scenarios"' in pc,
   "정책자금 체크리스트 상호 링크")

sc = HTMLS.get("/guides/solar-2026-2nd-scenarios", "")
for needle, label in [
    ("2027-01-15(금) 18:00", "마감 1/15 18:00"),
    ("제2026-40호", "공고번호 제2026-40호"),
    ("1.1:1", "경쟁률 1.1:1"),
    ("21종 → 5종", "제출서류 21종→5종"),
    ("입찰가격 100점", "기존 설비 입찰가격 100점"),
    ("20년 − 기존 운영기간", "계약기간 20년−기존 운영기간"),
    ("146.915", "상한가 2021~2026"),
    ("155.219", "상한가 2020"),
    ("162.504", "상한가 2019"),
    ("167.931", "상한가 2018"),
    ("172.197", "상한가 2017 이전"),
    ("140.63", "SMP 140.63"),
    ("63,166", "REC 63,166"),
    ("203.8", "현물 환산 203.8"),
    ("55,840", "REC 12/31 55,840"),
    ("198.7", "최신 환산 198.7"),
    ("2029-12-31", "현물시장 종료"),
    ("2027-01-01", "제도 시행일"),
    ("20kW", "20kW 이상 원격 출력제어"),
    ("신규 이용신청", "신규 이용신청분 한정"),
    ("호남권", "주변압기 상향분 예외"),
    ("투자 자문이 아닙니다", "면책 문구"),
]:
    ok(needle in sc, f"태양광 시나리오: {label}")
ok(sc.count("<details>") == 5, "태양광 시나리오 FAQ 5개", sc.count("<details>"))
ok(sc.count("<table") == 5, "태양광 시나리오 비교표 5개", sc.count("<table"))
ok('href="/guides/solar-bidding-guide"' in sc and 'href="/guides/policy-fund-2027-checklist"' in sc,
   "태양광 시나리오 상호 링크")

print("\n== F. 계산기 구성 ==")
pf = HTMLS.get("/policy-fund/", "")
ok(pf.count('<script id="pfs-core">') == 1, "정책자금 코어 스크립트 1개")
ok(pf.count('<script id="pfs-ui">') == 1, "정책자금 UI 스크립트 1개")
ok(len(re.findall(r'<section class="tabpanel', pf)) == 4, "정책자금 탭 패널 4개(2027 판별기 포함)")
for eid in ["f-years", "f-industry", "c-principal", "c-rate", "checkResult", "calcResult"]:
    ok(f'id="{eid}"' in pf, f"정책자금 #{eid}")
ok("100% 공개 공고 기준 참고용" in pf, "정책자금 면책 문구")
ok("2026-11-15" in pf, "정책자금 기준일")

print("\n== F-2. 2027 중진공 vs 소진공 이차보전 판별기 ==")
for needle, label in [
    ("2027 중진공 vs 소진공 이차보전 실전 판별기", "판별기 제목"),
    ("중소벤처기업부 공고 제2026-686호", "중기부 공고 제2026-686호"),
    ("5조 2,506억 원", "중진공 총 5조 2,506억 원"),
    ("직접융자 4조 2,506억 원", "직접융자 4조 2,506억 원"),
    ("이차보전 1조 원", "이차보전 1조 원"),
    ("1조 6,898억 원", "창업기업지원자금 1조 6,898억 원"),
    ("2조 4,898억 원", "성장기업지원자금 2조 4,898억 원"),
    ("6,900억 원", "재도약지원자금 6,900억 원"),
    ("3,810억 원", "긴급경영안정·공급망지원자금 3,810억 원"),
    ("60억 원 이내", "기업당 60억 원 한도"),
    ("4조 5,500억 원", "소진공 2027 4조 5,500억 원"),
    ("중소벤처기업부 공고 제2026-705호", "중기부 공고 제2026-705호"),
    ("12조 1,000억 원", "지역신보 신규 보증 12조 1,000억 원"),
    ("16조 6,500억 원", "소진공+지역신보 16조 6,500억 원"),
    ("이차보전 2조 원", "소상공인 이차보전 2조 원"),
    ("2027-01-04", "서울·지방·소진공 대리대출 접수 개시 1/4"),
    ("2027-01-05", "서울·지방 접수 1/5"),
    ("2027-01-06", "경기·인천 접수 개시 1/6"),
    ("2027-01-07", "경기·인천 접수 1/7"),
    ("2027-01-11", "소진공 직접대출 접수 1/11"),
    ("2027-01-26", "성장촉진자금 접수 1/26"),
    ("2026-12-31", "2027 판별기 기준일"),
    ("2027년 공고 확정", "소진공 공고 확정 표시"),
    ("신용취약소상공인자금", "신용취약소상공인자금 표"),
    ("신용관리교육", "신용취약 사전 교육 요건"),
    ("연 4.5% 고정", "대환대출 연 4.5% 고정"),
    ("소상공인지식배움터", "소상공인지식배움터 안내"),
    ("10명 미만", "소상공인 10명 미만 기준 안내"),
    ("5명 미만", "소상공인 5명 미만 기준 안내"),
    ("은행 여신심사", "은행 여신심사 체크"),
    ("보증 필요성", "보증 필요성 체크"),
    ("2027 자금 유형 비교표", "자금 유형 비교표"),
    ("1811-3655", "중진공 전담콜센터"),
    ("www.kosmes.or.kr", "중진공 신청 사이트"),
    ("최종 자격·한도·금리·접수일은 각 기관 공고 원문 기준이며, 승인 여부를 보장하지 않습니다", "운영·출처 고지"),
]:
    ok(needle in pf, f"2027: {label}")
ok(pf.count('<details class="faq"') == 5, "2027 FAQ 5문항", pf.count('<details class="faq"'))
ok('id="tab-pf2027"' in pf and 'id="pf27Form"' in pf and 'id="p27Result"' in pf, "2027 판별기 탭·폼·결과 영역")
for eid in ["p27-employees", "p27-industry", "p27-region", "p27-bank", "p27-guarantee"]:
    ok(f'id="{eid}"' in pf, f"2027 #{eid}")

import json as _json
lds = re.findall(r'<script type="application/ld\+json">(.*?)</script>', pf, re.S)
parsed_ld = []
ldok = True
for blk in lds:
    try:
        parsed_ld.append(_json.loads(blk))
    except ValueError:
        ldok = False
ok(ldok and len(parsed_ld) == 2, "정책자금 JSON-LD 파싱(2블록)", len(lds))
ok(any(x.get("@type") == "FAQPage" for x in parsed_ld), "정책자금 FAQPage JSON-LD")
faq_ld = [x for x in parsed_ld if x.get("@type") == "FAQPage"]
ok(faq_ld and len(faq_ld[0].get("mainEntity", [])) == 5, "FAQPage Question 5개")
ok(any(x.get("@type") == "WebApplication" for x in parsed_ld), "정책자금 WebApplication JSON-LD 유지")

so = HTMLS.get("/solar/", "")
ok(so.count("<h1") == 1, "태양광 h1 1개", so.count("<h1"))
ok(so.count("<main") == 1, "태양광 main 1개", so.count("<main"))
for eid in ["cap", "hours", "smp", "rec"]:
    ok(f'id="{eid}"' in so, f"태양광 #{eid}")
ok("현물시장" in so and "전환입찰" in so, "태양광 핵심 문구")

hub = HTMLS.get("/", "")
ok('href="/solar/"' in hub and 'href="/policy-fund/"' in hub and 'href="/jeonse-2027/"' in hub, "허브 계산기 링크 3개")

print("\n== F-3. 2027 전세대출 규제 자가체크 ==")
js = HTMLS.get("/jeonse-2027/", "")
for needle, label in [
    ("2027 전세대출", "제목"),
    ("2027-01-01", "시행일 2027-01-01"),
    ("2026-08-13", "금융위 종합대책 발표일"),
    ("비거주 1주택자", "비거주 1주택자 제한"),
    ("직계존비속", "직계존비속 제외"),
    ("70%", "1주택자 보증비율 70%"),
    ("80%", "1주택자 보증비율 80%" ),
    ("소득상승률", "DSR 소득상승률"),
    ("최근 2개년 평균", "소득상승률 20% 초과 2개년 평균"),
    ("최근 3개년 평균", "소득상승률 30% 초과 3개년 평균"),
    ("법률·금융 자문이 아닙니다", "YMYL 면책 문구"),
    ("최종 심사 결과", "최종 심사 기준 안내"),
    ("여신심사위원회", "여신심사위원회 예외 사유"),
    ("전세보증금 3억 원", "보증금 3억 원 예시"),
    ("2억 1,000만 원", "3억 원 × 70% = 2억 1,000만 원 예시"),
    ("5,500만 원", "DSR 3개년 평균 5,500만 원 예시"),
    ("https://www.korea.kr/multi/visualNewsView.do?newsId=148970085", "정책브리핑 카드뉴스 링크"),
    ("https://www.fsc.go.kr/no010101/87517", "금융위 보도자료 링크"),
    ("https://fsc.go.kr/no040101?cnId=3387", "금융위 카드뉴스 링크"),
]:
    ok(needle in js, f"전세대출: {label}")
for eid in ["j-house", "j-own-type", "j-own-region", "j-rent", "j-rentee", "j-lived", "j-rent-region", "j-exception", "j-deposit", "j-income1", "j-income2", "j-income3", "jResult"]:
    ok(f'id="{eid}"' in js, f"전세대출 #{eid}")
ok(js.count('<details class="faq"') == 6, "전세대출 FAQ 6문항", js.count('<details class="faq"'))
ljs = re.findall(r'<script type="application/ld\+json">(.*?)</script>', js, re.S)
jlp = []
for blk in ljs:
    try:
        jlp.append(_json.loads(blk))
    except ValueError:
        pass
ok(len(jlp) == 2, "전세대출 JSON-LD 2블록", len(jlp))
ok(any(x.get("@type") == "WebApplication" for x in jlp), "전세대출 WebApplication JSON-LD")
jf = [x for x in jlp if x.get("@type") == "FAQPage"]
ok(jf and len(jf[0].get("mainEntity", [])) == 6, "전세대출 FAQPage Question 6개")
ok("window.__JEONSE__" in js and "evalDsr" in js, "전세대출 자가체크 스크립트")
hub_g = HTMLS.get("/guides/solar-bidding-guide", "") + HTMLS.get("/guides/policy-fund-guide", "")
ok(all(h in hub for h in ["/guides/solar-bidding-guide", "/guides/policy-fund-guide",
                          "/guides/policy-fund-2027-checklist", "/guides/solar-2026-2nd-scenarios"]),
   "허브 가이드 링크 4개")
ok('href="/guides/policy-fund-2027-checklist"' in pf and 'href="/guides/solar-2026-2nd-scenarios"' in so,
   "도구 페이지 하단 추가 가이드 링크")
ok('href="/guides/policy-fund-2027-checklist"' in hub_g and 'href="/guides/solar-2026-2nd-scenarios"' in hub_g,
   "기존 가이드 2편 추가 가이드 링크")

print("\n== G. robots.txt · sitemap.xml ==")
robots = read("robots.txt")
ok("Sitemap:" in robots and ORIGIN + "/sitemap.xml" in robots, "robots.txt sitemap 안내")
ok("Disallow:" not in robots, "robots.txt 차단 없음")
ok("Mediapartners-Google" in robots, "robots.txt Mediapartners-Google 허용")
sm = read("sitemap.xml")
locs = re.findall(r"<loc>([^<]+)</loc>", sm)
expected = [ORIGIN + p for p in PAGES] + [ORIGIN + "/joseon-tazza/"]
ok(sorted(locs) == sorted(expected), f"sitemap URL {len(expected)}개 일치", (sorted(set(locs) ^ set(expected))))
ok(ORIGIN + "/404.html" not in sm and ORIGIN + "/404" not in sm, "sitemap에 404 없음")
ok(".html</loc>" not in sm, "sitemap은 확장자 없는 최종 URL만")
for u in locs:
    p = u[len(ORIGIN):]
    rel = PAGES.get(p) or ("joseon-tazza/index.html" if p == "/joseon-tazza/" else None)
    ok(rel is not None and os.path.exists(os.path.join(ROOT, rel)), f"sitemap 대상 파일 존재 {p}")

print("\n== G-2. 404 페이지 ==")
nf = read("404.html")
ok((meta(nf, "name", "robots") or "").startswith("noindex"), "404 noindex", meta(nf, "name", "robots"))
ok('class="sitenav"' in nf, "404 공통 메뉴")
for href in REQUIRED_NAV:
    ok(f'href="{href}"' in nf, f"404 링크 {href}")

print("\n== G-3. 조선 타짜 페이지 ==")
tz = read("joseon-tazza/index.html")
ok(link_href(tz, "canonical") == ORIGIN + "/joseon-tazza/", "타짜 canonical", link_href(tz, "canonical"))
ok('class="sitenav"' in tz and 'class="sitefoot"' in tz, "타짜 공통 메뉴·푸터")
for href in REQUIRED_NAV:
    ok(f'href="{href}"' in tz, f"타짜 링크 {href}")
b = Balance()
b.feed(tz)
ok(not b.errors and not b.stack, "타짜 태그 짝", (b.errors[:3], b.stack[:3]))

print("\n== H. 정책자금 코어 계산(quickjs) ==")
try:
    import quickjs
    core = re.search(r'<script id="pfs-core">(.*?)</script>', pf, re.S).group(1)
    ctx = quickjs.Context()
    ctx.eval(core)
    ok(ctx.eval("typeof PFS.evaluate") == "function", "PFS 코어 로드")
    ok(ctx.eval("PFS.FUNDS.length") == 18, "자금 데이터 18건")
    ok(ctx.eval("PFS.GUARANTEES.length") == 2, "보증기관 2건")
    ctx.eval("var __r = PFS.amortize({principal:70000000,annualRate:4.72,graceMonths:24,totalMonths:60,method:'equal'});")
    ok(ctx.eval("__r.rows.length") == 60, "원리금균등 60회차")
    ok(ctx.eval("__r.rows[59].balance") == 0, "최종 잔액 0")
    ok(abs(ctx.eval("__r.totalPrincipal") - 70_000_000) <= 2, "원금 합계 = 대출금액")
    ok(ctx.eval("typeof PFS.judgePF27") == "function", "2027 판별 함수 로드")
    ok(ctx.eval("PFS.PF27.kosmes.totalEok") == 52506, "2027 중진공 5조 2,506억")
    ok(ctx.eval("PFS.PF27.semas.totalEok") == 45500, "2027 소진공 4조 5,500억")
    ok(ctx.eval("PFS.PF27.semas.totalNewEok") == 166500, "소진공+지역신보 16조 6,500억")
    ok(ctx.eval("PFS.PF27.semas.interestEok") == 20000, "소상공인 이차보전 2조 원")
    ok(ctx.eval("PFS.PF27.semas.schedule.direct") == "2027-01-11" and ctx.eval("PFS.PF27.semas.schedule.growth") == "2027-01-26", "소진공 직접 1/11·성장촉진 1/26")
    ok(ctx.eval("PFS.PF27.asOf") == "2026-12-31", "PF27 기준일 2026-12-31")
    ok("2027-01-04" in ctx.eval("PFS.judgePF27({employees:2,industry:'기타',region:'서울',bank:'가능',guarantee:'없음'}).schedule.dates"), "서울 1/4 접수 일정")
    ok("2027-01-06" in ctx.eval("PFS.judgePF27({employees:2,industry:'기타',region:'경기인천',bank:'가능',guarantee:'없음'}).schedule.dates"), "경기·인천 1/6 접수 일정")
    ok(ctx.eval("PFS.judgePF27({employees:2,industry:'기타',region:'서울',bank:'어려움',guarantee:'모름'}).routes[0].title") .find("직접대출") >= 0, "은행 심사 어려움 → 직접대출 1순위")
    ok(ctx.eval("PFS.judgePF27({employees:6,industry:'기타',region:'서울',bank:'가능',guarantee:'없음'}).isSmall") is False, "소상공인 기준 초과 판별")
except ImportError:
    print("  SKIP  quickjs 없음 — 코어 실행 검사 건너뜀")

print("\n" + "=" * 60)
if fails:
    print(f"실패 {len(fails)}건 / 검사 {checks}건")
    for f in fails:
        print("  -", f)
    sys.exit(1)
print(f"전체 통과: 검사 {checks}건")
