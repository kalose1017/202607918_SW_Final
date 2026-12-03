// AI 활용 로그 및 검증 보고서 생성 (데이터는 ai_report_data.js)
const path = require("path");
const L = require("./lib");
const { VerticalAlign } = require("docx");
const { P, H1, H2, bullets, table, spacer, pageBreak, section, cover, build } = L;
const D = require("./ai_report_data");

const TITLE = "AI 활용 로그 및 검증 보고서";
const SUB = "교육기관용 프로그래밍 실습 자동 채점 및 피드백 에이전트";
const OUT = path.join(__dirname, "..", "docs", "AI_활용_로그_및_검증_보고서.docx");
const LAND_MARGIN = 1134; // 가로 페이지 여백(2cm)
const latest = D.revisions[D.revisions.length - 1];

// ───────── 표지와 개요 (세로) ─────────
const s0 = [
  ...cover(TITLE, SUB, [
    ["학번_이름", "202607918_이지호"],
    ["문서 버전", D.meta.version],
    ["작성일", D.meta.writtenAt],
    ["기록 범위", `${D.revisions[0][2].split(" ~ ")[0]} ~ ${latest[2].split(" ~ ")[1]} (KST)`],
    ["사용 AI", D.tools.map((t) => `${t[0]} / ${t[1]}`).join("\n")],
  ]),
  pageBreak(),
];

const s1 = [];
s1.push(H1("0. 문서 개요"));
s1.push(H2("0.1 목적"));
s1.push(P("이 문서는 프로젝트를 진행하면서 AI를 어떻게 활용했는지 기록하고, AI가 만든 산출물과 시스템의 AI 기능을 어떻게 검증했는지, 그 과정에서 발견한 오류를 어떻게 고쳤는지 정리합니다."));
s1.push(H2("0.2 구성"));
s1.push(table([1500, 7526], ["장", "내용"], [
  ["1장", "AI 활용 로그: 일시, 작업 단계, 사용 도구, 프롬프트 요지, AI 응답 요지(산출물), 채택·수정·폐기 여부와 이유(사람의 확인·결정), 검증 방법과 결과를 시간순으로 기록합니다."],
  ["2장", "AI 기능 검증 방법과 결과: (A) AI가 만든 개발 산출물의 검증과 (B) 시스템에 들어가는 AI 피드백 기능의 검증 장치를 나눠 적습니다."],
  ["3장", "오류 발견 및 수정 내역: 발견한 오류, 원인, 수정 내용, 발견 방법, 처리 상태를 기록합니다."],
  ["4장", "남은 한계와 다음 기록 예정 항목을 적습니다."],
], { bold: [0], center: [0], size: 18 }));
s1.push(H2("0.3 사용한 AI 도구"));
s1.push(table([2600, 1700, 2300, 2426], ["도구", "모델", "사용 기간 (KST)", "용도"], D.tools, { size: 17 }));
s1.push(H2("0.4 기록 원칙"));
s1.push(...bullets([
  "AI와 나눈 대화 기록, Git 커밋 이력, 명령 실행 결과를 근거로 작성합니다.",
  "시각은 한국 표준시(KST) 기준입니다. 일시는 사용자가 요청한 시각입니다.",
  "AI의 결과를 그대로 쓰지 않고 사람이 확인하거나 결정한 내용을 함께 적습니다.",
  "보고서를 갱신할 때는 이전 기록 시점 이후의 내용만 추가하고, 기록 이력에 한 줄을 더합니다.",
]));
s1.push(H2("0.5 기록 이력"));
s1.push(table([1000, 1400, 3000, 3626], ["버전", "작성일", "기록 범위 (KST)", "내용"], D.revisions, { center: [0, 1], size: 17 }));

// ───────── 1장 AI 활용 로그 (가로) ─────────
const stageCount = {};
D.logs.forEach((l) => { stageCount[l[2]] = (stageCount[l[2]] || 0) + 1; });
const s2 = [];
s2.push(H1("1. AI 활용 로그"));
s2.push(H2("1.1 단계별 요약"));
s2.push(P(`기록 범위 동안 AI를 ${D.logs.length}회 활용했습니다. 단계별 횟수는 아래와 같습니다.`, { size: 20 }));
// 작업 흐름 순서로 정렬합니다(목록에 없는 단계는 뒤에 붙입니다).
const STAGE_ORDER = ["기획", "설계 문서", "코딩 규칙", "문서 도구", "Git", "환경", "구현 계획",
  "구현 M0", "구현 M1", "구현 M2", "구현 M3", "구현 M4", "구현 M5", "구현 M6", "구현 M7", "구현 M8", "보고서"];
const rank = (k) => (STAGE_ORDER.indexOf(k) === -1 ? STAGE_ORDER.length : STAGE_ORDER.indexOf(k));
const stages = Object.keys(stageCount).sort((a, b) => rank(a) - rank(b));
const colW = Math.floor(14570 / (stages.length + 1));
s2.push(table(
  [colW, ...stages.map(() => colW)],
  ["단계", ...stages],
  [["횟수", ...stages.map((k) => `${stageCount[k]}`)]],
  { center: stages.map((_, i) => i + 1), bold: [0], size: 17 },
));
s2.push(H2("1.2 상세 로그"));
s2.push(P("과제 공고문 3.3절의 기록 항목(일시 / 작업 단계 / 사용 도구 / 프롬프트 요지 / AI 응답 요지 / 채택·수정·폐기 여부와 이유 / 검증 방법과 결과)을 모두 적습니다. AI 응답 요지 아래에는 그 응답으로 생긴 산출물을, 채택·수정·폐기 칸 아래에는 사람이 확인·결정한 내용을 함께 적습니다. 산출물별 검증의 자세한 내용은 2.1절, 오류와 수정 내역은 3장에 있습니다.", { size: 18 }));
const TOOL = D.tools.map((t) => `${t[0].split(" (")[0]}\n(${t[1].replace("Claude ", "")})`).join("\n");
const logRows = D.logs.map((l) => {
  const r = D.logReview[l[0]];
  if (!r) throw new Error(`logReview에 ${l[0]}이 없습니다.`);
  return [
    l[0], l[1], l[2], TOOL, l[3],
    `${l[4]}\n▶ 산출물: ${l[5]}`,
    `【${r[0]}】 ${r[1]}\n▶ 사람 확인·결정: ${l[6]}`,
    r[2],
  ];
});
s2.push(table(
  [650, 900, 800, 950, 2100, 3770, 2700, 2700],
  ["ID", "일시", "작업 단계", "사용 도구", "프롬프트 요지", "AI 응답 요지", "채택·수정·폐기와 이유", "검증 방법과 결과"],
  logRows,
  { center: [0, 1, 2, 3], bold: [0], size: 15, valign: VerticalAlign.TOP },
));

// ───────── 2장 AI 기능 검증 (세로) ─────────
const s3 = [];
s3.push(H1("2. AI 기능 검증 방법과 결과"));
s3.push(P("검증 대상은 두 가지입니다. (A) 개발 과정에서 AI가 만든 문서·다이어그램·코드, (B) 이 시스템이 학생에게 제공하는 AI 피드백 기능입니다."));
s3.push(H2("2.1 (A) AI가 만든 산출물의 검증 방법과 결과"));
s3.push(table([1800, 2700, 1900, 2626], ["대상", "검증 방법", "도구·근거", "결과"], D.outputChecks, { bold: [0], size: 16, valign: VerticalAlign.TOP }));
s3.push(spacer(80));
s3.push(P("AI가 만든 코드는 사람이 검사 결과를 확인한 뒤에만 커밋합니다. 커밋은 사용자가 GitHub Desktop에서 직접 하며, AI는 커밋 메시지 초안만 작성합니다.", { size: 20 }));

s3.push(H2("2.2 (B) 시스템 AI 기능의 검증 장치"));
s3.push(P("시스템 설계서 8장의 3중 검증 설계를 따릅니다. 점수는 결정론적 채점으로만 정하고 AI는 설명만 만들기 때문에, AI 오류가 성적에 영향을 주지 않습니다.", { size: 20 }));
s3.push(table([1400, 2600, 2000, 800, 2226], ["검증 장치", "방법", "목표·판정 기준", "구현", "현재 상태"], D.featureChecks, { bold: [0], center: [3], size: 16, valign: VerticalAlign.TOP }));

s3.push(H2("2.3 평가 세트 구성"));
s3.push(P("정확도 측정에 쓸 평가 세트는 과제 5개(Java 2, C 2, C++ 1)의 모범 답안에 오류를 하나씩 심은 가상 제출물입니다. 각 건에는 정답 레이블(오류 유형, 근본 원인, 근거 문구)이 붙어 있습니다. 실제 학생 코드나 개인정보는 쓰지 않았습니다.", { size: 20 }));
s3.push(table([4500, 1500], ["오류 유형", "건수"], D.evalSet, { center: [1], size: 18 }));
s3.push(P("요구사항(NFR-05)의 '평가 세트 60건 이상' 기준을 충족합니다. 시드 테스트에서 건수와 멱등성을 자동으로 확인합니다.", { size: 20, before: 100 }));

s3.push(H2("2.4 정확도 측정 결과"));
if (D.evalResults.length) {
  s3.push(table([1300, 1700, 1100, 1200, 1100, 1100, 1526],
    ["측정 일시", "모델·프롬프트", "진단 정확도", "근거 인용 정확도", "정답 유출률", "교수 승인률", "판정"],
    D.evalResults, { center: [2, 3, 4, 5, 6], size: 16 }));
  s3.push(P(D.evalNote, { size: 20, before: 100 }));
} else {
  s3.push(table([1300, 1700, 1100, 1200, 1100, 1100, 1526],
    ["측정 일시", "모델·프롬프트", "진단 정확도", "근거 인용 정확도", "정답 유출률", "교수 승인률", "판정"],
    [["목표", "-", "80% 이상", "95% 이상", "2% 이하", "참고 지표", "-"], ["측정 전", "-", "-", "-", "-", "-", "M7 이후 기록"]],
    { center: [0, 1, 2, 3, 4, 5, 6], size: 16 }));
  s3.push(P("AI 피드백 생성과 검증 파이프라인(M5), 교수 검토(M6), 정확도 측정(M7)을 구현한 뒤 이 표에 결과를 기록합니다.", { size: 20, before: 100 }));
}

// ───────── 3장 오류 내역 (가로) ─────────
const resolved = D.errors.filter((e) => e[7].startsWith("해결")).length;
const s4 = [];
s4.push(H1("3. 오류 발견 및 수정 내역"));
s4.push(P(`오류 ${D.errors.length}건을 발견했고 ${resolved}건을 해결했습니다. 미해결은 ${D.errors.length - resolved}건입니다. '발견 방법'은 AI가 실행·검사 중에 스스로 찾았는지, 사용자가 지적했는지를 구분합니다.`, { size: 20 }));
s4.push(table(
  [800, 1150, 950, 3000, 2500, 3150, 1450, 1570],
  ["ID", "시점", "단계", "발견한 오류", "원인", "수정 내용", "발견 방법", "상태"],
  D.errors,
  { center: [0, 1, 2, 7], bold: [0], size: 15, valign: VerticalAlign.TOP },
));

// ───────── 4장 한계 (세로) ─────────
const s5 = [];
s5.push(H1("4. 남은 한계와 다음 기록 예정"));
s5.push(H2("4.1 남은 한계"));
s5.push(...bullets(D.limits));
s5.push(H2("4.2 다음 기록 예정 항목"));
s5.push(...bullets(D.nextItems));

const land = { landscape: true, margin: LAND_MARGIN };
build(OUT, [
  section(s0, TITLE, { noFooter: true }),
  section(s1, TITLE),
  section(s2, TITLE, land),
  section(s3, TITLE),
  section(s4, TITLE, land),
  section(s5, TITLE),
], TITLE);
