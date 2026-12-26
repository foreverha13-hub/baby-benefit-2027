#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
독립 검산 스크립트 — 2027 출산·육아 지원금 계산기 (baby-benefit-2027-webapp)

1) Python 으로 정책 규칙을 따로 한 번 더 구현하고(독립 구현)
2) Playwright(Chromium)로 index.html 을 열어 window.BabyCalc.compute(input) 을 호출해
   같은 입력 40여 케이스의 결과를 원(1원) 단위까지 대조한다.
3) 보건복지부 공개 예시(1월생 첫째 정산 200만 원 등)도 함께 검증한다.

실행:
  LD_LIBRARY_PATH=/workspace/.syslibs/usr/lib/x86_64-linux-gnu:/workspace/.syslibs/lib/x86_64-linux-gnu \
  PYTHONPATH=/workspace/.pylib python3 tests/verify_calc.py
"""
import functools
import http.server
import os
import sys
import threading

from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --------------------------------------------------------------------------
# Python 독립 구현 (app.js 를 보지 않고 규칙에서 다시 계산)
# --------------------------------------------------------------------------
CFG = {
    "rank_total": {1: 10_000_000, 2: 12_000_000, 3: 15_000_000},
    "pref_add": 5_000_000,
    "child_basic": {"basic": 200_000, "preferred": 300_000},
    "home_add": 300_000,
    "old_allow": {"basic": 100_000, "preferred": 110_000},
    "old_first": {1: 2_000_000, 2: 3_000_000, 3: 3_000_000},
    "pb0": 1_000_000,
    "pb1": 500_000,
    "fee0": 584_000,
    "fee1": 515_000,
    "basic_months": 156,
    "home_months": 24,
    "marriage": 1_000_000,
    "fund": {"le50": 1_200_000, "le100": 1_000_000, "le150": 1_000_000, "gt150": 0},
    "fund_years": 19,
}


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def norm(c):
    timing = c.get("timing", "y2027")
    if timing not in ("y2027", "expecting", "y2026", "older"):
        timing = "y2027"
    rank = c.get("rank", 1)
    if rank not in (1, 2, 3):
        rank = 1
    region = "preferred" if c.get("region") == "preferred" else "basic"
    care = "daycare" if c.get("care") == "daycare" else "home"
    bm = clamp(int(c.get("birthMonth", 1) or 1), 1, 12)
    by = clamp(int(c.get("birthYear", 2018) or 2018), 2010, 2026)
    income = c.get("income", "unknown")
    if income not in ("unknown", "le50", "le100", "le150", "gt150"):
        income = "unknown"
    return dict(timing=timing, birthMonth=bm, birthYear=by, rank=rank, region=region,
                care=care, married2027=bool(c.get("married2027")), income=income,
                mode="legacy" if timing == "y2026" else ("oldchild" if timing == "older" else "new"))


def py_compute(c):
    i = norm(c)
    out = {"year": {}, "life": {}, "uncertain": {}, "compare": None}
    if i["mode"] == "new":
        m, rank, region, care = i["birthMonth"], i["rank"], i["region"], i["care"]
        rank_total = CFG["rank_total"][rank] + (CFG["pref_add"] if region == "preferred" else 0)
        q = rank_total // 4
        monthly = CFG["child_basic"][region]
        old_allow = CFG["old_allow"][region]
        first = CFG["old_first"][rank]

        quarters = [m, m + 3, m + 6, m + 9]
        q_2027 = sum(1 for x in quarters if x <= 12)
        q_early = sum(1 for x in quarters if x <= 6)
        q_late = 4 - q_early

        if m >= 7:
            out["year"]["aid"] = q_2027 * q
            out["year"]["basic"] = (13 - m) * monthly
            if care == "home":
                out["year"]["homeAdd"] = (13 - m) * CFG["home_add"]
        else:
            early_allow = (7 - m) * old_allow
            early_parent = (7 - m) * CFG["pb0"]
            early_first = first
            early_old = early_parent + early_first          # 아동수당은 아이맞이지원금 정산에서 차감하지 않음
            excess = max(0, early_old - q_early * q)
            settle = q_late * q - excess
            out["year"]["earlyAllow"] = early_allow
            out["year"]["earlyParent"] = early_parent
            out["year"]["earlyFirst"] = early_first
            out["year"]["basicRetro"] = (7 - m) * (monthly - old_allow)
            out["year"]["basic"] = 6 * monthly
            if care == "home":
                out["year"]["homeAdd"] = 6 * CFG["home_add"]
            out["year"]["aid"] = settle
        out["year_total"] = sum(out["year"].values())

        out["life"]["aidTotal"] = rank_total
        out["life"]["basicTotal"] = CFG["basic_months"] * monthly
        if care == "home":
            out["life"]["homeTotal"] = CFG["home_months"] * CFG["home_add"]
        out["life_total"] = sum(out["life"].values())

        # 비교 카드
        lp0 = CFG["pb0"] if care == "home" else max(0, CFG["pb0"] - CFG["fee0"])
        lp1 = CFG["pb1"] if care == "home" else max(0, CFG["pb1"] - CFG["fee1"])
        leg_total = first + 12 * lp0 + 12 * lp1 + CFG["basic_months"] * old_allow
        leg_first = first + 12 * lp0 + 12 * old_allow
        new_total = rank_total + CFG["basic_months"] * monthly + (CFG["home_months"] * CFG["home_add"] if care == "home" else 0)
        new_first = rank_total + 12 * monthly + (12 * CFG["home_add"] if care == "home" else 0)
        out["compare"] = {"legacy": leg_total, "next": new_total,
                          "diffTotal": new_total - leg_total,
                          "legacyFirst": leg_first, "nextFirst": new_first,
                          "diffFirstYear": new_first - leg_first}

    elif i["mode"] == "legacy":
        m, region, care = i["birthMonth"], i["region"], i["care"]
        old_allow = CFG["old_allow"][region]
        c0 = clamp(m - 1, 0, 12)
        c1 = 12 - c0
        p0 = CFG["pb0"] if care == "home" else max(0, CFG["pb0"] - CFG["fee0"])
        p1 = CFG["pb1"] if care == "home" else max(0, CFG["pb1"] - CFG["fee1"])
        out["year"]["allow"] = 12 * old_allow
        out["year"]["parent"] = c0 * p0 + c1 * p1
        out["year_total"] = sum(out["year"].values())

        out["life"]["firstMeeting"] = CFG["old_first"][i["rank"]]
        out["life"]["parentTotal"] = 12 * p0 + 12 * p1
        out["life"]["allowTotal"] = CFG["basic_months"] * old_allow
        out["life_total"] = sum(out["life"].values())

        leg_total = out["life_total"]
        leg_first = CFG["old_first"][i["rank"]] + 12 * p0 + 12 * old_allow
        monthly = CFG["child_basic"][region]
        rt = CFG["rank_total"][i["rank"]] + (CFG["pref_add"] if region == "preferred" else 0)
        new_total = rt + CFG["basic_months"] * monthly + (CFG["home_months"] * CFG["home_add"] if care == "home" else 0)
        new_first = rt + 12 * monthly + (12 * CFG["home_add"] if care == "home" else 0)
        out["compare"] = {"legacy": leg_total, "next": new_total,
                          "diffTotal": new_total - leg_total,
                          "legacyFirst": leg_first, "nextFirst": new_first,
                          "diffFirstYear": new_first - leg_first}

    else:  # oldchild
        y, m, region = i["birthYear"], i["birthMonth"], i["region"]
        old_allow = CFG["old_allow"][region]
        eligible = y >= 2017
        months2027 = 12 if eligible else 0
        remain = 0
        if eligible:
            remain = max(0, ((y + 13) - 2027) * 12 + (m - 1))
        if eligible:
            out["year"]["allow"] = months2027 * old_allow
            out["life"]["allowRemain"] = remain * old_allow
        else:
            out["year"]["none"] = 0
            out["life"]["none"] = 0
        out["year_total"] = sum(out["year"].values())
        out["life_total"] = sum(out["life"].values())

    # 미확정
    inc = i["income"]
    if inc == "unknown":
        out["uncertain"]["fund"] = None
    else:
        out["uncertain"]["fund"] = CFG["fund"][inc] * CFG["fund_years"]
    if i["married2027"]:
        out["uncertain"]["marriage"] = CFG["marriage"]
    if i["mode"] == "new" and i["birthMonth"] <= 6 and i["care"] == "home":
        out["uncertain"]["homeRetro"] = (7 - i["birthMonth"]) * CFG["home_add"]
    return out


CASES = [
    # --- 2027년생: 1~6월 (소급·정산 구간) ---
    dict(timing="y2027", birthMonth=1, rank=1, region="basic", care="home"),
    dict(timing="y2027", birthMonth=1, rank=1, region="basic", care="daycare"),
    dict(timing="y2027", birthMonth=1, rank=2, region="basic", care="home"),
    dict(timing="y2027", birthMonth=1, rank=3, region="basic", care="home"),
    dict(timing="y2027", birthMonth=1, rank=1, region="preferred", care="home"),
    dict(timing="y2027", birthMonth=2, rank=1, region="basic", care="home"),
    dict(timing="y2027", birthMonth=2, rank=2, region="preferred", care="daycare"),
    dict(timing="y2027", birthMonth=3, rank=1, region="basic", care="home"),
    dict(timing="y2027", birthMonth=3, rank=3, region="preferred", care="home"),
    dict(timing="y2027", birthMonth=4, rank=1, region="basic", care="home"),
    dict(timing="y2027", birthMonth=4, rank=2, region="basic", care="daycare"),
    dict(timing="y2027", birthMonth=5, rank=1, region="basic", care="home"),
    dict(timing="y2027", birthMonth=5, rank=3, region="preferred", care="daycare"),
    dict(timing="y2027", birthMonth=6, rank=1, region="basic", care="home"),
    dict(timing="y2027", birthMonth=6, rank=2, region="preferred", care="home"),
    dict(timing="y2027", birthMonth=6, rank=3, region="basic", care="daycare"),
    # --- 2027년생: 7~12월 (즉시 적용) ---
    dict(timing="y2027", birthMonth=7, rank=1, region="basic", care="home"),
    dict(timing="y2027", birthMonth=7, rank=1, region="preferred", care="home"),
    dict(timing="y2027", birthMonth=8, rank=2, region="basic", care="daycare"),
    dict(timing="y2027", birthMonth=9, rank=3, region="preferred", care="home"),
    dict(timing="y2027", birthMonth=10, rank=1, region="basic", care="home"),
    dict(timing="y2027", birthMonth=11, rank=2, region="preferred", care="daycare"),
    dict(timing="y2027", birthMonth=12, rank=1, region="basic", care="home"),
    dict(timing="y2027", birthMonth=12, rank=3, region="basic", care="daycare"),
    # --- 예비 임신(2027년 출산 예정) ---
    dict(timing="expecting", birthMonth=3, rank=1, region="basic", care="home"),
    dict(timing="expecting", birthMonth=10, rank=2, region="preferred", care="home"),
    dict(timing="expecting", birthMonth=6, rank=1, region="preferred", care="daycare"),
    # --- 2026년생 (현행) ---
    dict(timing="y2026", birthMonth=1, rank=1, region="basic", care="home"),
    dict(timing="y2026", birthMonth=3, rank=1, region="basic", care="daycare"),
    dict(timing="y2026", birthMonth=6, rank=2, region="preferred", care="home"),
    dict(timing="y2026", birthMonth=9, rank=1, region="basic", care="home"),
    dict(timing="y2026", birthMonth=12, rank=1, region="basic", care="home"),
    dict(timing="y2026", birthMonth=12, rank=3, region="preferred", care="daycare"),
    # --- 기존 아동 (2015~2025년생) ---
    dict(timing="older", birthYear=2017, birthMonth=3, rank=1, region="basic", care="home"),
    dict(timing="older", birthYear=2018, birthMonth=5, rank=1, region="basic", care="home"),
    dict(timing="older", birthYear=2019, birthMonth=12, rank=2, region="preferred", care="home"),
    dict(timing="older", birthYear=2022, birthMonth=8, rank=1, region="basic", care="daycare"),
    dict(timing="older", birthYear=2025, birthMonth=12, rank=1, region="basic", care="home"),
    dict(timing="older", birthYear=2020, birthMonth=1, rank=2, region="preferred", care="home"),
    dict(timing="older", birthYear=2016, birthMonth=6, rank=1, region="basic", care="home"),
    dict(timing="older", birthYear=2015, birthMonth=2, rank=1, region="preferred", care="home"),
    # --- 미확정 항목 플래그 ---
    dict(timing="y2027", birthMonth=2, rank=1, region="basic", care="home", married2027=True, income="le50"),
    dict(timing="y2027", birthMonth=4, rank=2, region="preferred", care="home", income="le100"),
    dict(timing="y2027", birthMonth=8, rank=1, region="basic", care="daycare", income="le150"),
    dict(timing="y2027", birthMonth=9, rank=3, region="preferred", care="home", income="gt150", married2027=True),
]

# 보건복지부·언론 공개 수치 대조(손으로 확인한 공식 예시)
BENCHMARKS = [
    ("정부 예시: 2027년 1월생 첫째·기본지역 아이맞이지원금 정산분 200만 원",
     dict(timing="y2027", birthMonth=1, rank=1, region="basic", care="home"), "year.aid", 2_000_000),
    ("정부 예시: 1월생 첫째 기본지역 2027년 한 해 1,420만 원 (가산금 상반기 소급 제외)",
     dict(timing="y2027", birthMonth=1, rank=1, region="basic", care="home"), "year_total", 14_200_000),
    ("공개 정산표: 6월생 첫째 기본지역 아이맞이지원금 정산분 700만 원",
     dict(timing="y2027", birthMonth=6, rank=1, region="basic", care="home"), "year.aid", 7_000_000),
    ("공개 정산표: 1월생 둘째 기본지역 정산분 300만 원",
     dict(timing="y2027", birthMonth=1, rank=2, region="basic", care="home"), "year.aid", 3_000_000),
    ("공개 정산표: 1월생 셋째 기본지역 정산분 600만 원",
     dict(timing="y2027", birthMonth=1, rank=3, region="basic", care="home"), "year.aid", 6_000_000),
    ("인구전략위: 기본지역 첫째 가정양육 0~12세 4,840만 원",
     dict(timing="y2027", birthMonth=5, rank=1, region="basic", care="home"), "life_total", 48_400_000),
    ("인구전략위: 우대지역 첫째 가정양육 0~12세 6,900만 원",
     dict(timing="y2027", birthMonth=5, rank=1, region="preferred", care="home"), "life_total", 69_000_000),
    ("인구전략위: 우대지역 셋째 이상 가정양육 0~12세 7,400만 원",
     dict(timing="y2027", birthMonth=5, rank=3, region="preferred", care="home"), "life_total", 74_000_000),
    ("어린이집 이용 0~12세 아동기본수당 누적 3,120만 + 아이맞이 1,000만 = 4,120만 원",
     dict(timing="y2027", birthMonth=5, rank=1, region="basic", care="daycare"), "life_total", 41_200_000),
    ("7월생 첫째 기본지역 아이맞이지원금 2027년 2회 = 500만 원",
     dict(timing="y2027", birthMonth=7, rank=1, region="basic", care="home"), "year.aid", 5_000_000),
    ("2026년생 3월 첫째 기본지역 가정양육 2027년 부모급여 700만 원",
     dict(timing="y2026", birthMonth=3, rank=1, region="basic", care="home"), "year.parent", 7_000_000),
]

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  PASS  " if cond else "  FAIL  ") + name + ("" if cond else "  → " + str(detail)[:400]))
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


def get_path(d, path):
    cur = d
    for k in path.split("."):
        if cur is None:
            return None
        cur = cur.get(k) if isinstance(cur, dict) else None
    return cur


def main():
    srv, port = start_server()
    url = "http://127.0.0.1:%d/index.html" % port
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        page.wait_for_function("() => !!(window.BabyCalc && window.BabyCalc.compute)")
        check("app.js 로드 · 오류 0건", len(errs) == 0, errs)

        for idx, case in enumerate(CASES, 1):
            js = page.evaluate("(c) => window.BabyCalc.compute(c)", case)
            py = py_compute(case)
            label = "#%02d %s %s-%s rank%s %s %s" % (
                idx, case.get("timing"), case.get("birthYear", ""), case.get("birthMonth"),
                case.get("rank"), case.get("region"), case.get("care"))

            ok = True
            detail = []
            if js["year2027"]["total"] != py["year_total"]:
                ok = False
                detail.append("year total js=%s py=%s" % (js["year2027"]["total"], py["year_total"]))
            if js["lifetime"]["total"] != py["life_total"]:
                ok = False
                detail.append("life total js=%s py=%s" % (js["lifetime"]["total"], py["life_total"]))

            js_year = {l["key"]: l["amount"] for l in js["year2027"]["lines"]}
            for k, v in py["year"].items():
                if js_year.get(k) != v:
                    ok = False
                    detail.append("year.%s js=%s py=%s" % (k, js_year.get(k), v))
            if len(js_year) != len(py["year"]):
                ok = False
                detail.append("year line keys js=%s py=%s" % (sorted(js_year), sorted(py["year"])))

            js_life = {l["key"]: l["amount"] for l in js["lifetime"]["lines"]}
            for k, v in py["life"].items():
                if js_life.get(k) != v:
                    ok = False
                    detail.append("life.%s js=%s py=%s" % (k, js_life.get(k), v))
            if len(js_life) != len(py["life"]):
                ok = False
                detail.append("life line keys js=%s py=%s" % (sorted(js_life), sorted(py["life"])))

            js_unc = {l["key"]: l.get("amount") for l in js["uncertain"]["lines"]}
            for k, v in py["uncertain"].items():
                if js_unc.get(k) != v:
                    ok = False
                    detail.append("uncertain.%s js=%s py=%s" % (k, js_unc.get(k), v))
            if len(js_unc) != len(py["uncertain"]):
                ok = False
                detail.append("uncertain keys js=%s py=%s" % (sorted(js_unc), sorted(py["uncertain"])))

            # 비교 카드
            if py["compare"] is not None:
                c = js.get("compare")
                if not c:
                    ok = False
                    detail.append("compare missing")
                else:
                    for jk, pk in (("diffTotal", "diffTotal"), ("diffFirstYear", "diffFirstYear")):
                        if c[jk] != py["compare"][pk]:
                            ok = False
                            detail.append("compare.%s js=%s py=%s" % (jk, c[jk], py["compare"][pk]))
                    if c["legacy"]["total"] != py["compare"]["legacy"] or c["next"]["total"] != py["compare"]["next"]:
                        ok = False
                        detail.append("compare totals mismatch")
            else:
                if js.get("compare") is not None:
                    ok = False
                    detail.append("compare should be null")

            # 달력 합계 = 연간 합계 (2027년 월별 항목 합)
            cal_sum = 0
            for mm in js["calendar"]:
                for it in mm["items"]:
                    cal_sum += it["amount"]
            if cal_sum != js["year2027"]["total"]:
                ok = False
                detail.append("calendar sum %s != year total %s" % (cal_sum, js["year2027"]["total"]))

            check("검산 %s" % label + (" → %s원" % format(js["year2027"]["total"], ",")), ok, "; ".join(detail))

        # 공식 예시 벤치마크
        for name, case, path, expect in BENCHMARKS:
            js = page.evaluate("(c) => window.BabyCalc.compute(c)", case)
            got = get_path({"year": {l["key"]: l["amount"] for l in js["year2027"]["lines"]},
                            "life": {l["key"]: l["amount"] for l in js["lifetime"]["lines"]},
                            "year_total": js["year2027"]["total"], "life_total": js["lifetime"]["total"]}, path)
            check("공식 대조: " + name, got == expect, "got=%s expect=%s" % (got, expect))

        browser.close()
    srv.shutdown()

    passed = sum(1 for _, ok, _ in results if ok)
    print("\n=== 결과: %d / %d 통과 ===" % (passed, len(results)))
    if passed != len(results):
        sys.exit(1)


if __name__ == "__main__":
    main()
