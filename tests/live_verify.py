#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
라이브 배포 검증 — https://foreverha13-hub.github.io/baby-benefit-2027/

- HTTP 200 (index.html · styles.css · app.js · .nojekyll)
- Playwright 모바일(390×844) · 데스크톱(1280×800): 4탭 · 계산 · 달력 · 체크리스트 저장 ·
  쿠팡 링크/대가성 문구 · 크로스링크 · 콘솔/페이지 오류 0 · 외부 CDN 요청 0 · 가로 넘침 없음
- 쿠팡 단축 링크 5종 HTTP 200 + lptag=AF6274004
- 스크린샷: live_mobile.png · live_desktop.png

실행:
  LD_LIBRARY_PATH=/workspace/.syslibs/usr/lib/x86_64-linux-gnu:/workspace/.syslibs/lib/x86_64-linux-gnu \
  PYTHONPATH=/workspace/.pylib python3 tests/live_verify.py
"""
import os
import re
import sys
import urllib.request

from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE = "https://foreverha13-hub.github.io/baby-benefit-2027/"
LS_KEY = "baby_benefit_2027_v1"
DISCLOSURE = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
COUPANG = [
    "https://link.coupang.com/a/jNjIpRKLWC",
    "https://link.coupang.com/a/jNk3AB7Grk",
    "https://link.coupang.com/a/jNk6S28NGK",
    "https://link.coupang.com/a/jNk9L0ePRY",
    "https://link.coupang.com/a/jNlbQF3OFM",
]
LATPEED = [
    "https://www.latpeed.com/products/BzIF7",
    "https://www.latpeed.com/products/7Svqd",
    "https://www.latpeed.com/products/Ig5kh",
]
KMONG = [
    "https://kmong.com/gig/996435",
]
APPS = [
    "https://foreverha13-hub.github.io/salary-tax-calc/",
    "https://foreverha13-hub.github.io/business-plan-psst/",
    "https://foreverha13-hub.github.io/seasonal-table/",
    "https://foreverha13-hub.github.io/pokemon-card-price-Public-/",
]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  PASS  " if cond else "  FAIL  ") + name + ("  [OK]" if cond else "  → " + str(detail)[:400]))
    return bool(cond)


def http(url, ua=UA):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.geturl(), r.read()


def txt(page, sel):
    return page.inner_text(sel).strip()


def scroll_to(page, sel, extra=10):
    page.evaluate(
        "(a) => { const el = document.querySelector(a[0]); if (!el) return;"
        "const head = document.querySelector('.site-head'); const off = (head ? head.getBoundingClientRect().height : 0) + a[1];"
        "const y = el.getBoundingClientRect().top + window.pageYOffset - off;"
        "window.scrollTo({top: Math.max(0, y), left: 0, behavior: 'instant'}); }" , [sel, extra])
    page.wait_for_timeout(200)


def hide_toast(page):
    page.evaluate("() => { const t = document.getElementById('toast'); if (t) { t.style.transition = 'none'; t.classList.remove('show'); } }")
    page.wait_for_timeout(200)


def main():
    # 1) 정적 파일 HTTP 200
    for path in ["", "index.html", "styles.css", "app.js", ".nojekyll"]:
        try:
            st, final, body = http(LIVE + path)
            ok = st == 200 and (len(body) > 0 or path == ".nojekyll")
            check("HTTP 200 %s%s" % (LIVE, path), ok, "%s %s" % (st, final))
        except Exception as e:  # noqa
            check("HTTP 200 %s%s" % (LIVE, path), False, e)

    try:
        st, final, body = http(LIVE)
        html = body.decode("utf-8", "ignore")
        check("라이브 index.html 에 계산기 제목 포함", "2027 출산·육아 지원금 계산기" in html, "")
        check("라이브 HTML 에 쿠팡 링크 5종 포함", all(u in html for u in COUPANG), "")
        check("라이브 HTML 에 대가성 문구 포함", DISCLOSURE in html, "")
    except Exception as e:  # noqa
        check("라이브 HTML 확인", False, e)

    # 2) 쿠팡 링크 lptag
    for u in COUPANG:
        ok, info = False, ""
        try:
            st, final, body = http(u, ua="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
            b = body.decode("utf-8", "ignore")
            ok = st == 200 and ("AF6274004" in b or "AF6274004" in final)
            info = "status=%s len=%s" % (st, len(body))
        except Exception as e:  # noqa
            info = str(e)[:200]
        check("쿠팡 링크 HTTP 200 · lptag=AF6274004: %s" % u, ok, info)

    # 3) Playwright 라이브
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # --- 모바일
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, has_touch=True, is_mobile=True)
        try:
            mctx.grant_permissions(["clipboard-read", "clipboard-write"], origin="https://foreverha13-hub.github.io")
        except Exception:
            pass
        page = mctx.new_page()
        bucket = {"console": [], "pageerrors": [], "external": []}
        page.on("console", lambda m: bucket["console"].append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: bucket["pageerrors"].append(str(e)))
        page.on("request", lambda r: bucket["external"].append(r.url)
                if not (r.url.startswith(LIVE) or r.url.startswith("data:") or r.url.startswith("blob:")) else None)
        page.goto(LIVE, wait_until="load")
        page.wait_for_function("() => !!(window.BabyCalc && window.BabyCalc.compute)")
        page.wait_for_timeout(400)

        check("라이브 모바일: 제목", "2027 출산·육아 지원금 계산기" in txt(page, "h1#hero-title"), txt(page, "h1#hero-title"))
        check("라이브 모바일: 기본 결과 1,420만 원", txt(page, "#res-year-total") == "1,420만 원", txt(page, "#res-year-total"))
        check("라이브 모바일: 0~12세 4,840만 원", txt(page, "#res-lifetime-total") == "4,840만 원", txt(page, "#res-lifetime-total"))
        page.select_option("#birth-month", "7")
        page.wait_for_timeout(150)
        check("라이브 모바일: 7월생 → 800만 원", txt(page, "#res-year-total") == "800만 원", txt(page, "#res-year-total"))
        page.select_option("#birth-month", "1")
        page.wait_for_timeout(120)

        page.click("#tabbtn-calendar"); page.wait_for_timeout(200)
        check("라이브 모바일: 달력 12개월", page.locator("#cal-months .cal-month").count() == 12, page.locator("#cal-months .cal-month").count())
        check("라이브 모바일: 달력 타임라인 2027.1.21", "2027.1.21" in txt(page, "#cal-timeline"), "")

        page.click("#tabbtn-checklist"); page.wait_for_timeout(200)
        check("라이브 모바일: 체크리스트 22항목", page.locator("#cl-groups input[data-cl]").count() == 22, page.locator("#cl-groups input[data-cl]").count())
        page.locator('label:has(input[data-cl="b1"])').click(); page.wait_for_timeout(150)
        check("라이브 모바일: 체크 → 1 / 22", "1 / 22" in txt(page, "#cl-progress-text"), txt(page, "#cl-progress-text"))
        st = page.evaluate("(k) => localStorage.getItem(k)", LS_KEY)
        check("라이브 모바일: localStorage 저장", st is not None and "\"b1\":true" in st.replace(" ", ""), st)
        page.click("#cl-reset"); page.wait_for_timeout(120)

        page.click("#tabbtn-guide"); page.wait_for_timeout(200)
        check("라이브 모바일: 대가성 문구", DISCLOSURE in txt(page, "#coupang-disclosure"), "")
        cards = page.locator(".cp-card")
        check("라이브 모바일: 쿠팡 카드 4장 + 추가 링크", cards.count() == 4 and page.locator(".cp-more a").count() == 1, cards.count())
        hrefs = [cards.nth(i).get_attribute("href") for i in range(4)] + [page.get_attribute(".cp-more a", "href")]
        check("라이브 모바일: 쿠팡 링크 5종 일치", hrefs == COUPANG, hrefs)
        all_links = page.evaluate("() => Array.from(document.querySelectorAll('a[href]')).map(a => a.getAttribute('href'))")
        check("라이브 모바일: 무료 웹앱 크로스링크 4종", all(u in all_links for u in APPS), "")
        check("라이브 모바일: FAQ 10종", page.locator(".faq details").count() == 10, page.locator(".faq details").count())
        check("라이브 모바일: 7호 키트 판매 카드(19,000원·Ig5kh)", "2027 출산 지원금 실전 가이드 엑셀 키트" in txt(page, "#panel-guide") and "19,000원" in txt(page, "#panel-guide") and "https://www.latpeed.com/products/Ig5kh" in all_links, "")
        check("라이브 모바일: 7호 키트 크몽 병행 버튼(#996435 · 19,000원)",
              all(u in all_links for u in KMONG)
              and page.locator("#panel-guide a.kit-alt[href='https://kmong.com/gig/996435']").count() == 1
              and "19,000원" in page.locator("#panel-guide a.kit-alt[href='https://kmong.com/gig/996435']").inner_text(), "")
        check("라이브 모바일: 래피드 링크 3종", all(u in all_links for u in LATPEED), [u for u in LATPEED if u not in all_links])

        page.click("#tabbtn-calc"); page.wait_for_timeout(200)
        scroll_to(page, "#res-year-total")
        hide_toast(page)
        page.screenshot(path=os.path.join(BASE, "live_mobile.png"))

        sw = page.evaluate("() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
        iw = page.evaluate("() => window.innerWidth")
        check("라이브 모바일: 가로 넘침 없음", sw <= iw + 1, "sw=%s iw=%s" % (sw, iw))
        check("라이브 모바일: 콘솔 오류 0", len(bucket["console"]) == 0, bucket["console"])
        check("라이브 모바일: pageerror 0", len(bucket["pageerrors"]) == 0, bucket["pageerrors"])
        check("라이브 모바일: 외부 요청 0", len(bucket["external"]) == 0, bucket["external"])
        mctx.close()

        # --- 데스크톱
        dctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        dp = dctx.new_page()
        db = {"console": [], "pageerrors": [], "external": []}
        dp.on("console", lambda m: db["console"].append(m.text) if m.type == "error" else None)
        dp.on("pageerror", lambda e: db["pageerrors"].append(str(e)))
        dp.on("request", lambda r: db["external"].append(r.url)
               if not (r.url.startswith(LIVE) or r.url.startswith("data:") or r.url.startswith("blob:")) else None)
        dp.goto(LIVE, wait_until="load")
        dp.wait_for_function("() => !!(window.BabyCalc && window.BabyCalc.compute)")
        dp.wait_for_timeout(400)
        check("라이브 데스크톱: 기본 결과 1,420만 원", txt(dp, "#res-year-total") == "1,420만 원", txt(dp, "#res-year-total"))
        check("라이브 데스크톱: 비교 카드 표시", dp.is_visible("#res-compare"), "")
        scroll_to(dp, "#res-year-total", extra=20)
        dp.screenshot(path=os.path.join(BASE, "live_desktop.png"))
        sw = dp.evaluate("() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
        iw = dp.evaluate("() => window.innerWidth")
        check("라이브 데스크톱: 가로 넘침 없음", sw <= iw + 1, "sw=%s iw=%s" % (sw, iw))
        check("라이브 데스크톱: 콘솔 오류 0", len(db["console"]) == 0, db["console"])
        check("라이브 데스크톱: pageerror 0", len(db["pageerrors"]) == 0, db["pageerrors"])
        check("라이브 데스크톱: 외부 요청 0", len(db["external"]) == 0, db["external"])
        dctx.close()
        browser.close()

    passed = sum(1 for _, ok, _ in results if ok)
    print("\n=== 라이브 결과: %d / %d 통과 ===" % (passed, len(results)))
    if passed != len(results):
        sys.exit(1)


if __name__ == "__main__":
    main()
