#!/usr/bin/env python3
"""kr-biz-tools 배포본 정적 검증.

세 페이지(/, /solar/, /policy-fund/)를 하나의 사이트로 보고 검사한다.
 - 구조·메타: title/description/canonical/og:url·robots
 - 내부 링크: 페이지 안의 "/..." 링크가 실제 파일로 존재하는지
 - 공통 내비게이션: 세 페이지 모두 같은 메뉴와 현재 페이지 표시를 갖는지
 - 오프라인성: 외부 스크립트·스타일·이미지 없음
 - 공개 안전성: 개인정보·소속기관·계좌 정보가 페이지에 없는지
 - robots.txt·sitemap.xml 정합성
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

PAGES = {
    "/": "index.html",
    "/solar/": "solar/index.html",
    "/policy-fund/": "policy-fund/index.html",
}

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


VOID = {"meta", "input", "br", "hr", "img", "link", "source", "col", "area", "base", "embed", "wbr"}


class Balance(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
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


HTMLS = {}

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
    ok(60 <= len(desc) <= 200, f"{path} description 길이({len(desc)})", desc[:80])

    can = link_href(html, "canonical")
    ok(can == ORIGIN + path, f"{path} canonical", can)
    ok(meta(html, "property", "og:url") == ORIGIN + path, f"{path} og:url", meta(html, "property", "og:url"))
    ok(meta(html, "property", "og:site_name") == "kr-biz-tools", f"{path} og:site_name")
    ok((meta(html, "name", "robots") or "").startswith("index"), f"{path} robots index")
    ok(meta(html, "name", "twitter:card") == "summary", f"{path} twitter:card")

    b = Balance()
    b.feed(html)
    ok(not b.errors and not b.stack, f"{path} 태그 짝", (b.errors[:3], b.stack[:3]))

print("\n== B. 내부 링크 ==")
for path, html in HTMLS.items():
    hrefs = re.findall(r'<a\b[^>]*href="([^"]+)"', html)
    internal = [h for h in hrefs if h.startswith("/") and not h.startswith("//")]
    broken = []
    for h in sorted(set(internal)):
        target = urlsplit(h).path
        rel = PAGES.get(target)
        if rel is None:
            rel = target.lstrip("/")
            if rel.endswith("/"):
                rel += "index.html"
            elif not rel.endswith(".html"):
                rel += "/index.html"
        if not os.path.exists(os.path.join(ROOT, rel)):
            broken.append(h)
    ok(not broken, f"{path} 내부 링크 {len(set(internal))}개 해석", broken)
    ok(len(set(internal)) >= 2, f"{path} 내부 링크 2개 이상", sorted(set(internal)))

print("\n== C. 공통 내비게이션 ==")
for path, html in HTMLS.items():
    nav = re.search(r'<nav class="sitenav".*?</nav>', html, re.S)
    ok(nav is not None, f"{path} sitenav 존재")
    if not nav:
        continue
    nav = nav.group(0)
    ok('href="/solar/"' in nav, f"{path} nav 태양광 링크")
    ok('href="/policy-fund/"' in nav, f"{path} nav 정책자금 링크")
    ok('href="/"' in nav, f"{path} nav 홈 링크")
    current = re.findall(r'<a href="([^"]+)" aria-current="page"', nav)
    if path == "/":
        ok(not current, f"{path} nav 현재 표시 없음(허브)", current)
    else:
        ok(current == [path], f"{path} nav 현재 표시", current)

print("\n== D. 오프라인성(외부 리소스 없음) ==")
for path, html in HTMLS.items():
    refs = re.findall(r'<(?:script|link|img|iframe|source)\b[^>]*?(?:src|href)="([^"]+)"', html)
    external = [u for u in refs if u.startswith("http") or u.startswith("//")]
    external = [u for u in external if u != ORIGIN + path]  # 자기 canonical만 허용
    ok(not external, f"{path} 외부 리소스 없음", external)

print("\n== E. 공개 안전성(개인정보·소속) ==")
PRIVATE = ["김대진", "전북은행", "ssavy6704", "jbbank", "hwangyeongju", "010-5385", "5385-3321",
           "kakao", "naver.com", "gmail.com"]
for path, html in HTMLS.items():
    hits = [p for p in PRIVATE if p in html]
    ok(not hits, f"{path} 개인·소속 정보 없음", hits)
    # 계좌·주민번호 형태
    ok(not re.search(r"\d{3}-\d{2}-\d{5}", html), f"{path} 주민번호 형태 없음")
    ok(not re.search(r"\d{2,6}-\d{2,6}-\d{4,8}", html), f"{path} 계좌번호 형태 없음")

print("\n== F. 계산기 구성 ==")
pf = HTMLS.get("/policy-fund/", "")
ok(pf.count('<script id="pfs-core">') == 1, "정책자금 코어 스크립트 1개")
ok(pf.count('<script id="pfs-ui">') == 1, "정책자금 UI 스크립트 1개")
ok(len(re.findall(r'<section class="tabpanel', pf)) == 3, "정책자금 탭 패널 3개")
for eid in ["f-years", "f-industry", "c-principal", "c-rate", "checkResult", "calcResult"]:
    ok(f'id="{eid}"' in pf, f"정책자금 #{eid}")
ok("100% 공개 공고 기준 참고용" in pf, "정책자금 면책 문구")
ok("2026-11-15" in pf, "정책자금 기준일")
ids = re.findall(r'\bid="([^"]+)"', pf)
dups = {i for i in ids if ids.count(i) > 1}
ok(not dups, "정책자금 id 중복 없음", dups)

so = HTMLS.get("/solar/", "")
ok(so.count("<h1") == 1, "태양광 h1 1개", so.count("<h1"))
ok(so.count("<main") == 1, "태양광 main 1개")
for eid in ["cap", "hours", "smp", "rec"]:
    ok(f'id="{eid}"' in so, f"태양광 #{eid}")
ok("현물시장" in so and "전환입찰" in so, "태양광 핵심 문구")

print("\n== G. robots.txt · sitemap.xml ==")
robots = read("robots.txt")
ok("Sitemap:" in robots and ORIGIN + "/sitemap.xml" in robots, "robots.txt sitemap 안내")
ok("Disallow:" not in robots, "robots.txt 차단 없음")
sm = read("sitemap.xml")
locs = re.findall(r"<loc>([^<]+)</loc>", sm)
ok(sorted(locs) == sorted(ORIGIN + p for p in PAGES), "sitemap URL 3개 일치", locs)
ok(ORIGIN + "/404.html" not in sm and ORIGIN + "/404" not in sm, "sitemap에 404 없음")

print("\n== G-2. 404 페이지 ==")
nf_path = os.path.join(ROOT, "404.html")
if not os.path.exists(nf_path):
    ok(False, "404.html 존재")
else:
    nf = read("404.html")
    ok(True, "404.html 존재")
    ok((meta(nf, "name", "robots") or "").startswith("noindex"), "404 noindex", meta(nf, "name", "robots"))
    ok('class="sitenav"' in nf, "404 공통 메뉴")
    ok('href="/"' in nf and 'href="/solar/"' in nf and 'href="/policy-fund/"' in nf, "404 복귀 링크 3개")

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
except ImportError:
    print("  SKIP  quickjs 없음 — 코어 실행 검사 건너뜀")

print("\n" + "=" * 60)
if fails:
    print(f"실패 {len(fails)}건 / 검사 {checks}건")
    for f in fails:
        print("  -", f)
    sys.exit(1)
print(f"전체 통과: 검사 {checks}건")
