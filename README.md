# 👶 2027 출산·육아 지원금 계산기 — 아이맞이지원금 · 아동기본수당 · 월별 입금 달력

예비부모·영유아 가정을 위한 **무료 정적 웹앱**(GitHub Pages 배포용)입니다.
외부 API·CDN·폰트·광고 스크립트·유료 요소 **0원**, 바닐라 HTML/CSS/JS만으로 동작하고
모든 기록은 브라우저 `localStorage` 키 **`baby_benefit_2027_v1`** 에만 저장됩니다.

- 저장소: **`foreverha13-hub/baby-benefit-2027`** (Public) → GitHub Pages `main` / `/ (root)`
- 라이브: **https://foreverha13-hub.github.io/baby-benefit-2027/**
- 기준일: **2026-12-26** · 쿠팡 파트너스 ID: `AF6274004`

---

## 1. 화면 구성 (4탭)

| 탭 | 내용 |
|---|---|
| 🧮 **지원금 계산기** | 출생 시기(2027년생 / 예비 임신 / 2026년생 / 기존 아동 2017~2025년생) · 출생 연월 · 자녀 순위(첫째·둘째·셋째+) · 거주 지역(일반/우대) · 양육 형태(가정양육/어린이집) · (선택) 2027년 혼인신고 여부 · 가구 소득 구간. 결과: **2027년 한 해 예상 수령액** 상세, **0~12세 누적 예상(확정·예산확정 항목만)**, **합계에서 뺀 미확정·예정 항목**, **2026년생 vs 2027년생 비교 카드**, **결과 텍스트 복사(카카오톡 공유용)** |
| 📅 **월별 입금 달력** | 2027년 1월~12월 월별 입금 예상 카드(아동기본수당·가정보육 가산금·아이맞이지원금 분기 회차·1~6월 출생아 정산 이벤트·현행 아동수당/부모급여) + 놓치면 안 되는 일정 타임라인(60일 기한·2027.1.21 자동지급·2027.7.1 개편 시행·하반기 자립펀드) |
| ✅ **준비 체크리스트** | 5단계 22항목(임신 중 → 출산 직후 → 60일 이내 → 2027년 7월 정산 → 하반기 펀드), 진행률 바, `localStorage` 저장·새로고침 유지·초기화, 공식 신청처 링크 6개(복지로·정부24·아이사랑·보건복지부·인구전략위원회·국가법령정보센터) |
| 📋 **준비물 · 제도 요약** | 대가성 문구 + 쿠팡 파트너스 링크 4종(+아기띠 추가 1종), 제도별 `확정 / 예산 확정·법안 통과 전 / 예정·공고 전` 상태표, 경계 케이스 FAQ 10종, 무료 웹앱 4종 크로스링크 + 래피드 3종(BzIF7·7Svqd·Ig5kh) + 7호 kit 판매 카드(19,000원), 추후 애드센스 자리 주석(`<!-- ADSENSE SLOT -->`) |

공통

- 모바일 퍼스트(390px 1열) → 640px 2열 → 960px+ 데스크톱 2단 결과 그리드, 달력 3열.
- 탭 바 상단 고정, 키보드 ←/→ 로 탭 이동, 터치 영역 44px 이상.
- 계산기 입력값·체크리스트 모두 `baby_benefit_2027_v1` 하나에 저장(새로고침 후 유지).

### 안내 문구 (상단·결과·푸터에 표시)

> 이 앱은 정부 기관이 아니며 신청을 대신하지 않습니다. 2026-12-26 기준 공개 자료로 계산한 참고값이며, 소득·재산·지자체 조례·법안 통과 결과에 따라 실제 금액과 자격이 달라질 수 있습니다.

2027년 개편 급여(아이맞이지원금·아동기본수당·가정보육 가산금)는 **예산 확정 · 법안 통과 전** 배지로 표시하고, 미확정 항목(우리아이자립펀드·혼인지원금·1~6월 가산금 소급분)은 합계에서 완전히 분리합니다.

---

## 2. 계산 규칙 (요약 · 자세한 출처는 `POLICY_SOURCES.md`)

| 항목 | 규칙 | 상태 |
|---|---|---|
| 아이맞이지원금 | 2027.1.1 이후 출생아 · 첫째 1,000 / 둘째 1,200 / 셋째+ 1,500만 원 + 우대지역 500만 원 · 출생월부터 3개월 간격 4회 · 회당 = 총액÷4 | 예산 확정 · 법안 통과 전 |
| 아동기본수당 | 2027.1.1 이후 출생아 · 월 20만(우대 30만) = 현금 10만 + 지역사랑상품권 등 10만 · 0~12세 156개월 | 예산 확정 · 법안 통과 전 |
| 가정보육 가산금 | 0~1세 가정양육 · 월 30만 원(현금) × 24개월 | 예산 확정 · 법안 통과 전 |
| 1~6월 출생아 정산 | 상반기 현행 급여(아동수당·부모급여·첫만남이용권) 우선 지급 → 7월 이후 **아동기본수당 차액** = (아동기본수당−받은 아동수당)×개월, **아이맞이지원금 정산분** = 남은 회차 몫 − max(0, 받은 부모급여+첫만남 − 상반기 몫) | 예산 확정 · 법안 통과 전 |
| 현행 아동수당 | 2027년 만 10세 미만 월 10만 원(우대 11만) · 매월 25일 · 2017년생 특례 12개월 · 2018년 이후 12개월 · 2016년 이전 대상 아님 | 확정 |
| 부모급여 | 0세 월 100만 / 1세 월 50만 원 · 어린이집 이용 시 2026년 보육료(0세 58.4만/1세 51.5만) 차감 가정 | 확정 |
| 첫만남이용권 | 첫째 200만 / 둘째 이상 300만 원 (바우처) | 확정 |
| 우리아이자립펀드 | 소득 구간별 연 120만(50% 이하)·100만 매칭(50~150%) × 19년 · 비과세 | 예정 · 공고 전 (합계 제외) |
| 혼인지원금 | 2027.1.1 이후 혼인신고 부부 100만 원(1인 50만) | 예산 확정 · 법안 통과 전 (합계 제외) |

**검산 기준 예시** (2027년 1월생 · 첫째 · 일반지역 · 가정양육)

- 2027년 한 해 = 아동수당 60만 + 부모급여 600만 + 첫만남이용권 200만 + 아동기본수당 차액 60만 + 아동기본수당 120만 + 가정보육 가산금 180만 + 아이맞이지원금 정산분 200만 = **1,420만 원**
- 0~12세 누적 = 아이맞이지원금 1,000만 + 아동기본수당 3,120만 + 가정보육 가산금 720만 = **4,840만 원** (우대 셋째+ 7,400만 / 어린이집 첫째 4,120만)

---

## 3. 파일 구조

```
baby-benefit-2027-webapp/
├── index.html          # 4탭 화면 뼈대 · 준비물 카드 · 상태표 · FAQ · 푸터
├── styles.css          # 크림(#FFF8F0)·소프트 피치·세이지 그린(#5E8B6E)·다크 슬레이트 테마
├── app.js              # 정책 수치(CFG) · compute() · 달력/타임라인 · 체크리스트 · 복사 · localStorage
├── POLICY_SOURCES.md   # 2027 정책 사실 검증 노트(출처 URL·기준일·상태·미확정 목록·키트 재사용 메모)
├── coupang_links.json  # 쿠팡 파트너스(AF6274004) 단축 링크 5종 + 검증·제한 상품 기록
├── tests/
│   ├── verify_calc.py  # Python 독립 검산(45 케이스 + 공식 예시 11개 = 57 체크)
│   ├── e2e_verify.py   # Playwright Chromium E2E (121 체크 · 스크린샷 4장)
│   └── live_verify.py  # 배포 후 라이브 URL 검증(HTTP 200 · 콘솔/외부요청 0 · 계산 · 링크)
├── preview/
│   ├── mobile_calc.png · mobile_calendar.png · mobile_checklist.png · desktop_calc.png
├── live_mobile.png · live_desktop.png   # 라이브 배포 후 캡처
├── .nojekyll
└── README.md
```

`localStorage` 저장 형태(`baby_benefit_2027_v1`) — JSON:

```json
{
  "v": 1,
  "input": { "timing": "y2027", "birthMonth": 1, "birthYear": 2018, "rank": 1,
             "region": "basic", "care": "home", "married2027": false, "income": "unknown" },
  "checklist": { "p1": true, "b1": true },
  "savedAt": "2026-12-26T19:30:00.000Z"
}
```

---

## 4. 검증

```
# Python 독립 검산 (57/57)
LD_LIBRARY_PATH=/workspace/.syslibs/usr/lib/x86_64-linux-gnu:/workspace/.syslibs/lib/x86_64-linux-gnu \
PYTHONPATH=/workspace/.pylib python3 tests/verify_calc.py

# Playwright E2E (120/120 · 미리보기 스크린샷 4장 생성)
LD_LIBRARY_PATH=... PYTHONPATH=/workspace/.pylib python3 tests/e2e_verify.py

# 라이브 검증 (배포 후)
LD_LIBRARY_PATH=... PYTHONPATH=/workspace/.pylib python3 tests/live_verify.py
```

- `verify_calc.py`: Python으로 규칙을 따로 구현해 `window.BabyCalc.compute()` 결과와 원(1원) 단위 대조 + 보건복지부·인구전략위원회 공개 예시 11개 대조 + 달력 합계 = 연간 합계 확인.
- **결과(2026-12-26)**: `verify_calc.py` **57/57** · `e2e_verify.py` **121/121** · `live_verify.py` **39/39** (7호 키트 판매 카드 Ig5kh 연동 후).
- `e2e_verify.py`: 모바일(390×844)·데스크톱(1280×800) 4탭 전환, 조건 변경 즉시 재계산, 체크리스트 저장·새로고침 유지·초기화, 공유 복사, 쿠팡 링크 형식·`lptag=AF6274004`, 대가성 문구, 크로스링크·허용 목록 밖 URL 0건, 과장·보장 문구 0건, 콘솔/페이지 오류 0, 외부 CDN 요청 0, 가로 넘침 없음.

---

## 5. 수익화 · 링크

**쿠팡 파트너스 (`AF6274004`) — 대가성 문구: “이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.”**

| 슬롯 | 유형 | 단축 링크 | 비고 |
|---|---|---|---|
| ① 아기 물티슈 | 상품 | https://link.coupang.com/a/jNjIpRKLWC | 코멧 워터 99.7% 아기물티슈 10팩 100매 · 10,180원(2026-12-26) |
| ② 기저귀 | 검색 | https://link.coupang.com/a/jNk3AB7Grk | 브랜드 기저귀는 개별 링크 생성 제한 → 검색 결과 |
| ③ 젖병·소독 | 검색 | https://link.coupang.com/a/jNk6S28NGK | 젖병 소독기 검색 결과 |
| ④ 체온계 | 검색 | https://link.coupang.com/a/jNk9L0ePRY | 아기 체온계 검색 결과 |
| ➕ 아기띠 | 검색 | https://link.coupang.com/a/jNlbQF3OFM | 아기띠 검색 결과 |

- 5종 모두 HTTP 200 “Deeplink Redirect” 페이지의 이동 대상에 `lptag=AF6274004` 포함 확인(2026-12-26 19:15 KST).
- 브랜드 상품(하기스·팸퍼스·마미포코·유팡·에르고베이비·브라운·휴비딕)은 “판매자의 요청에 따라 파트너스 링크 생성이 제한된 상품”으로 나와, `간편 링크 만들기`로 검색 결과 URL을 변환했습니다(상세 기록 `coupang_links.json`).

**크로스링크(실제 URL만)**

- 연말정산·2027 실수령액 계산기 `https://foreverha13-hub.github.io/salary-tax-calc/`
- 2027 PSST 사업계획서 작성기 `https://foreverha13-hub.github.io/business-plan-psst/`
- 건강·제철 밥상 `https://foreverha13-hub.github.io/seasonal-table/`
- 포켓몬 카드 시세 도감 `https://foreverha13-hub.github.io/pokemon-card-price-Public-/`
- 래피드: N잡 부업 정산·마진 엑셀 `https://www.latpeed.com/products/BzIF7` · AI 프롬프트 100선 `https://www.latpeed.com/products/7Svqd` · **7호 키트(2027 출산 지원금 실전 가이드 엑셀 키트, 19,000원) `https://www.latpeed.com/products/Ig5kh`**
- 7호 키트는 2026-12-26 래피드 `AI 머니노트`에 판매 등록 완료 → “출시 예정” 슬롯을 실제 판매 카드(19,000원)로 교체 (크몽 #996435 승인 전)
- AdSense: `index.html` 의 `<!-- ADSENSE SLOT -->` 주석 자리

---

## 6. 배포 (2026-12-26 완료)

- 저장소: `https://github.com/foreverha13-hub/baby-benefit-2027` (Public) · 사용자가 생성 → Pickle GitHub 앱 설치(settings/installations/196019681)에 저장소 추가(총 5개: 기존 4개 + baby-benefit-2027) → `git push -u origin main`
- Pages: `gh api -X POST …/pages` 는 `403 Resource not accessible by integration`(Pickle 앱 토큰에 Pages 권한 없음) → 브라우저로 저장소 `Settings → Pages → Branch: main / (root) → Save` 로 켰음
- 배포 run: **`51934132322`** (`pages build and deployment`, completed / success, 커밋 `0a5db2b`)
- 라이브: **https://foreverha13-hub.github.io/baby-benefit-2027/** HTTP 200 · `tests/live_verify.py` **39/39** 통과 (2026-12-26 7호 키트 판매 카드 Ig5kh 연동 배포 후) · `live_mobile.png` · `live_desktop.png`

향후 수정 뒤에는 `git push` 만 하면 Pages 가 자동 재배포된다.

---

## 7. 주의·면책

- 정부 기관이 아니며 신청을 대신하지 않습니다. 법률·세무 자문이 아닙니다.
- 2027년 개편 급여는 **예산 확정 · 법안 통과 전**이며, 회차별 금액·지급일·우대지역 명단·가정보육 가산금 소급 여부 등은 미발표입니다(`POLICY_SOURCES.md` §3).
- 2027년 보육료 단가(0세반·1세반)는 2026년 단가로 가정했고, 현행 가정양육수당은 계산에서 제외했습니다.
- 기준일 이후 변경 사항은 `POLICY_SOURCES.md` §4의 재검증 체크리스트로 확인한다.
