#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Playwright(Chromium) E2E 검증 — 2027 출산·육아 지원금 계산기 (baby-benefit-2027-webapp)

1) 모바일(390×844) · 데스크톱(1280×800)
   - 4탭 전환 · 조건 변경 시 즉시 재계산(라디오·셀렉트·체크박스)
   - 결과: 2027년 한 해 · 0~12세 누적 · 미확정 분리 · 2026 vs 2027 비교 카드
   - 월별 입금 달력 12개월 · 타임라인
   - 체크리스트 localStorage 저장·새로고침 유지·초기화·진행률
   - 공유 복사(클립보드)
   - 쿠팡 파트너스 링크 4종(link.coupang.com/a/… · 리다이렉트 lptag=AF6274004) · 대가성 문구
   - 크로스링크 4종 · 래피드 2종 · 허용 목록 밖 URL 0건
2) 콘솔 오류 0 · pageerror 0 · 외부 네트워크 요청 0 · 가로 넘침 없음
3) 과장·보장 문구 0건
4) 스크린샷: preview/mobile_calc.png · mobile_calendar.png · mobile_checklist.png · desktop_calc.png

실행:
  LD_LIBRARY_PATH=/workspace/.syslibs/usr/lib/x86_64-linux-gnu:/workspace/.syslibs/lib/x86_64-linux-gnu \
  PYTHONPATH=/workspace/.pylib python3 tests/e2e_verify.py
"""
import functools
import http.server
import json
import os
import re
import sys
import threading
import urllib.request

from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(BASE, "preview")
LS_KEY = "baby_benefit_2027_v1"

DISCLOSURE = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."

COUPANG = [
    "https://link.coupang.com/a/jNjIpRKLWC",   # ① 아기 물티슈 (상품)
    "https://link.coupang.com/a/jNk3AB7Grk",   # ② 기저귀 (검색)
    "https://link.coupang.com/a/jNk6S28NGK",   # ③ 젖병 소독기 (검색)
    "https://link.coupang.com/a/jNk9L0ePRY",   # ④ 아기 체온계 (검색)
    "https://link.coupang.com/a/jNlbQF3OFM",   # ➕ 아기띠 (검색)
]
APPS = [
    "https://foreverha13-hub.github.io/salary-tax-calc/",
    "https://foreverha13-hub.github.io/business-plan-psst/",
    "https://foreverha13-hub.github.io/seasonal-table/",
    "https://foreverha13-hub.github.io/pokemon-card-price-Public-/",
]
LATPEED = ["https://www.latpeed.com/products/BzIF7", "https://www.latpeed.com/products/7Svqd", "https://www.latpeed.com/products/Ig5kh"]
KMONG = ["https://kmong.com/gig/996435"]
OFFICIAL = [
    "https://www.bokjiro.go.kr/",
    "https://www.gov.kr/",
    "https://www.childcare.go.kr/",
    "https://www.mohw.go.kr/",
    "https://www.betterfuture.go.kr/",
    "https://www.law.go.kr/",
]
ALLOWED = set(COUPANG) | set(APPS) | set(LATPEED) | set(KMONG) | set(OFFICIAL)

FORBIDDEN_CLAIMS = ["무조건", "100% 확정", "100% 지급", "반드시 지급", "보장합니다", "확정 보장", "확실히 받", "무조건 받"]

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  PASS  " if cond else "  FAIL  ") + name + ("  [OK]" if cond else "  → " + str(detail)[:500]))
    return bool(cond)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=BASE)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def attach(page, bucket):
    page.on("console", lambda m: bucket["console"].append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: bucket["pageerrors"].append(str(e)))
    page.on("request", lambda r: bucket["external"].append(r.url)
            if not (r.url.startswith(bucket["base"]) or r.url.startswith("data:") or r.url.startswith("blob:")) else None)


def scroll_to(page, sel, extra=10):
    page.evaluate(
        "(a) => { const el = document.querySelector(a[0]); if (!el) return;"
        "const head = document.querySelector('.site-head'); const off = (head ? head.getBoundingClientRect().height : 0) + a[1];"
        "const y = el.getBoundingClientRect().top + window.pageYOffset - off;"
        "window.scrollTo({top: Math.max(0, y), left: 0, behavior: 'instant'}); }", [sel, extra])
    page.wait_for_timeout(180)


def snap(page, filename):
    page.evaluate("() => { const t = document.getElementById('toast'); if (t) { t.style.transition = 'none'; t.classList.remove('show'); } }")
    page.wait_for_timeout(120)
    page.screenshot(path=os.path.join(PREVIEW, filename))
    page.evaluate("() => { const t = document.getElementById('toast'); if (t) t.style.transition = ''; }")


def txt(page, sel):
    return page.inner_text(sel).strip()


def ls(page):
    raw = page.evaluate("(k) => localStorage.getItem(k)", LS_KEY)
    return json.loads(raw) if raw else None


def check_overflow(page, label):
    sw = page.evaluate("() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
    iw = page.evaluate("() => window.innerWidth")
    check("%s 가로 넘침 없음 (%s ≤ %s)" % (label, sw, iw), sw <= iw + 1, "scrollWidth=%s innerWidth=%s" % (sw, iw))


def set_radio(page, name, value):
    page.locator('input[name="%s"][value="%s"]' % (name, value)).check(force=True)
    page.wait_for_timeout(120)


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    srv, port = start_server()
    base = "http://127.0.0.1:%d" % port
    url = base + "/index.html"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # =====================================================================
        # A) 모바일 390×844
        # =====================================================================
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, has_touch=True, is_mobile=True)
        try:
            mctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
        except Exception:
            pass
        page = mctx.new_page()
        mb = {"console": [], "pageerrors": [], "external": [], "base": base}
        attach(page, mb)
        page.goto(url)
        page.wait_for_function("() => !!(window.BabyCalc && window.BabyCalc.compute)")

        # --- 첫 화면(기본값: 2027년 1월생·첫째·일반지역·가정양육)
        check("모바일: 제목 표시", "2027 출산·육아 지원금 계산기" in txt(page, "h1#hero-title"), txt(page, "h1#hero-title"))
        check("모바일: 기본값 2027년 1월생 첫째 일반 가정양육 결과 = 1,420만 원", txt(page, "#res-year-total") == "1,420만 원", txt(page, "#res-year-total"))
        check("모바일: 기본 0~12세 누적 = 4,840만 원", txt(page, "#res-lifetime-total") == "4,840만 원", txt(page, "#res-lifetime-total"))
        body_head = txt(page, "#res-headline")
        check("모바일: 헤드라인에 조건 반영", "2027년 1월 출생" in body_head and "첫째" in body_head and "일반지역" in body_head, body_head)
        check("모바일: 정부 기관 아님 고지(상단)", "정부 기관이 아니며" in txt(page, ".hero .notice"), "")
        year_lines = txt(page, "#res-year-lines")
        check("모바일: 2027년 상세에 아이맞이지원금 정산분 200만 원 표시", "아이맞이지원금 정산분" in year_lines and "200만 원" in year_lines, year_lines[:200])
        check("모바일: 아동기본수당 1~6월 차액 60만 원 표시", "1~6월 차액" in year_lines and "60만 원" in year_lines, year_lines[:200])
        check("모바일: 예산 확정·법안 통과 전 배지 표시", "예산 확정 · 법안 통과 전" in txt(page, "#res-year-lines"), "")
        check("모바일: 미확정 항목 분리(자립펀드)", "우리아이자립펀드" in txt(page, "#res-uncertain-lines") and "예정 · 공고 전" in txt(page, "#res-uncertain-lines"), "")
        check("모바일: 미확정 1~6월 가산금 소급 표시", "가정보육 가산금 1~6월분 소급" in txt(page, "#res-uncertain-lines"), "")
        check("모바일: 기본 상태 혼인지원금은 숨김", "혼인지원금" not in txt(page, "#res-uncertain-lines"), "")

        # 비교 카드 (2026 vs 2027)
        cmp_body = txt(page, "#res-compare-body")
        check("모바일: 비교 카드 제목(첫째·일반지역·가정양육)", "2026년생 vs 2027년생" in txt(page, "#res-compare-title") and "첫째" in txt(page, "#res-compare-title"), txt(page, "#res-compare-title"))
        check("모바일: 비교 카드 2026년생 3,560만 / 2027년생 4,840만 / +1,280만", ("3,560만 원" in cmp_body and "4,840만 원" in cmp_body and "+1,280만 원" in cmp_body), cmp_body[:300])

        # 스크린샷 1: 모바일 계산기 (결과 카드부터)
        scroll_to(page, "#res-year-total")
        snap(page, "mobile_calc.png")

        # --- 조건 변경 즉시 재계산
        page.select_option("#birth-month", "7")
        page.wait_for_timeout(150)
        check("모바일: 7월생 → 800만 원 재계산", txt(page, "#res-year-total") == "800만 원", txt(page, "#res-year-total"))
        check("모바일: 7월생은 1~6월 차액 줄 없음", "1~6월 차액" not in txt(page, "#res-year-lines"), "")

        set_radio(page, "rank", "3")
        check("모바일: 셋째+ → 1,050만 원", txt(page, "#res-year-total") == "1,050만 원", txt(page, "#res-year-total"))
        set_radio(page, "region", "preferred")
        check("모바일: 우대지역 셋째+ 7월생 → 1,360만 원", txt(page, "#res-year-total") == "1,360만 원", txt(page, "#res-year-total"))
        check("모바일: 우대지역 0~12세 누적 7,400만 원", txt(page, "#res-lifetime-total") == "7,400만 원", txt(page, "#res-lifetime-total"))
        set_radio(page, "care", "daycare")
        check("모바일: 어린이집 이용 → 가산금 빠져 1,180만 원", txt(page, "#res-year-total") == "1,180만 원", txt(page, "#res-year-total"))
        check("모바일: 어린이집 이용 0~12세 6,680만 원", txt(page, "#res-lifetime-total") == "6,680만 원", txt(page, "#res-lifetime-total"))

        # --- 미확정 플래그 (details 열기)
        page.click("#calc-form .extra summary")
        page.wait_for_timeout(120)
        page.check("#married-2027", force=True)
        page.wait_for_timeout(120)
        check("모바일: 혼인신고 체크 → 미확정 혼인지원금 100만 원 표시", "혼인지원금" in txt(page, "#res-uncertain-lines") and "100만 원" in txt(page, "#res-uncertain-lines"), "")
        page.select_option("#income", "le50")
        page.wait_for_timeout(120)
        check("모바일: 소득 50% 이하 → 자립펀드 2,280만 원 표시", "2,280만 원" in txt(page, "#res-uncertain-lines"), txt(page, "#res-uncertain-lines")[:200])
        page.select_option("#income", "gt150")
        page.wait_for_timeout(120)
        check("모바일: 소득 150% 초과 → 정부지원 없음 표시", "정부지원 없음" in txt(page, "#res-uncertain-lines"), txt(page, "#res-uncertain-lines")[:200])
        page.uncheck("#married-2027", force=True)
        page.select_option("#income", "unknown")
        page.wait_for_timeout(120)

        # --- 2026년생 / 기존 아동 전환
        set_radio(page, "timing", "y2026")
        page.select_option("#birth-month", "3")
        set_radio(page, "rank", "1")
        set_radio(page, "region", "basic")
        set_radio(page, "care", "home")
        page.wait_for_timeout(150)
        check("모바일: 2026년 3월생 → 820만 원", txt(page, "#res-year-total") == "820만 원", txt(page, "#res-year-total"))
        check("모바일: 2026년생 라벨 '2026년'", "2026년" in txt(page, "#label-birth"), txt(page, "#label-birth"))
        check("모바일: 연도 셀렉트 숨김", not page.is_visible("#field-birth-year"), "")

        set_radio(page, "timing", "older")
        page.wait_for_timeout(150)
        check("모바일: 기존 아동 연도 셀렉트 표시", page.is_visible("#field-birth-year"), "")
        page.select_option("#birth-year", "2018")
        page.select_option("#birth-month", "5")
        page.wait_for_timeout(150)
        check("모바일: 2018년 5월생 → 120만 원", txt(page, "#res-year-total") == "120만 원", txt(page, "#res-year-total"))
        check("모바일: 기존 아동 비교 카드 숨김", not page.is_visible("#res-compare"), "")
        check("모바일: 기존 아동 누적 = 520만 원(52개월)", txt(page, "#res-lifetime-total") == "520만 원", txt(page, "#res-lifetime-total"))
        page.select_option("#birth-year", "2016")
        page.wait_for_timeout(150)
        check("모바일: 2016년생 → 대상 아님 0원", txt(page, "#res-year-total") == "0원" and "대상 아님" in txt(page, "#res-year-lines"), txt(page, "#res-year-lines")[:120])

        # 되돌리기: 2027년 1월생 기본값
        page.select_option("#birth-year", "2018")
        set_radio(page, "timing", "y2027")
        page.select_option("#birth-month", "1")
        set_radio(page, "rank", "1")
        set_radio(page, "region", "basic")
        set_radio(page, "care", "home")
        page.wait_for_timeout(150)
        check("모바일: 되돌린 뒤 1,420만 원", txt(page, "#res-year-total") == "1,420만 원", txt(page, "#res-year-total"))

        # --- 공유 복사
        scroll_to(page, "#btn-share")
        page.click("#btn-share")
        page.wait_for_timeout(300)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        check("모바일: 공유 텍스트 복사 — 제목 포함", "2027 출산·육아 지원금 예상 금액" in clip, clip[:120])
        check("모바일: 공유 텍스트 — 2027년 한 해 1,420만 원 포함", "1,420만 원" in clip, "")
        check("모바일: 공유 텍스트 — 0~12세 누적 4,840만 원 포함", "4,840만 원" in clip, "")
        check("모바일: 공유 텍스트 — 참고값 고지·사이트 URL 포함", "참고값" in clip and "https://foreverha13-hub.github.io/baby-benefit-2027/" in clip, "")
        check("모바일: 복사 후 토스트 표시", "복사했어요" in txt(page, "#toast"), txt(page, "#toast"))

        # --- localStorage 저장 상태
        st = ls(page)
        check("모바일: localStorage 키 baby_benefit_2027_v1 저장", isinstance(st, dict) and st.get("v") == 1, st)
        check("모바일: 입력값 저장(2027·1월·첫째·일반·가정양육)", st["input"]["timing"] == "y2027" and st["input"]["birthMonth"] == 1 and st["input"]["rank"] == 1 and st["input"]["region"] == "basic" and st["input"]["care"] == "home", st.get("input"))

        # --- 달력 탭
        page.click("#tabbtn-calendar")
        page.wait_for_timeout(200)
        check("모바일: 달력 탭 활성화", page.get_attribute("#tabbtn-calendar", "aria-selected") == "true", "")
        cal_months = page.locator("#cal-months .cal-month").count()
        check("모바일: 달력 12개월 카드", cal_months == 12, cal_months)
        cal_text = txt(page, "#cal-months")
        check("모바일: 달력에 아동기본수당·가정보육 가산금·아이맞이지원금 표시", "아동기본수당" in cal_text and "가정보육 가산금" in cal_text and "아이맞이지원금" in cal_text, "")
        check("모바일: 달력에 1월생 정산 이벤트(정산분 200만)", "아이맞이지원금 정산분" in cal_text and "200만 원" in cal_text, "")
        check("모바일: 달력에 1.1~1.20 60일 기한 타임라인", "60일" in txt(page, "#cal-timeline"), "")
        check("모바일: 달력에 2027.1.21 신청주의 개선 타임라인", "2027.1.21" in txt(page, "#cal-timeline"), "")
        check("모바일: 달력에 2027.7.1 개편 시행 타임라인", "2027.7.1" in txt(page, "#cal-timeline"), "")
        check("모바일: 달력 상단 요약에 조건 표시", "2027년 1월 출생" in txt(page, "#cal-summary"), txt(page, "#cal-summary"))
        # 달력 합계 = 계산기 연간 합계
        cal_sum = page.evaluate("""() => {
            let s = 0;
            document.querySelectorAll('#cal-months .cal-amt').forEach(e => {
                const m = e.textContent.replace(/,/g,'').replace(/\\s/g,'');
                if (m.endsWith('만원')) s += parseFloat(m) * 10000; else s += parseFloat(m);
            });
            return s; }""")
        check("모바일: 달력 12개월 금액 합 = 1,420만 원", int(cal_sum) == 14200000, cal_sum)
        scroll_to(page, "#cal-months")
        snap(page, "mobile_calendar.png")

        # 달력 조건 연동: 7월생으로 바꾸면 1~6월 비어 있어야
        page.click("#tabbtn-calc")
        page.select_option("#birth-month", "7")
        page.wait_for_timeout(150)
        page.click("#tabbtn-calendar")
        page.wait_for_timeout(150)
        first_month_text = page.locator("#cal-months .cal-month").nth(0).inner_text()
        check("모바일: 7월생 달력 — 1월은 '입금 예정 없음'", "입금 예정 없음" in first_month_text, first_month_text[:80])
        page.click("#tabbtn-calc")
        page.select_option("#birth-month", "1")
        page.wait_for_timeout(120)

        # --- 체크리스트 탭
        page.click("#tabbtn-checklist")
        page.wait_for_timeout(200)
        total_items = page.locator("#cl-groups input[data-cl]").count()
        check("모바일: 체크리스트 항목 22개", total_items == 22, total_items)
        check("모바일: 초기 진행률 0 / 22", "0 / 22" in txt(page, "#cl-progress-text"), txt(page, "#cl-progress-text"))
        page.locator('label:has(input[data-cl="b1"])').click()
        page.locator('label:has(input[data-cl="p1"])').click()
        page.wait_for_timeout(150)
        check("모바일: 2개 체크 → 2 / 22 완료", "2 / 22" in txt(page, "#cl-progress-text"), txt(page, "#cl-progress-text"))
        check("모바일: 진행률 바 width > 0", page.evaluate("() => parseFloat(document.getElementById('cl-fill').style.width)") > 0, "")
        st = ls(page)
        check("모바일: 체크리스트 localStorage 저장", st.get("checklist", {}).get("b1") is True and st["checklist"].get("p1") is True, st.get("checklist"))
        scroll_to(page, "#cl-groups")
        snap(page, "mobile_checklist.png")

        # 새로고침 후 유지
        page.reload()
        page.wait_for_function("() => !!(window.BabyCalc && window.BabyCalc.compute)")
        page.click("#tabbtn-checklist")
        page.wait_for_timeout(200)
        check("모바일: 새로고침 후 체크 유지 (2 / 22)", "2 / 22" in txt(page, "#cl-progress-text"), txt(page, "#cl-progress-text"))
        check("모바일: b1 체크박스 checked 유지", page.locator('#cl-groups input[data-cl="b1"]').is_checked(), "")
        # 초기화
        page.click("#cl-reset")
        page.wait_for_timeout(150)
        check("모바일: 초기화 → 0 / 22", "0 / 22" in txt(page, "#cl-progress-text"), txt(page, "#cl-progress-text"))
        check("모바일: 초기화 후 localStorage checklist 비움", ls(page).get("checklist") == {}, ls(page).get("checklist"))

        # --- 제도 요약(가이드) 탭
        page.click("#tabbtn-guide")
        page.wait_for_timeout(200)
        check("모바일: 대가성 문구 표시", DISCLOSURE in txt(page, "#coupang-disclosure"), txt(page, "#coupang-disclosure"))
        cards = page.locator(".cp-card")
        check("모바일: 쿠팡 카드 4장", cards.count() == 4, cards.count())
        hrefs = [cards.nth(i).get_attribute("href") for i in range(cards.count())]
        more_href = page.get_attribute(".cp-more a", "href")
        check("모바일: 쿠팡 링크 4종+추가 1종 모두 link.coupang.com/a/ 형식", all(re.match(r"^https://link\.coupang\.com/a/[A-Za-z0-9]+$", h or "") for h in hrefs + [more_href]), hrefs + [more_href])
        check("모바일: 쿠팡 링크 5종 모두 서로 다름", len(set(hrefs + [more_href])) == 5, hrefs + [more_href])
        check("모바일: 쿠팡 카드에 상품명·가격/확인 문구 표시", ("10,180원" in cards.nth(0).inner_text()) and all("쿠팡에서 보기" in cards.nth(i).inner_text() for i in range(4)) and all("확인" in cards.nth(i).inner_text() for i in range(1, 4)), [cards.nth(i).inner_text()[:60] for i in range(4)])
        check("모바일: 쿠팡 카드 rel=sponsored", all("sponsored" in (cards.nth(i).get_attribute("rel") or "") for i in range(4)) and "sponsored" in (page.get_attribute(".cp-more a", "rel") or ""), "")

        # 상태 배지 표
        guide_text = txt(page, "#panel-guide")
        for label in ["예산 확정 · 법안 통과 전", "확정", "예정 · 공고 전"]:
            check("모바일: 제도 요약에 배지 '%s' 존재" % label, label in guide_text, "")
        check("모바일: 요약표에 아이맞이지원금·아동기본수당·가정보육 가산금·우리아이자립펀드·혼인지원금 포함",
              all(k in guide_text for k in ["아이맞이지원금", "아동기본수당", "가정보육 가산금", "우리아이자립펀드", "혼인지원금"]), "")
        faq_n = page.locator(".faq details").count()
        check("모바일: FAQ 6종 이상 (실제 %s종)" % faq_n, faq_n >= 6, faq_n)
        check("모바일: 애드센스 자리 주석 처리(HTML 주석)", "ADSENSE SLOT" in open(os.path.join(BASE, "index.html"), encoding="utf-8").read(), "")

        # 크로스링크
        all_links = page.evaluate("() => Array.from(document.querySelectorAll('a[href]')).map(a => a.getAttribute('href'))")
        ext_links = [h for h in all_links if h.startswith("http")]
        for u in APPS:
            check("모바일: 크로스링크 %s" % u, u in ext_links, "")
        for u in LATPEED:
            check("모바일: 래피드 링크 %s" % u, u in ext_links, "")
        check("모바일: 7호 키트 판매 카드 표시(19,000원·Ig5kh)", "2027 출산 지원금 실전 가이드 엑셀 키트" in guide_text and "19,000원" in guide_text and "https://www.latpeed.com/products/Ig5kh" in all_links, "")
        for u in KMONG:
            check("모바일: 크몽 링크 %s" % u, u in ext_links, "")
        kit_km = page.locator("#panel-guide a.kit-alt[href='https://kmong.com/gig/996435']")
        check("모바일: 7호 키트 크몽 병행 버튼(#996435 · 19,000원 · 새 창)",
              kit_km.count() == 1 and kit_km.get_attribute("target") == "_blank"
              and "크몽" in kit_km.inner_text() and "19,000원" in kit_km.inner_text(),
              kit_km.inner_text() if kit_km.count() else "")
        for u in COUPANG:
            check("모바일: 쿠팡 링크 %s 포함" % u, u in ext_links, "")
        bad = [h for h in ext_links if h not in ALLOWED and not h.startswith("#")]
        check("모바일: 허용 목록 밖 외부 URL 0건 (가짜 링크 없음)", len(bad) == 0, bad)
        anchor_bad = [h for h in all_links if h.startswith("#") and h not in ("#main", "#calc", "#calendar", "#checklist", "#guide")]
        check("모바일: 미완성(임시) 링크 0건", len(anchor_bad) == 0, anchor_bad)

        # 공식 링크
        for u in OFFICIAL:
            check("모바일: 공식 기관 링크 %s" % u, u in ext_links, "")

        # 과장 문구
        page_text = txt(page, "body")
        src = ""
        for fn in ("index.html", "app.js"):
            src += open(os.path.join(BASE, fn), encoding="utf-8").read()
        for w in FORBIDDEN_CLAIMS:
            check("모바일: 과장·보장 문구 '%s' 0건" % w, (w not in page_text) and (w not in src), w)

        # 탭 키보드 이동
        page.click("#tabbtn-guide")
        page.focus("#tabbtn-guide")
        page.keyboard.press("ArrowLeft")
        page.wait_for_timeout(120)
        check("모바일: 탭 ← 키 이동 (guide → checklist)", page.get_attribute("#tabbtn-checklist", "aria-selected") == "true", "")
        page.click("#tabbtn-calc")

        check_overflow(page, "모바일")
        check("모바일: 콘솔 오류 0건", len(mb["console"]) == 0, mb["console"])
        check("모바일: pageerror 0건", len(mb["pageerrors"]) == 0, mb["pageerrors"])
        check("모바일: 외부 네트워크 요청 0건", len(mb["external"]) == 0, mb["external"])
        mctx.close()

        # =====================================================================
        # B) 데스크톱 1280×800
        # =====================================================================
        dctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        dpage = dctx.new_page()
        db = {"console": [], "pageerrors": [], "external": [], "base": base}
        attach(dpage, db)
        dpage.goto(url)
        dpage.wait_for_function("() => !!(window.BabyCalc && window.BabyCalc.compute)")
        check("데스크톱: 기본 결과 1,420만 원", txt(dpage, "#res-year-total") == "1,420만 원", txt(dpage, "#res-year-total"))
        check("데스크톱: 비교 카드 표시", dpage.is_visible("#res-compare"), "")
        dpage.select_option("#birth-month", "3")
        set_radio(dpage, "rank", "2")
        set_radio(dpage, "region", "preferred")
        dpage.wait_for_timeout(150)
        # 3월 둘째 우대 가정양육: early 100만(: 아동수당 11만×4=44만) etc — check it recalculated (not 1,420)
        check("데스크톱: 조건 변경 즉시 재계산(3월·둘째·우대)", txt(dpage, "#res-headline") != "" and "3월" in txt(dpage, "#res-headline") and "둘째" in txt(dpage, "#res-headline") and "우대지역" in txt(dpage, "#res-headline"), txt(dpage, "#res-headline"))
        # 비교 카드: 우대 둘째 가정양육 → 2026년생: 300 + 1800 + 156×11만(1,716) = 3,816만 / 2027: 1,700 + 4,680 + 720 = 7,100만
        cbody = txt(dpage, "#res-compare-body")
        check("데스크톱: 비교 카드 우대 둘째 7,100만 / 3,816만", "7,100만 원" in cbody and "3,816만 원" in cbody, cbody[:300])

        # 4탭 전환
        for tid, sel in (("calendar", "#cal-months"), ("checklist", "#cl-groups"), ("guide", "#coupang-disclosure"), ("calc", "#res-year-total")):
            dpage.click("#tabbtn-" + tid)
            dpage.wait_for_timeout(150)
            check("데스크톱: 탭 전환 %s" % tid, dpage.is_visible(sel) and dpage.get_attribute("#tabbtn-" + tid, "aria-selected") == "true", "")

        # 기본값으로 되돌린 뒤 데스크톱 대표 화면 캡처
        dpage.select_option("#birth-month", "1")
        set_radio(dpage, "rank", "1")
        set_radio(dpage, "region", "basic")
        dpage.wait_for_timeout(150)
        scroll_to(dpage, "#res-year-total")
        snap(dpage, "desktop_calc.png")
        check_overflow(dpage, "데스크톱")
        check("데스크톱: 콘솔 오류 0건", len(db["console"]) == 0, db["console"])
        check("데스크톱: pageerror 0건", len(db["pageerrors"]) == 0, db["pageerrors"])
        check("데스크톱: 외부 네트워크 요청 0건", len(db["external"]) == 0, db["external"])
        dctx.close()
        browser.close()

    # =====================================================================
    # C) 쿠팡 단축 링크 리다이렉트 lptag 검증 (HTTP, 브라우저 밖)
    # =====================================================================
    for u in COUPANG:
        ok, info, final = False, "", ""
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1"})
            with urllib.request.urlopen(req, timeout=20) as r:
                final = r.geturl()
                body = r.read().decode("utf-8", "ignore")
            ok = ("lptag=AF6274004" in final) or ("lptag=AF6274004" in body) or ("AF6274004" in final) or ("AF6274004" in body)
            info = final[:220]
        except Exception as e:  # noqa
            info = "ERR " + str(e)[:200]
        check("쿠팡 링크 리다이렉트 lptag=AF6274004: %s" % u, ok, info)

    srv.shutdown()

    passed = sum(1 for _, ok, _ in results if ok)
    print("\n=== 결과: %d / %d 통과 ===" % (passed, len(results)))
    if passed != len(results):
        sys.exit(1)


if __name__ == "__main__":
    main()
