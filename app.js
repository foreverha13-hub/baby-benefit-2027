/* =========================================================================
   2027 출산·육아 지원금 계산기 — app.js
   · 순수 바닐라 JS. 외부 API·CDN·요청 없음. 모든 계산은 브라우저 안에서만.
   · 기준일: 2026-12-26 (보건복지부·기획재정부·금융위원회·성평등가족부·법제처 공개 자료)
   · localStorage 키: baby_benefit_2027_v1
   ========================================================================= */
(function () {
  'use strict';

  var SOURCE_DATE = '2026-12-26';
  var LS_KEY = 'baby_benefit_2027_v1';

  /* -----------------------------------------------------------------------
     제도 상태 배지 — 2026-12-26 기준
     confirmed : 공포된 법령·현행 제도
     budget    : 예산은 확정됐지만 근거 법안이 국회 본회의·공포 전
     passed    : 국회 통과·공포 전 (정의만 두고 현재 해당 항목 없음)
     planned   : 시행 예정·공고 전 (세부 기준 미발표)
     ----------------------------------------------------------------------- */
  var STATUS = {
    confirmed: { id: 'confirmed', label: '확정', cls: 'b-confirmed' },
    budget: { id: 'budget', label: '예산 확정 · 법안 통과 전', cls: 'b-budget' },
    passed: { id: 'passed', label: '국회 통과 · 공포 전', cls: 'b-passed' },
    planned: { id: 'planned', label: '예정 · 공고 전', cls: 'b-planned' }
  };

  /* -----------------------------------------------------------------------
     수치 상수 (원)
     ----------------------------------------------------------------------- */
  var CFG = {
    sourceDate: SOURCE_DATE,

    // 아이맞이지원금 (기본지역) — 첫째/둘째/셋째 이상
    rank2027: { 1: 10000000, 2: 12000000, 3: 15000000 },
    preferredAdd: 5000000,              // 우대지역 추가

    // 아동기본수당 (월)
    childBasic: { basic: 200000, preferred: 300000 },
    homeAdd: 300000,                    // 0~1세 가정보육 가산금 (월, 현금)

    // 현행(2026년까지 출생아) 제도
    oldAllowance: { basic: 100000, preferred: 110000 },        // 아동수당 월 (수도권 / 인구감소지역 등 +1만)
    oldFirstMeeting: { 1: 2000000, 2: 3000000, 3: 3000000 },   // 첫만남이용권
    parentBenefit0: 1000000,            // 부모급여 0세 월
    parentBenefit1: 500000,             // 부모급여 1세 월
    daycareFee0: 584000,                // 2026년 보육료 0세반 (부모급여에서 차감) — 참고값
    daycareFee1: 515000,                // 2026년 보육료 1세반 (참고값)

    // 기간
    childBasicMonths: 156,              // 0~12세 = 13세 생일 도래 달의 전달까지
    homeAddMonths: 24,                  // 0~1세 24개월

    // 별도·미확정
    marriageGrant: 1000000,             // 혼인지원금 부부 합계 (1인 50만)
    fund: { le50: 1200000, le100: 1000000, le150: 1000000, gt150: 0 },   // 자립펀드 연 최대 정부지원
    fundYears: 19
  };

  /* -----------------------------------------------------------------------
     금액 표기 도우미
     ----------------------------------------------------------------------- */
  function comma(n) { return Math.round(n).toLocaleString('ko-KR'); }
  function won(n) {
    n = Math.round(n);
    if (n === 0) return '0원';
    if (n % 10000 === 0) return comma(n / 10000) + '만 원';
    return comma(n) + '원';
  }
  function wonFull(n) { return comma(n) + '원'; }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }

  /* -----------------------------------------------------------------------
     순수 계산 함수 — verify_calc.py 가 window.BabyCalc.compute() 로 직접 호출
     input: { timing:'y2027'|'expecting'|'y2026'|'older', birthMonth:1..12,
              birthYear:2017..2025(older), rank:1|2|3, region:'basic'|'preferred',
              care:'home'|'daycare', married2027:boolean,
              income:'unknown'|'le50'|'le100'|'le150'|'gt150' }
     ----------------------------------------------------------------------- */
  function normalize(inp) {
    inp = inp || {};
    var timing = ['y2027', 'expecting', 'y2026', 'older'].indexOf(inp.timing) >= 0 ? inp.timing : 'y2027';
    var rank = [1, 2, 3].indexOf(Number(inp.rank)) >= 0 ? Number(inp.rank) : 1;
    var region = inp.region === 'preferred' ? 'preferred' : 'basic';
    var care = inp.care === 'daycare' ? 'daycare' : 'home';
    var birthMonth = clamp(Number(inp.birthMonth) || 1, 1, 12);
    var birthYear = clamp(Number(inp.birthYear) || 2018, 2010, 2026);
    var income = ['unknown', 'le50', 'le100', 'le150', 'gt150'].indexOf(inp.income) >= 0 ? inp.income : 'unknown';
    return {
      timing: timing, birthMonth: birthMonth, birthYear: birthYear, rank: rank,
      region: region, care: care, married2027: !!inp.married2027, income: income,
      mode: timing === 'y2026' ? 'legacy' : (timing === 'older' ? 'oldchild' : 'new')
    };
  }

  function compute(rawInput) {
    var inp = normalize(rawInput);
    var out = {
      input: inp,
      mode: inp.mode,
      sourceDate: SOURCE_DATE,
      year2027: { total: 0, lines: [] },
      lifetime: { total: 0, lines: [] },
      uncertain: { total: 0, lines: [] },
      compare: null,
      calendar: [],
      timeline: [],
      headline: '',
      summary: ''
    };

    if (inp.mode === 'new') computeNew(inp, out);
    else if (inp.mode === 'legacy') computeLegacy(inp, out);
    else computeOldChild(inp, out);

    // 별도·미확정 항목 (합계 제외)
    addUncertain(inp, out);
    return out;
  }

  /* ---------- 2027년 1월 1일 이후 출생 (새 제도) ---------- */
  function computeNew(inp, out) {
    var m = inp.birthMonth;
    var rank = inp.rank;
    var region = inp.region;
    var care = inp.care;

    var rankTotal = CFG.rank2027[rank] + (region === 'preferred' ? CFG.preferredAdd : 0);
    var qAmt = rankTotal / 4;
    var monthly = CFG.childBasic[region];
    var oldAllow = CFG.oldAllowance[region];
    var firstMeeting = CFG.oldFirstMeeting[rank];

    // 아이맞이지원금 분기 지급월 (2027년 1월을 1로 본 월 번호, 13 = 2028년 1월)
    var quarters = [0, 3, 6, 9].map(function (k) { return m + k; });
    var q2027 = 0, qEarly = 0;
    quarters.forEach(function (q) { if (q <= 12) q2027++; if (q <= 6) qEarly++; });
    var qLate = 4 - qEarly;

    var aidIn2027, settle = 0, earlyOld = 0, excess = 0;
    var earlyAllow = 0, earlyParent = 0, earlyFirst = 0;

    if (m >= 7) {
      aidIn2027 = q2027 * qAmt;
    } else {
      // 1~6월 출생: 상반기는 현행 급여 우선 지급 → 7월 이후 차액 정산
      earlyAllow = (7 - m) * oldAllow;
      earlyParent = (7 - m) * CFG.parentBenefit0;   // 출생월~6월은 모두 생후 12개월 미만(0세)
      earlyFirst = firstMeeting;
      // 아이맞이지원금 정산은 부모급여·첫만남이용권만 차감한다(아동수당은 아동기본수당 정산에서 차감)
      earlyOld = earlyParent + earlyFirst;
      var earlyQuota = qEarly * qAmt;
      excess = Math.max(0, earlyOld - earlyQuota);
      settle = qLate * qAmt - excess;
      aidIn2027 = settle;
    }

    var basicIn2027, basicRetro = 0, basicMonths2027;
    if (m >= 7) {
      basicMonths2027 = 13 - m;
      basicIn2027 = basicMonths2027 * monthly;
    } else {
      basicMonths2027 = 6;                                  // 7~12월 정기 지급분
      basicRetro = (7 - m) * (monthly - oldAllow);           // 7월 지급 시 1~6월 차액
      basicIn2027 = basicMonths2027 * monthly + basicRetro;
    }

    var homeIn2027 = 0, homeRetroPossible = 0;
    if (care === 'home') {
      if (m >= 7) homeIn2027 = (13 - m) * CFG.homeAdd;
      else {
        homeIn2027 = 6 * CFG.homeAdd;                        // 7~12월 확정분
        homeRetroPossible = (7 - m) * CFG.homeAdd;           // 1~6월 소급 여부 미발표
      }
    }

    // 2027년 한 해
    var y = out.year2027;
    if (m <= 6) {
      y.lines.push({ key: 'earlyAllow', name: '아동수당 (1~6월 현행)', amount: earlyAllow, status: 'confirmed',
        note: '월 ' + won(oldAllow) + ' × ' + (7 - m) + '개월' });
      y.lines.push({ key: 'earlyParent', name: '부모급여 (1~6월 현행)', amount: earlyParent, status: 'confirmed',
        note: '0세 월 100만 원 × ' + (7 - m) + '개월' + (care === 'daycare' ? ' · 어린이집 이용 시 보육료 차감 방식은 자료에 미명시' : '') });
      y.lines.push({ key: 'earlyFirst', name: '첫만남이용권 (현행)', amount: earlyFirst, status: 'confirmed',
        note: (rank === 1 ? '첫째' : rank === 2 ? '둘째' : '셋째 이상') + ' · 바우처 1회' });
      y.lines.push({ key: 'basicRetro', name: '아동기본수당 1~6월 차액 (7월 정산)', amount: basicRetro, status: 'budget',
        note: '(월 ' + won(monthly) + ' − 아동수당 ' + won(oldAllow) + ') × ' + (7 - m) + '개월' });
    }
    y.lines.push({ key: 'basic', name: '아동기본수당 (정기 지급분)', amount: basicMonths2027 * monthly, status: 'budget',
      note: '월 ' + won(monthly) + ' (현금 ' + won(monthly / 2) + ' + 지역사랑상품권 등 ' + won(monthly / 2) + ') × ' + basicMonths2027 + '개월' });
    if (care === 'home') {
      y.lines.push({ key: 'homeAdd', name: '가정보육 가산금', amount: homeIn2027, status: 'budget',
        note: '0~1세 가정양육 월 30만 원(현금) × ' + (m >= 7 ? (13 - m) : 6) + '개월' + (m <= 6 ? ' · 1~6월분 소급은 미발표' : '') });
    }
    if (m >= 7) {
      y.lines.push({ key: 'aid', name: '아이맞이지원금', amount: aidIn2027, status: 'budget',
        note: won(qAmt) + ' × ' + q2027 + '회 (2027년 안에 지급되는 회차)' });
    } else {
      y.lines.push({ key: 'aid', name: '아이맞이지원금 정산분 (7월 이후)', amount: settle, status: 'budget',
        note: '남은 ' + qLate + '회 몫 ' + won(qLate * qAmt) + ' − 초과 수령 ' + won(excess) + ' / 입금일·분할 여부 미발표' });
    }
    y.total = y.lines.reduce(function (s, l) { return s + l.amount; }, 0);

    // 0~12세 누적 (확정·예산확정 합계)
    var lt = out.lifetime;
    lt.lines.push({ key: 'aidTotal', name: '아이맞이지원금 (출생 후 1년, 분기 4회)', amount: rankTotal, status: 'budget',
      note: won(qAmt) + ' × 4회 · 우대지역 +500만 원 포함' });
    lt.lines.push({ key: 'basicTotal', name: '아동기본수당 (0~12세, 156개월)', amount: CFG.childBasicMonths * monthly, status: 'budget',
      note: '월 ' + won(monthly) + ' × 156개월 (13세 생일 도래 달의 전달까지)' });
    if (care === 'home') {
      lt.lines.push({ key: 'homeTotal', name: '가정보육 가산금 (0~1세, 24개월)', amount: CFG.homeAddMonths * CFG.homeAdd, status: 'budget',
        note: '월 30만 원 × 24개월 (어린이집 이용 시 미지급)' });
    }
    lt.total = lt.lines.reduce(function (s, l) { return s + l.amount; }, 0);
    lt.months = { basic: CFG.childBasicMonths, home: care === 'home' ? CFG.homeAddMonths : 0 };
    lt.rankTotal = rankTotal;
    lt.qAmt = qAmt;
    lt.monthly = monthly;

    // 비교 카드용 값
    out.compare = buildCompare(inp);

    out.headline = (inp.timing === 'expecting' ? '출산 예정 ' : '') + '2027년 ' + m + '월 출생 · ' +
      rankName(rank) + ' · ' + regionName(region) + ' · ' + careName(care);
    out.summary = summarize(inp, out);

    // 달력
    out.calendar = buildCalendarNew(inp, { qAmt: qAmt, qEarly: qEarly, qLate: qLate, settle: settle, excess: excess,
      basicRetro: basicRetro, monthly: monthly, oldAllow: oldAllow, q2027: q2027, quarters: quarters });
    out.timeline = buildTimelineNew(inp, out);
  }

  /* ---------- 2026년생 (현행 제도 유지) ---------- */
  function computeLegacy(inp, out) {
    var m = inp.birthMonth;
    var region = inp.region;
    var care = inp.care;
    var oldAllow = CFG.oldAllowance[region];

    // 2027년 1월 기준 개월 나이 = 13 − m
    var count0 = clamp(m - 1, 0, 12);       // 2027년 안에 0세(0~11개월)인 달 수
    var count1 = 12 - count0;               // 1세(12~23개월)

    var parent0 = care === 'home' ? CFG.parentBenefit0 : Math.max(0, CFG.parentBenefit0 - CFG.daycareFee0);
    var parent1 = care === 'home' ? CFG.parentBenefit1 : Math.max(0, CFG.parentBenefit1 - CFG.daycareFee1);

    var allow2027 = 12 * oldAllow;
    var parent2027 = count0 * parent0 + count1 * parent1;

    var y = out.year2027;
    y.lines.push({ key: 'allow', name: '아동수당 (2027년, 만 10세 미만)', amount: allow2027, status: 'confirmed',
      note: '월 ' + won(oldAllow) + ' × 12개월 (2026년생은 2027년 만 10세 미만)' });
    y.lines.push({ key: 'parent', name: '부모급여', amount: parent2027, status: 'confirmed',
      note: '0세 ' + won(parent0) + ' × ' + count0 + '개월 + 1세 ' + won(parent1) + ' × ' + count1 + '개월' +
        (care === 'daycare' ? ' (어린이집 이용: 2026년 보육료 단가 차감 가정)' : '') });
    y.total = allow2027 + parent2027;

    // 0~12세 누적 (출생~)
    var firstMeeting = CFG.oldFirstMeeting[inp.rank];
    var pb0 = care === 'home' ? CFG.parentBenefit0 : Math.max(0, CFG.parentBenefit0 - CFG.daycareFee0);
    var pb1 = care === 'home' ? CFG.parentBenefit1 : Math.max(0, CFG.parentBenefit1 - CFG.daycareFee1);
    var lt = out.lifetime;
    lt.lines.push({ key: 'firstMeeting', name: '첫만남이용권 (출생 시 1회)', amount: firstMeeting, status: 'confirmed', note: '바우처' });
    lt.lines.push({ key: 'parentTotal', name: '부모급여 (0~1세, 24개월)', amount: 12 * pb0 + 12 * pb1, status: 'confirmed',
      note: '0세 월 ' + won(pb0) + ' × 12 + 1세 월 ' + won(pb1) + ' × 12' + (care === 'daycare' ? ' (보육료 차감 가정)' : '') });
    lt.lines.push({ key: 'allowTotal', name: '아동수당 (0~12세, 156개월)', amount: CFG.childBasicMonths * oldAllow, status: 'confirmed',
      note: '월 ' + won(oldAllow) + ' × 156개월 (2028~2030년 만 11→13세 확대 확정)' });
    lt.total = lt.lines.reduce(function (s, l) { return s + l.amount; }, 0);
    lt.months = { basic: CFG.childBasicMonths, home: 0 };
    lt.rankTotal = firstMeeting;
    lt.qAmt = 0;
    lt.monthly = oldAllow;

    out.compare = buildCompare(inp);
    out.headline = '2026년 ' + m + '월 출생 · ' + rankName(inp.rank) + ' · ' + regionName(region) + ' · ' + careName(care);
    out.summary = summarize(inp, out);

    out.calendar = buildCalendarLegacy(inp, { count0: count0, count1: count1, parent0: parent0, parent1: parent1, oldAllow: oldAllow });
    out.timeline = [
      { date: '2027년 내내', title: '현행 제도 유지', text: '2026년 12월 31일 이전 출생아는 종전 규정(아동수당·부모급여·첫만남이용권)이 그대로 적용됩니다.' },
      { date: '2027.1.1~', title: '아동수당 만 10세 미만 확대', text: '2026년 4월 만 9세 미만 → 2027년 만 10세 미만. 이미 받는 아이는 별도 신청 없이 반영됩니다.' },
      { date: '매월 25일', title: '아동수당·부모급여 지급일', text: '25일이 토요일·공휴일이면 그 전날 지급됩니다.' }
    ];
  }

  /* ---------- 기존 아동 (2017~2025년생, 현행 아동수당) ---------- */
  function computeOldChild(inp, out) {
    var y = inp.birthYear;
    var m = inp.birthMonth;
    var region = inp.region;
    var oldAllow = CFG.oldAllowance[region];

    // 2027년 대상: 2017년생(부칙 특례 12개월) · 2018년 이후(만 10세 미만) · 2016년 이전은 대상 아님
    var eligible = y >= 2017;
    var months2027 = eligible ? 12 : 0;

    // 13세 생일 도래 달의 전달까지 남은 개월 (2027년 1월부터)
    var remainMonths = 0;
    if (y >= 2017) remainMonths = ((y + 13) - 2027) * 12 + (m - 1);
    if (remainMonths < 0) remainMonths = 0;

    var allow2027 = months2027 * oldAllow;
    var remainTotal = remainMonths * oldAllow;

    var yr = out.year2027;
    if (eligible) {
      yr.lines.push({ key: 'allow', name: '아동수당 (2027년)', amount: allow2027, status: 'confirmed',
        note: '월 ' + won(oldAllow) + ' × 12개월' + (y === 2017 ? ' (2017년생 특례: 1~12월분 모두)' : ' (2027년 만 10세 미만)') });
    } else {
      yr.lines.push({ key: 'none', name: '2027년 아동수당 대상 아님', amount: 0, status: 'confirmed',
        note: y + '년생은 2026년까지 지급 대상 연령(만 10세 미만)을 지났습니다' });
    }
    yr.total = allow2027;

    var lt = out.lifetime;
    if (eligible) {
      lt.lines.push({ key: 'allowRemain', name: '앞으로 받을 아동수당 (2027년~13세 생일 전달)', amount: remainTotal, status: 'confirmed',
        note: '월 ' + won(oldAllow) + ' × ' + remainMonths + '개월 (13세 생일 도래 달의 전달까지)' });
    } else {
      lt.lines.push({ key: 'none', name: '남은 아동수당 없음', amount: 0, status: 'confirmed', note: '현행법상 대상 연령을 지났습니다' });
    }
    lt.total = remainTotal;
    lt.months = { basic: remainMonths, home: 0 };
    lt.rankTotal = 0;
    lt.qAmt = 0;
    lt.monthly = oldAllow;

    out.compare = null;
    out.headline = y + '년 ' + m + '월생 · ' + regionName(region);
    out.summary = summarize(inp, out);

    out.calendar = buildCalendarOldChild(inp, { oldAllow: oldAllow, eligible: eligible });
    out.timeline = [
      { date: '2027년 내내', title: '아동수당 매월 25일 지급', text: eligible ? '2027년 지급 대상입니다. 25일이 토요일·공휴일이면 그 전날 지급됩니다.' : '2027년에는 지급 대상이 아닙니다.' },
      { date: '2028~2030년', title: '지급 연령 단계 확대 (확정)', text: '2028년 만 11세 미만 → 2029년 만 12세 미만 → 2030년 만 13세 미만. 13세 생일 도래 달의 전달까지 받습니다.' },
      { date: '2027.1.1~', title: '2027년 1월 1일 이후 출생아만 새 제도', text: '아이맞이지원금·아동기본수당은 2027년 1월 1일 이후 출생아부터 적용되어, 이미 태어난 아이는 아동수당이 계속됩니다.' }
    ];
  }

  /* ---------- 별도·미확정 항목 (합계 제외) ---------- */
  function addUncertain(inp, out) {
    var u = out.uncertain;
    var fundAmt = CFG.fund[inp.income] * CFG.fundYears;
    var fundText;
    if (inp.income === 'unknown') {
      fundText = '소득 구간에 따라 연 0~120만 원 (최대 ' + won(CFG.fund.le50 * CFG.fundYears) + ')';
      fundAmt = null;
    } else if (inp.income === 'gt150') {
      fundText = '중위 150% 초과 — 정부지원 없음 (자율 납입 연 200만 원, 비과세는 적용)';
    } else {
      fundText = '연 최대 ' + won(CFG.fund[inp.income]) + ' × 19년 = ' + won(CFG.fund[inp.income] * CFG.fundYears) + ' (원금 기준, 운용수익 제외)';
    }
    u.lines.push({ key: 'fund', name: '우리아이자립펀드 정부지원', amount: fundAmt, amountText: fundText, status: 'planned',
      note: '2027년 하반기 출시 예정 · 2026년 9월 이후 출생·중위소득 150% 이하 · 만 18세 미만 가입(소득 무관) · 이자·배당 비과세' });

    if (inp.married2027) {
      u.lines.push({ key: 'marriage', name: '혼인지원금', amount: CFG.marriageGrant, amountText: won(CFG.marriageGrant) + ' (부부 합계 · 1인 50만 원)', status: 'budget',
        note: '2027.1.1 이후 혼인신고 부부 · 소득·연령 무관 · 2027년 하반기 신청·지급 예정 · 근거 법안(건강가정기본법 개정안) 국회 심사 중' });
    }
    if (out.mode === 'new' && inp.birthMonth <= 6 && inp.care === 'home') {
      u.lines.push({ key: 'homeRetro', name: '가정보육 가산금 1~6월분 소급(가능성)', amount: (7 - inp.birthMonth) * CFG.homeAdd,
        amountText: won((7 - inp.birthMonth) * CFG.homeAdd) + ' (' + (7 - inp.birthMonth) + '개월분)', status: 'planned',
        note: '2026-12-03 개편방안에 소급 여부가 적히지 않아 미발표 — 반영되면 위 2027년 합계에 더해집니다' });
    }
  }

  /* ---------- 2026년생 vs 2027년생 비교 ---------- */
  function buildCompare(inp) {
    var rank = inp.rank, region = inp.region, care = inp.care;
    var oldAllow = CFG.oldAllowance[region];
    var monthly = CFG.childBasic[region];
    var rankTotal = CFG.rank2027[rank] + (region === 'preferred' ? CFG.preferredAdd : 0);

    var legacyParent0 = care === 'home' ? CFG.parentBenefit0 : Math.max(0, CFG.parentBenefit0 - CFG.daycareFee0);
    var legacyParent1 = care === 'home' ? CFG.parentBenefit1 : Math.max(0, CFG.parentBenefit1 - CFG.daycareFee1);
    var legacy = {
      firstMeeting: CFG.oldFirstMeeting[rank],
      parentTotal: 12 * legacyParent0 + 12 * legacyParent1,
      allowanceTotal: CFG.childBasicMonths * oldAllow,
      total: 0,
      firstYear: 0
    };
    legacy.total = legacy.firstMeeting + legacy.parentTotal + legacy.allowanceTotal;
    legacy.firstYear = legacy.firstMeeting + 12 * legacyParent0 + 12 * oldAllow;

    var nw = {
      aidTotal: rankTotal,
      basicTotal: CFG.childBasicMonths * monthly,
      homeTotal: care === 'home' ? CFG.homeAddMonths * CFG.homeAdd : 0,
      total: 0,
      firstYear: 0
    };
    nw.total = nw.aidTotal + nw.basicTotal + nw.homeTotal;
    nw.firstYear = nw.aidTotal + 12 * monthly + (care === 'home' ? 12 * CFG.homeAdd : 0);

    return { legacy: legacy, next: nw, diffTotal: nw.total - legacy.total, diffFirstYear: nw.firstYear - legacy.firstYear,
      rankTotal: rankTotal, monthly: monthly };
  }

  /* ---------- 달력 (새 제도) ---------- */
  function buildCalendarNew(inp, d) {
    var m = inp.birthMonth;
    var care = inp.care;
    var monthly = d.monthly, oldAllow = d.oldAllow, qAmt = d.qAmt;
    var months = [];
    for (var j = 1; j <= 12; j++) months.push({ month: j, items: [] });

    function push(mm, item) { if (mm >= 1 && mm <= 12) months[mm - 1].items.push(item); }

    if (m >= 7) {
      for (var j = m; j <= 12; j++) {
        push(j, { kind: 'basic', name: '아동기본수당', amount: monthly,
          note: '현금 ' + won(monthly / 2) + ' + 지역사랑상품권 등 ' + won(monthly / 2) + ' · 지급일 미발표(현행 아동수당은 25일)' });
        if (care === 'home') push(j, { kind: 'home', name: '가정보육 가산금', amount: CFG.homeAdd, note: '0~1세 가정양육 · 현금' });
      }
      d.quarters.forEach(function (q) {
        if (q <= 12) push(q, { kind: 'aid', name: '아이맞이지원금 ' + (Math.round((q - m) / 3) + 1) + '회차', amount: qAmt,
          note: '분기 지급 (지급월 15일 주소 기준)' });
      });
    } else {
      for (var k = m; k <= 6; k++) {
        push(k, { kind: 'old', name: '아동수당 (현행)', amount: oldAllow, note: '2027년 6월까지는 현행 아동수당' });
        push(k, { kind: 'old', name: '부모급여 (현행)', amount: CFG.parentBenefit0,
          note: '0세 월 100만 원' + (care === 'daycare' ? ' · 어린이집 이용 시 보육료 차감 방식 미명시' : '') });
      }
      push(m, { kind: 'voucher', name: '첫만남이용권 (현행)', amount: CFG.oldFirstMeeting[inp.rank], note: '1회 · 바우처 (출생일부터 2년 사용)' });

      for (var t = 7; t <= 12; t++) {
        push(t, { kind: 'basic', name: '아동기본수당', amount: monthly,
          note: '현금 ' + won(monthly / 2) + ' + 지역사랑상품권 등 ' + won(monthly / 2) });
        if (care === 'home') push(t, { kind: 'home', name: '가정보육 가산금', amount: CFG.homeAdd, note: '0~1세 가정양육 · 현금' });
      }
      push(7, { kind: 'retro', name: '아동기본수당 1~6월 차액', amount: d.basicRetro,
        note: '(아동기본수당 − 받은 아동수당) × ' + (7 - m) + '개월 · 7월 지급 시 일괄' });
      push(7, { kind: 'aid', name: '아이맞이지원금 정산분', amount: d.settle,
        note: '남은 회차 몫에서 초과 수령 ' + won(d.excess) + ' 차감 · 7월 이후 일괄, 입금일 미발표' });
    }
    return months;
  }

  function buildCalendarLegacy(inp, d) {
    var months = [];
    for (var j = 1; j <= 12; j++) {
      var items = [];
      items.push({ kind: 'old', name: '아동수당', amount: d.oldAllow, note: '매월 25일 (주말·공휴일이면 전날)' });
      if (j <= d.count0) items.push({ kind: 'old', name: '부모급여 0세', amount: d.parent0, note: '생후 0~11개월' + (inp.care === 'daycare' ? ' · 보육료 차감 가정' : '') });
      else items.push({ kind: 'old', name: '부모급여 1세', amount: d.parent1, note: '생후 12~23개월' + (inp.care === 'daycare' && d.parent1 === 0 ? ' · 보육료로 전액 대체(현금 0원)' : '') });
      months.push({ month: j, items: items });
    }
    return months;
  }

  function buildCalendarOldChild(inp, d) {
    var months = [];
    for (var j = 1; j <= 12; j++) {
      months.push({ month: j, items: d.eligible ? [{ kind: 'old', name: '아동수당', amount: d.oldAllow, note: '매월 25일 (주말·공휴일이면 전날)' }] : [] });
    }
    return months;
  }

  /* ---------- 타임라인 (새 제도) ---------- */
  function buildTimelineNew(inp, out) {
    var m = inp.birthMonth;
    var tl = [];
    if (m === 1) {
      tl.push({ date: '출생일 + 60일', title: '⏰ 1월 1~20일 출생이면 직접 신청 기한', text: '출생일을 포함해 60일 안에 아동수당·부모급여·첫만남이용권을 신청해야 출생한 달부터 받습니다. 예) 1월 10일생 → 3월 10일까지.' });
    }
    tl.push({ date: '2027.1.21', title: '신청주의 개선 시행 (확정)', text: '1월 21일 이후 출생아는 신청서 없이 출생신고 → 지자체 안내 → "계좌 확인 동의서" 제출 → 출생한 달부터 지급.' });
    tl.push({ date: '2027.7.1', title: '아이맞이지원금·아동기본수당 개편 시행', text: m <= 6 ? '1~6월 출생아는 현행 급여를 먼저 받고 7월 이후 차액을 정산받습니다.' : '7월 1일 이후 출생아는 태어난 달부터 새 급여가 바로 적용됩니다.' });
    tl.push({ date: '매월 15일', title: '주소 기준일', text: '아동기본수당은 매월 15일, 아이맞이지원금은 분기 지급월 15일의 주민등록 주소로 일반/우대지역이 정해집니다.' });
    tl.push({ date: '2027년 하반기', title: '우리아이자립펀드 출시 예정', text: '출시 시점·상품·세부 절차는 공고 전입니다.' });
    return tl;
  }

  /* ---------- 이름표 ---------- */
  function rankName(r) { return r === 1 ? '첫째' : r === 2 ? '둘째' : '셋째 이상'; }
  function regionName(r) { return r === 'preferred' ? '우대지역' : '일반지역'; }
  function careName(c) { return c === 'daycare' ? '어린이집 이용' : '가정양육'; }

  /* ---------- 한 줄 요약 ---------- */
  function summarize(inp, out) {
    var parts = [];
    out.year2027.lines.forEach(function (l) { if (l.amount > 0) parts.push(l.name + ' ' + won(l.amount)); });
    return parts.join(' · ');
  }

  /* ---------- 공유 텍스트 ---------- */
  function shareText(out) {
    var inp = out.input;
    var lines = [];
    lines.push('👶 2027 출산·육아 지원금 예상 금액');
    lines.push('[' + (inp.timing === 'expecting' ? '출산 예정 ' : '') + (out.mode === 'oldchild' ? inp.birthYear + '년 ' + inp.birthMonth + '월생' : (inp.timing === 'y2026' ? '2026년 ' : '2027년 ') + inp.birthMonth + '월생') +
      ' · ' + rankName(inp.rank) + ' · ' + regionName(inp.region) + (out.mode === 'oldchild' ? '' : ' · ' + careName(inp.care)) + ']');
    lines.push('· 2027년 한 해 예상: ' + won(out.year2027.total));
    out.year2027.lines.forEach(function (l) { if (l.amount > 0) lines.push('  - ' + l.name + ': ' + won(l.amount)); });
    lines.push('· ' + (out.mode === 'oldchild' ? '앞으로 받을 아동수당 (~13세)' : '0~12세 누적 예상') + ': ' + won(out.lifetime.total));
    if (out.compare) {
      lines.push('· 2026년생 대비 0~12세 누적 차이: ' + (out.compare.diffTotal >= 0 ? '+' : '−') + won(Math.abs(out.compare.diffTotal)));
    }
    if (out.uncertain.lines.length) {
      lines.push('※ 합계 제외(미확정): ' + out.uncertain.lines.map(function (l) { return l.name; }).join(', '));
    }
    lines.push('※ 2026-12-26 기준 공개 자료로 계산한 참고값이며, 법안 통과·시행령·지자체 조례에 따라 달라질 수 있습니다. 정부 기관이 아닙니다.');
    lines.push('https://foreverha13-hub.github.io/baby-benefit-2027/');
    return lines.join('\n');
  }

  /* -----------------------------------------------------------------------
     아래부터는 화면(UI) — 브라우저에서만 실행
     ----------------------------------------------------------------------- */
  var hasDom = typeof document !== 'undefined' && document.getElementById;
  if (!hasDom) return;

  var state = { input: null, checklist: {} };

  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]; }); }

  function loadState() {
    var raw = null;
    try { raw = localStorage.getItem(LS_KEY); } catch (e) { raw = null; }
    var obj = null;
    if (raw) { try { obj = JSON.parse(raw); } catch (e) { obj = null; } }
    if (!obj || typeof obj !== 'object') obj = {};
    state.input = normalize(obj.input || {});
    state.checklist = (obj.checklist && typeof obj.checklist === 'object') ? obj.checklist : {};
  }

  function saveState() {
    try {
      localStorage.setItem(LS_KEY, JSON.stringify({ v: 1, input: state.input, checklist: state.checklist, savedAt: new Date().toISOString() }));
    } catch (e) { /* 저장 불가 환경은 조용히 무시 */ }
  }

  function readForm() {
    function radio(name, dflt) {
      var el = document.querySelector('input[name="' + name + '"]:checked');
      return el ? el.value : dflt;
    }
    var timing = radio('timing', 'y2027');
    var input = {
      timing: timing,
      birthMonth: Number($('birth-month').value),
      birthYear: Number($('birth-year').value),
      rank: Number(radio('rank', '1')),
      region: radio('region', 'basic'),
      care: radio('care', 'home'),
      married2027: !!$('married-2027').checked,
      income: $('income').value
    };
    return normalize(input);
  }

  function writeForm(inp) {
    document.querySelectorAll('input[name="timing"]').forEach(function (el) { el.checked = (el.value === inp.timing); });
    document.querySelectorAll('input[name="rank"]').forEach(function (el) { el.checked = (Number(el.value) === inp.rank); });
    document.querySelectorAll('input[name="region"]').forEach(function (el) { el.checked = (el.value === inp.region); });
    document.querySelectorAll('input[name="care"]').forEach(function (el) { el.checked = (el.value === inp.care); });
    $('birth-month').value = String(inp.birthMonth);
    $('birth-year').value = String(inp.birthYear);
    $('married-2027').checked = !!inp.married2027;
    $('income').value = inp.income;
    syncFieldVisibility(inp.timing);
  }

  function syncFieldVisibility(timing) {
    var isOlder = timing === 'older';
    var isLegacy = timing === 'y2026';
    $('field-birth-year').hidden = !isOlder;
    $('field-birth-month').hidden = false;
    $('label-birth').textContent = isOlder ? '출생 연월 (기존 아동)' : (isLegacy ? '출생 연월 (2026년)' : (timing === 'expecting' ? '출산 예정 연월 (2027년)' : '출생 연월 (2027년)'));
    $('hint-care').textContent = isOlder ? '기존 아동(아동수당)은 양육 형태에 따라 금액이 달라지지 않아요.' :
      (isLegacy ? '2026년생은 어린이집 이용 시 부모급여가 보육료로 차감돼요(2026년 단가 기준).' : '어린이집 이용 시 가정보육 가산금(월 30만 원)은 받지 않아요.');
  }

  function badge(st) {
    var s = STATUS[st] || STATUS.planned;
    return '<span class="badge ' + s.cls + '">' + esc(s.label) + '</span>';
  }

  function renderResult(out) {
    // 헤드라인
    $('res-headline').textContent = out.headline;
    $('res-year-total').textContent = won(out.year2027.total);
    $('res-year-sub').textContent = out.summary || '';

    // 2027년 한 해 상세
    var yh = '';
    out.year2027.lines.forEach(function (l) {
      yh += '<li class="line' + (l.amount === 0 ? ' zero' : '') + '">' +
        '<div class="line-main"><span class="line-name">' + esc(l.name) + '</span>' + badge(l.status) + '</div>' +
        '<div class="line-amt">' + won(l.amount) + '</div>' +
        '<div class="line-note">' + esc(l.note || '') + '</div></li>';
    });
    $('res-year-lines').innerHTML = yh;

    // 누적
    $('res-lifetime-total').textContent = won(out.lifetime.total);
    $('res-lifetime-title').textContent = out.mode === 'oldchild' ? '앞으로 받을 아동수당 (2027년 ~ 13세)' : '0~12세 누적 예상 (확정 · 예산확정 항목만)';
    var lh = '';
    out.lifetime.lines.forEach(function (l) {
      lh += '<li class="line' + (l.amount === 0 ? ' zero' : '') + '">' +
        '<div class="line-main"><span class="line-name">' + esc(l.name) + '</span>' + badge(l.status) + '</div>' +
        '<div class="line-amt">' + won(l.amount) + '</div>' +
        '<div class="line-note">' + esc(l.note || '') + '</div></li>';
    });
    $('res-lifetime-lines').innerHTML = lh;

    // 미확정
    var uh = '';
    out.uncertain.lines.forEach(function (l) {
      uh += '<li class="line">' +
        '<div class="line-main"><span class="line-name">' + esc(l.name) + '</span>' + badge(l.status) + '</div>' +
        '<div class="line-amt small">' + esc(l.amountText || '') + '</div>' +
        '<div class="line-note">' + esc(l.note || '') + '</div></li>';
    });
    $('res-uncertain-lines').innerHTML = uh;
    $('res-uncertain').hidden = out.uncertain.lines.length === 0;

    // 비교 카드
    var cmp = out.compare;
    if (cmp) {
      $('res-compare').hidden = false;
      var rows =
        '<tr><th scope="row">출생 첫 1년 (만 0세)</th><td>' + won(cmp.legacy.firstYear) + '</td><td>' + won(cmp.next.firstYear) + '</td>' +
        '<td class="' + (cmp.diffFirstYear >= 0 ? 'up' : 'down') + '">' + (cmp.diffFirstYear >= 0 ? '+' : '−') + won(Math.abs(cmp.diffFirstYear)) + '</td></tr>' +
        '<tr><th scope="row">출산 시 일시·첫해 지원 (첫만남 vs 아이맞이)</th><td>' + won(cmp.legacy.firstMeeting) + '</td><td>' + won(cmp.next.aidTotal) + '</td>' +
        '<td class="' + (cmp.next.aidTotal >= cmp.legacy.firstMeeting ? 'up' : 'down') + '">' + (cmp.next.aidTotal >= cmp.legacy.firstMeeting ? '+' : '−') + won(Math.abs(cmp.next.aidTotal - cmp.legacy.firstMeeting)) + '</td></tr>' +
        '<tr><th scope="row">0~1세 부모 지원 (부모급여 vs 아동기본수당+가산금)</th><td>' + won(cmp.legacy.parentTotal) + '</td><td>' + won(24 * cmp.monthly + (out.input.care === 'home' ? 24 * CFG.homeAdd : 0)) + '</td>' +
        '<td>—</td></tr>' +
        '<tr><th scope="row">0~12세 아동수당 (156개월)</th><td>' + won(cmp.legacy.allowanceTotal) + '</td><td>' + won(cmp.next.basicTotal + cmp.next.homeTotal) + '</td>' +
        '<td class="' + (cmp.next.basicTotal + cmp.next.homeTotal >= cmp.legacy.allowanceTotal ? 'up' : 'down') + '">' + (cmp.next.basicTotal + cmp.next.homeTotal >= cmp.legacy.allowanceTotal ? '+' : '−') + won(Math.abs(cmp.next.basicTotal + cmp.next.homeTotal - cmp.legacy.allowanceTotal)) + '</td></tr>' +
        '<tr class="sum"><th scope="row">0~12세 누적 합계</th><td>' + won(cmp.legacy.total) + '</td><td>' + won(cmp.next.total) + '</td>' +
        '<td class="' + (cmp.diffTotal >= 0 ? 'up' : 'down') + '">' + (cmp.diffTotal >= 0 ? '+' : '−') + won(Math.abs(cmp.diffTotal)) + '</td></tr>';
      $('res-compare-body').innerHTML = rows;
      $('res-compare-title').textContent = '2026년생 vs 2027년생 — ' + rankName(out.input.rank) + ' · ' + regionName(out.input.region) + ' · ' + careName(out.input.care);
    } else {
      $('res-compare').hidden = true;
    }
  }

  function renderCalendar(out) {
    $('cal-summary').textContent = out.headline;
    var th = '';
    out.timeline.forEach(function (t) {
      th += '<li><span class="tl-date">' + esc(t.date) + '</span><div><b>' + esc(t.title) + '</b><p>' + esc(t.text) + '</p></div></li>';
    });
    $('cal-timeline').innerHTML = th;

    var mh = '';
    out.calendar.forEach(function (mm) {
      var inner = '';
      if (!mm.items.length) inner = '<p class="cal-empty">이 달 입금 예정 없음</p>';
      mm.items.forEach(function (it) {
        inner += '<div class="cal-item k-' + it.kind + '"><div class="cal-item-top"><span class="cal-name">' + esc(it.name) + '</span><span class="cal-amt">' + won(it.amount) + '</span></div>' +
          '<div class="cal-note">' + esc(it.note || '') + '</div></div>';
      });
      mh += '<li class="cal-month"><div class="cal-mhead"><span class="cal-mnum">2027년 ' + mm.month + '월</span></div>' + inner + '</li>';
    });
    $('cal-months').innerHTML = mh;
  }

  /* 체크리스트 */
  var CHECKLIST = [
    { id: 'g1', title: '🤰 임신 중 준비', items: [
      { id: 'p1', text: '산부인과 첫 진료 받고 산모수첩(임신확인서) 챙기기' },
      { id: 'p2', text: '국민행복카드 발급 신청 — 임신·출산 진료비 바우처 확인' },
      { id: 'p3', text: '우리 동네가 우대지역인지 확인 (명단 발표 전)', note: '우대지역이면 아이맞이지원금 +500만 원, 아동기본수당 월 +10만 원' },
      { id: 'p4', text: '가정양육 vs 어린이집 계획 세우기', note: '0~1세 가정양육이면 가정보육 가산금 월 30만 원(현금) 추가' },
      { id: 'p5', text: '지급받을 보호자 명의 계좌 준비', note: '계좌 확인 동의서에 필요' },
      { id: 'p6', text: '출생신고 준비물 확인 — 신분증·혼인관계증명서 등', note: '출생일부터 14일 이내 출생신고' }
    ] },
    { id: 'g2', title: '🍼 출산 직후', items: [
      { id: 'b1', text: '출생신고 하기 — 출생일부터 14일 이내 (정부24 또는 주민등록지 행정복지센터)' },
      { id: 'b2', text: '2027년 1월 1~20일 출생: 출생일 포함 60일 안에 아동수당·부모급여·첫만남이용권 직접 신청', note: '60일을 넘기면 출생한 달부터 신청 전 달까지의 급여를 받지 못해요' },
      { id: 'b3', text: '2027년 1월 21일 이후 출생: 신청서 없이 출생신고 → 지자체 안내 후 "계좌 확인 동의서" 제출', note: '신청주의 개선 6법 시행(2027.1.21) — 자동지급이지 자동입금은 아니에요' },
      { id: 'b4', text: '첫만남이용권(1.1~1.20 출생) 국민행복카드 사용 기한 확인 — 출생일부터 2년' },
      { id: 'b5', text: '영유아 건강검진 일정 확인 (생후 14~35일 첫 검진)' }
    ] },
    { id: 'g3', title: '⏰ 60일 이내 (1.1~1.20 출생)', items: [
      { id: 'd1', text: '아동수당 신청 확인 — 2027년 만 10세 미만, 월 10만 원 (우대 +1만)' },
      { id: 'd2', text: '부모급여 신청 확인 — 0세 월 100만 원, 1세 월 50만 원' },
      { id: 'd3', text: '첫만남이용권 신청 확인 — 첫째 200만 원, 둘째 이상 300만 원 (바우처)' },
      { id: 'd4', text: '60일 기한 달력에 표시하기', note: '예) 1월 10일생 → 3월 10일까지' }
    ] },
    { id: 'g4', title: '📅 2027년 7월 정산', items: [
      { id: 'j1', text: '7월: 아동기본수당 1~6월 차액 정산 확인', note: '아동기본수당 − 받은 아동수당' },
      { id: 'j2', text: '7월 이후: 아이맞이지원금 정산분 확인', note: '남은 회차 몫 − 받은 부모급여·첫만남이용권' },
      { id: 'j3', text: '1~6월 출생: 가정보육 가산금 1~6월분 소급 여부 공지 확인', note: '2026-12-26 기준 미발표' },
      { id: 'j4', text: '이사 계획 있으면 지급월 15일 전 전입신고', note: '매월 15일(아동기본수당)·분기 지급월 15일(아이맞이지원금) 주소 기준' }
    ] },
    { id: 'g5', title: '🌱 2027년 하반기', items: [
      { id: 'h1', text: '우리아이자립펀드 출시 확인 — 2027년 하반기 예정', note: '만 18세 미만 가입, 2026년 9월 이후 출생·중위 150% 이하 가구는 정부지원' },
      { id: 'h2', text: '혼인지원금 확인 — 2027.1.1 이후 혼인신고 부부 100만 원', note: '하반기 신청·지급 예정, 근거 법안 국회 심사 중' },
      { id: 'h3', text: '복지로에서 받은 급여 지급 내역 확인', note: '안 들어온 급여는 행정복지센터에 문의' }
    ] }
  ];

  function renderChecklist() {
    var total = 0, done = 0;
    CHECKLIST.forEach(function (g) { g.items.forEach(function (it) { total++; if (state.checklist[it.id]) done++; }); });

    $('cl-fill').style.width = (total ? Math.round(done / total * 100) : 0) + '%';
    $('cl-progress-text').textContent = done + ' / ' + total + ' 완료 (' + (total ? Math.round(done / total * 100) : 0) + '%)';
    $('cl-progress-bar').setAttribute('aria-valuenow', String(done));
    $('cl-progress-bar').setAttribute('aria-valuemax', String(total));

    var h = '';
    CHECKLIST.forEach(function (g) {
      var gd = 0; g.items.forEach(function (it) { if (state.checklist[it.id]) gd++; });
      h += '<section class="cl-group" aria-labelledby="clt-' + g.id + '">' +
        '<h3 id="clt-' + g.id + '">' + esc(g.title) + ' <span class="cl-count">' + gd + '/' + g.items.length + '</span></h3><ul>';
      g.items.forEach(function (it) {
        var on = !!state.checklist[it.id];
        h += '<li class="cl-item' + (on ? ' on' : '') + '"><label><input type="checkbox" data-cl="' + it.id + '"' + (on ? ' checked' : '') + '>' +
          '<span class="cl-box" aria-hidden="true"></span><span class="cl-text">' + esc(it.text) +
          (it.note ? '<small>' + esc(it.note) + '</small>' : '') + '</span></label></li>';
      });
      h += '</ul></section>';
    });
    $('cl-groups').innerHTML = h;

    $('cl-groups').querySelectorAll('input[data-cl]').forEach(function (cb) {
      cb.addEventListener('change', function () {
        state.checklist[cb.getAttribute('data-cl')] = cb.checked;
        saveState();
        renderChecklist();
      });
    });
  }

  /* 토스트 */
  var toastTimer = null;
  function toast(msg) {
    var t = $('toast');
    t.textContent = msg;
    t.classList.add('show');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove('show'); }, 2200);
  }

  function copyText(text, okMsg) {
    function fallback() {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.top = '-1000px';
      document.body.appendChild(ta); ta.select();
      var ok = false;
      try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      document.body.removeChild(ta);
      toast(ok ? okMsg : '복사에 실패했어요 — 길게 눌러 복사해 주세요');
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { toast(okMsg); }, fallback);
    } else fallback();
  }

  /* 탭 */
  function activateTab(name) {
    var tabs = document.querySelectorAll('.tab-btn');
    tabs.forEach(function (b) {
      var on = b.getAttribute('data-tab') === name;
      b.classList.toggle('active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
      b.tabIndex = on ? 0 : -1;
    });
    document.querySelectorAll('.panel').forEach(function (p) {
      p.hidden = (p.id !== 'panel-' + name);
    });
    if (history.replaceState) {
      try { history.replaceState(null, '', '#' + name); } catch (e) { /* file:// 등 무시 */ }
    }
  }

  var currentOut = null;

  function reCalc() {
    state.input = readForm();
    saveState();
    currentOut = compute(state.input);
    renderResult(currentOut);
    renderCalendar(currentOut);
    syncFieldVisibility(state.input.timing);
  }

  function init() {
    loadState();
    writeForm(state.input);
    renderChecklist();

    document.querySelectorAll('input[name="timing"]').forEach(function (el) { el.addEventListener('change', reCalc); });
    document.querySelectorAll('input[name="rank"]').forEach(function (el) { el.addEventListener('change', reCalc); });
    document.querySelectorAll('input[name="region"]').forEach(function (el) { el.addEventListener('change', reCalc); });
    document.querySelectorAll('input[name="care"]').forEach(function (el) { el.addEventListener('change', reCalc); });
    $('birth-month').addEventListener('change', reCalc);
    $('birth-year').addEventListener('change', reCalc);
    $('married-2027').addEventListener('change', reCalc);
    $('income').addEventListener('change', reCalc);

    reCalc();

    document.querySelectorAll('.tab-btn').forEach(function (b) {
      b.addEventListener('click', function () { activateTab(b.getAttribute('data-tab')); });
      b.addEventListener('keydown', function (e) {
        var list = Array.prototype.slice.call(document.querySelectorAll('.tab-btn'));
        var i = list.indexOf(b);
        if (e.key === 'ArrowRight') { e.preventDefault(); list[(i + 1) % list.length].focus(); list[(i + 1) % list.length].click(); }
        if (e.key === 'ArrowLeft') { e.preventDefault(); list[(i - 1 + list.length) % list.length].focus(); list[(i - 1 + list.length) % list.length].click(); }
      });
    });

    $('btn-share').addEventListener('click', function () { if (currentOut) copyText(shareText(currentOut), '결과를 복사했어요 — 카카오톡에 붙여넣기!'); });
    $('btn-top-share').addEventListener('click', function () { if (currentOut) copyText(shareText(currentOut), '결과를 복사했어요 — 카카오톡에 붙여넣기!'); });

    $('cl-reset').addEventListener('click', function () {
      state.checklist = {};
      saveState();
      renderChecklist();
      toast('체크리스트를 초기화했어요');
    });

    var hash = (location.hash || '').replace('#', '');
    if (['calc', 'calendar', 'checklist', 'guide'].indexOf(hash) >= 0) activateTab(hash);
    else activateTab('calc');

    $('source-date').textContent = SOURCE_DATE;
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  /* 검산 스크립트에서 직접 호출하도록 노출 */
  window.BabyCalc = { compute: compute, CFG: CFG, STATUS: STATUS, won: won, shareText: shareText, CHECKLIST: CHECKLIST };
})();
