// 디자인 패턴 적용 설명서 생성 (다이어그램: patterns.py)
const path = require("path");
const L = require("./lib");
const { VerticalAlign } = require("docx");
const { P, H1, H2, H3, bullets, table, img, caption, spacer, pageBreak, section, cover, build } = L;

const TITLE = "디자인 패턴 적용 설명서";
const SUB = "교육기관용 프로그래밍 실습 자동 채점 및 피드백 에이전트";
const IMG = (f) => path.join(__dirname, "..", "img", f);
const OUT = path.join(__dirname, "..", "docs", "디자인_패턴_적용_설명서.docx");
const W = 9026; // 세로 A4 본문 폭(DXA)

const s0 = cover(TITLE, SUB, [
  ["문서명", TITLE],
  ["문서 버전", "1.0"],
  ["작성일", "2026-12-03"],
  ["학번_이름", "202607918_이지호"],
  ["관련 문서", "시스템 설계서 v1.2, 클래스 다이어그램, 코딩 규칙"],
]);

// ───────── 1. 개요
const s1 = [];
s1.push(H1("1. 개요"));
s1.push(H2("1.1 목적"));
s1.push(P("이 문서는 시스템에 적용한 디자인 패턴과 그 근거를 설명합니다. 패턴은 '유명한 구조를 쓰기 위해서'가 아니라 **이 시스템에서 무엇이 자주 바뀌는가**를 먼저 찾고, 바뀌는 부분을 바뀌지 않는 부분과 떼어 놓기 위해 골랐습니다. 패턴마다 적용 지점(실제 클래스·파일), 적용 근거, 적용 전후 클래스 비교, 적용 효과를 적습니다."));
s1.push(H2("1.2 읽는 방법"));
s1.push(...bullets([
  "**적용 전**은 패턴 없이 한 클래스에 몰아 구현했다고 가정한 구조입니다. 실제로 그렇게 만든 적은 없으며, 비교를 위해 그렸습니다.",
  "**적용 후**는 현재 저장소(backend/app)의 실제 클래스입니다. 이름은 코드와 같습니다.",
  "다이어그램 표기: 실선 화살표는 연관(필드로 보유), 점선과 빈 삼각형은 실현(인터페이스 구현), «interface»는 Python Protocol입니다.",
  "'실제 변경 사례'는 Git 커밋 이력에서 확인한 내용입니다.",
]));

// ───────── 2. 변경 축 분석
s1.push(H1("2. 무엇이 자주 바뀌는가"));
s1.push(P("요구사항·제약과 개발 중 실제로 일어난 변경을 바탕으로 변경 요인(변경 축)을 정리했습니다. 자주 바뀌는 축마다 인터페이스 하나를 두고, 바뀌는 쪽을 구현 클래스로 분리하는 것이 패턴 선택의 기준입니다.", { size: 20 }));
s1.push(table([1700, 2600, 2726, 2000], ["변경 축", "실제 변경 사례(개발 중)", "앞으로 예상되는 변경", "대응 패턴"], [
  ["AI 공급자·모델·프롬프트", "Claude 생성기로 시작 → 크레딧 부족으로 Gemini 생성기 추가(01b7da3), 모델을 gemini-3.5-flash-lite로 변경, 프롬프트 fb-v1 → v2 → v3", "다른 공급자(로컬 LLM 등) 추가, 모델 세대 교체, 과목별 프롬프트", "Strategy (FeedbackGenerator) + Adapter"],
  ["코드 실행 환경", "M3는 실행 없는 가짜 채점기 → M4에서 Docker 샌드박스로 교체(2c71f15)", "원격 채점 서버, rootless 컨테이너, 새 언어(Python 등)", "Strategy (CodeRunner) + Adapter"],
  ["AI 피드백 검증 규칙", "M5에서 형식·진단·근거·유출 4개 규칙 구현, 측정 결과에 따라 근거 규칙과 정답 레이블을 여러 번 보정", "코드 스타일 검사, 위험 표현 검사, 과목별 규칙", "Chain of Responsibility 변형(파이프-필터 규칙 목록)"],
  ["저장 기술·트랜잭션", "SQLite WAL 고정(제약 C-03), 작업 선점은 원자적 UPDATE로 변경", "PostgreSQL 이전, 캐시 추가", "Repository + Unit of Work"],
  ["구현체 선택(설정)", "FEEDBACK_GENERATOR(auto/rule/claude/gemini), GRADER(fake/docker) 설정 추가", "환경별(개발·시연·운영) 조합", "Composition Root(팩토리 메서드 모음)"],
  ["채점 판정·점수 규칙", "개발 중 변경 없음(결정론적 채점 원칙)", "부분 점수 정책 정도", "패턴 없이 순수 함수(judge, compute_score)로 유지"],
], { bold: [0], size: 16, valign: VerticalAlign.TOP }));
s1.push(spacer(60));
s1.push(P("**판단 기준**: 변경이 실제로 일어났거나 요구사항에서 예상되는 축에만 패턴을 적용했습니다. 바뀔 가능성이 낮은 채점 판정 규칙은 인터페이스를 만들지 않고 단순한 함수로 두었습니다(불필요한 추상화 방지).", { size: 20 }));

// ───────── 3. 적용 패턴 요약
s1.push(H1("3. 적용 패턴 요약"));
s1.push(table([2000, 1300, 3426, 2300], ["패턴", "분류", "적용 지점", "분리한 변경 축"], [
  ["① Strategy\n(AI 피드백 생성기)", "GoF 행위", "domain/ports.py FeedbackGenerator\ninfra/ai/rule_based.py, claude_generator.py, gemini_generator.py\nservices/feedback_service.py", "AI 공급자·모델·프롬프트"],
  ["② Strategy\n(코드 실행기)", "GoF 행위", "domain/ports.py CodeRunner\ninfra/sandbox/fake_runner.py, docker_runner.py\nservices/grading_service.py", "코드 실행 환경"],
  ["③ Chain of Responsibility 변형\n(검증 규칙 파이프라인)", "GoF 행위", "services/feedback_verifier.py VerificationRule, SchemaRule, DiagnosisRule, EvidenceRule, LeakRule, FeedbackVerifier", "AI 피드백 검증 규칙"],
  ["④ Repository + Unit of Work", "엔터프라이즈(PoEAA)", "domain/ports.py *Repository, UnitOfWork\ninfra/db/uow.py, infra/db/repositories/*", "저장 기술·트랜잭션"],
  ["보조: Adapter", "GoF 구조", "ClaudeFeedbackGenerator, GeminiFeedbackGenerator, DockerSandboxRunner, JwtTokenService, BcryptPasswordHasher", "외부 SDK의 인터페이스"],
  ["보조: Composition Root\n(Factory Method 모음)", "의존성 주입", "bootstrap.py Container", "구현체 선택(설정)"],
], { bold: [0], center: [1], size: 16, valign: VerticalAlign.TOP }));

// ───────── 4. Strategy - 피드백 생성기
const s2 = [];
s2.push(H1("4. ① Strategy: AI 피드백 생성기"));
s2.push(H2("4.1 적용 지점"));
s2.push(table([2300, 6726], ["역할", "클래스(파일)"], [
  ["Strategy(인터페이스)", "FeedbackGenerator.generate(context, retry_notes) → GeneratedFeedback (domain/ports.py)"],
  ["ConcreteStrategy", "RuleBasedFeedbackGenerator(규칙 기반), ClaudeFeedbackGenerator(Anthropic API), GeminiFeedbackGenerator(Google Gemini API) — infra/ai/"],
  ["Context", "FeedbackService: 주 생성기(generator)와 대체 생성기(fallback) 두 개를 받아 생성 → 검증 → 재생성 → 대체 흐름을 진행"],
  ["선택", "Container.feedback_generators(): 설정 FEEDBACK_GENERATOR(auto·rule·claude·gemini)와 API 키 유무로 구현체를 고름"],
], { bold: [0], size: 18 }));
s2.push(H2("4.2 적용 근거: 무엇이 자주 바뀌는가"));
s2.push(...bullets([
  "AI 공급자와 모델은 이 시스템에서 가장 자주 바뀌는 부분입니다. 실제로 개발 중에 Claude 계정의 크레딧이 부족해 Gemini로 바꿨고, Gemini도 처음 고른 모델을 쓸 수 없어 다른 모델로 바꿨습니다.",
  "반면 '생성 → 검증 → 최대 2회 재생성 → 규칙 기반 대체 → 신뢰도에 따라 교수 검토' 흐름(FeedbackService)은 공급자가 바뀌어도 그대로여야 합니다. 이 흐름이 AI 검증 장치의 핵심이므로, 공급자 교체 때문에 흔들리면 안 됩니다.",
  "규칙 기반 생성기를 같은 인터페이스의 구현으로 두었기 때문에, AI가 실패할 때의 대체 피드백도 같은 방식으로 호출하고 같은 검증을 통과시킵니다.",
  "외부 SDK 호출은 테스트하기 어렵습니다. 인터페이스 뒤에 두면 FeedbackService는 가짜 생성기로, 각 생성기는 가짜 클라이언트로 테스트할 수 있습니다.",
]));
s2.push(H2("4.3 적용 전후 클래스 비교"));
s2.push(img(IMG("pattern_strategy_generator.png"), 620, 320, "피드백 생성기 적용 전후"));
s2.push(caption("그림 1. AI 피드백 생성기: 적용 전(왼쪽)과 적용 후(오른쪽)"));
s2.push(table([1700, 3663, 3663], ["비교 항목", "적용 전", "적용 후"], [
  ["공급자 추가", "FeedbackService에 if/elif 분기와 SDK 호출 메서드 추가", "FeedbackGenerator 구현 클래스 1개 추가, Container에 선택 분기 1개 추가"],
  ["FeedbackService의 의존", "anthropic, google-genai SDK에 직접 의존", "FeedbackGenerator 인터페이스에만 의존(import-linter로 강제)"],
  ["대체 피드백", "별도 메서드로 따로 처리", "같은 인터페이스의 RuleBasedFeedbackGenerator를 fallback으로 주입"],
  ["테스트", "실제 API 키와 네트워크가 필요", "가짜 생성기·가짜 클라이언트로 재시도·오류·대체 흐름을 단위 테스트"],
], { bold: [0], size: 17, valign: VerticalAlign.TOP }));
s2.push(H2("4.4 적용 효과(실제 사례)"));
s2.push(P("Gemini 생성기를 추가한 커밋(01b7da3)에서 **services 계층 파일은 한 줄도 바뀌지 않았습니다.** 바뀐 앱 코드는 gemini_generator.py(신규), prompt.py(Claude와 공유하도록 분리), claude_generator.py(프롬프트 분리), bootstrap.py(선택 분기), config.py(설정 항목)입니다. 같은 평가 세트로 규칙 기반·Gemini 생성기를 번갈아 측정해 비교할 수 있었던 것도 이 구조 덕분입니다.", { size: 20 }));

// ───────── 5. Strategy - 코드 실행기
s2.push(H1("5. ② Strategy: 코드 실행기"));
s2.push(H2("5.1 적용 지점"));
s2.push(table([2300, 6726], ["역할", "클래스(파일)"], [
  ["Strategy(인터페이스)", "CodeRunner.run(assignment, language, source_code) → RunResult (domain/ports.py)"],
  ["ConcreteStrategy", "FakeCodeRunner(실행 없이 결과 생성, 테스트·개발용) — infra/sandbox/fake_runner.py\nDockerSandboxRunner(제한을 건 일회용 컨테이너에서 실행) — infra/sandbox/docker_runner.py"],
  ["Context", "GradingService: 실행기를 불러 결과를 받은 뒤 judge()로 판정(AC/WA/…)하고 compute_score()로 점수를 계산"],
  ["선택", "Container.code_runner(): 설정 GRADER(fake·docker)"],
], { bold: [0], size: 18 }));
s2.push(H2("5.2 적용 근거: 무엇이 자주 바뀌는가"));
s2.push(...bullets([
  "코드를 '어디서 어떻게 실행하는가'는 바뀌기 쉽습니다. 개발 순서상 M3에서는 Docker 없이 전체 흐름을 먼저 완성해야 했고, M4에서 실제 샌드박스로 교체했습니다. 운영에서는 원격 채점 서버나 rootless 컨테이너로 바꿀 수 있습니다.",
  "'실행 결과를 어떻게 판정하고 점수를 매기는가'는 결정론적 채점 원칙(FR-13) 때문에 바뀌면 안 됩니다. 두 관심사를 나눠, 실행 환경을 바꿔도 같은 출력이면 같은 점수가 나오게 했습니다.",
  "실행기는 정답 비교를 하지 않고 출력·오류·시간만 돌려줍니다. 판정을 한 곳(GradingService)에 모아야 실행기마다 판정이 달라지는 일이 없습니다.",
]));
s2.push(H2("5.3 적용 전후 클래스 비교"));
s2.push(img(IMG("pattern_strategy_runner.png"), 620, 280, "코드 실행기 적용 전후"));
s2.push(caption("그림 2. 코드 실행기: 적용 전(왼쪽)과 적용 후(오른쪽)"));
s2.push(table([1700, 3663, 3663], ["비교 항목", "적용 전", "적용 후"], [
  ["실행 환경 교체", "GradingService의 실행 코드를 다시 작성", "CodeRunner 구현 교체(설정 GRADER)"],
  ["판정·점수", "실행 코드와 같은 클래스에 섞임", "GradingService에만 존재(judge, compute_score)"],
  ["테스트", "모든 채점 테스트에 Docker 필요", "기본 테스트는 FakeCodeRunner·ScriptedRunner, 실제 격리는 external 테스트 81개로 분리"],
], { bold: [0], size: 17, valign: VerticalAlign.TOP }));
s2.push(H2("5.4 적용 효과(실제 사례)"));
s2.push(P("Docker 샌드박스를 붙인 커밋(2c71f15)에서 GradingService의 판정·점수 코드는 바뀌지 않았습니다. 추가된 것은 DockerSandboxRunner(신규), Container의 선택 분기, 그리고 가짜 채점 결과를 실제 채점으로 다시 만들기 위한 재채점 기능(requeue)뿐입니다. 덕분에 M3까지 만든 테스트 289개를 고치지 않고 그대로 통과시킨 채 실제 실행기로 넘어갈 수 있었습니다.", { size: 20 }));

// ───────── 6. 검증 규칙
const s3 = [];
s3.push(H1("6. ③ Chain of Responsibility 변형: 검증 규칙 파이프라인"));
s3.push(H2("6.1 적용 지점"));
s3.push(table([2300, 6726], ["역할", "클래스(파일: services/feedback_verifier.py)"], [
  ["Handler(인터페이스)", "VerificationRule.check(content, context, reference) → CheckResult(name, passed, detail)"],
  ["ConcreteHandler", "SchemaRule(JSON 형식), DiagnosisRule(오류 유형-채점 결과 대조), EvidenceRule(근거 인용-원문 대조), LeakRule(정답 유출 검사)"],
  ["체인 실행", "FeedbackVerifier: 규칙 목록(DEFAULT_RULES)을 순서대로 적용하고 결과를 VerificationReport로 모음"],
  ["사용", "FeedbackService(운영)와 ReviewService(교수가 고친 피드백 재검사)는 FeedbackVerifier를, EvaluationService(정확도 측정)는 같은 EvidenceRule·LeakRule 클래스를 개별로 사용"],
], { bold: [0], size: 18 }));
s3.push(P("고전적인 Chain of Responsibility는 처리할 수 있는 핸들러 하나가 요청을 처리하고 멈춥니다. 여기서는 **모든 규칙을 끝까지 적용해 실패 이유를 전부 모으는** 파이프-필터 방식으로 바꿨습니다. 재생성할 때 AI에게 실패 이유를 한꺼번에 알려 주고, 검증 내역을 감사 기록으로 남기기 위해서입니다.", { size: 20 }));
s3.push(H2("6.2 적용 근거: 무엇이 자주 바뀌는가"));
s3.push(...bullets([
  "검증 규칙은 AI 품질을 측정하면서 계속 다듬어지는 부분입니다. 실제로 근거 대조 규칙의 정규화 방식과 정답 레이블을 측정 결과를 보며 여러 번 고쳤고, 프롬프트를 바꿀 때마다 같은 규칙으로 다시 측정했습니다.",
  "새 규칙(코드 스타일, 위험 표현, 과목별 금지어 등)이 추가될 가능성이 높습니다. 규칙을 클래스 하나로 두면 기존 규칙을 건드리지 않고 추가할 수 있습니다(OCP).",
  "운영·정확도 측정·교수 수정본 재검사가 **같은 규칙**을 써야 측정 결과가 운영 품질을 대표합니다. 규칙을 독립 클래스로 두어 세 곳이 같은 클래스를 공유합니다.",
  "규칙 하나가 예외를 던져도 전체 검증이 멈추지 않고 '통과 못 함'으로 기록되게 해, 검증 장치 자체의 오류가 피드백 공개로 이어지지 않게 했습니다.",
]));
s3.push(H2("6.3 적용 전후 클래스 비교"));
s3.push(img(IMG("pattern_verification_rules.png"), 620, 300, "검증 규칙 적용 전후"));
s3.push(caption("그림 3. 검증 규칙: 적용 전(왼쪽)과 적용 후(오른쪽)"));
s3.push(table([1700, 3663, 3663], ["비교 항목", "적용 전", "적용 후"], [
  ["규칙 추가", "큰 verify 메서드 중간에 코드 삽입", "VerificationRule 구현 1개 + DEFAULT_RULES에 등록"],
  ["실패 이유", "true/false 하나만 반환", "규칙별 통과 여부와 이유를 기록, 재생성 프롬프트에 전달"],
  ["재사용", "운영 코드에만 존재", "운영·교수 수정본 재검사는 같은 FeedbackVerifier, 정확도 측정은 같은 규칙 클래스 사용"],
  ["테스트", "모든 규칙을 한꺼번에 시험", "규칙별 단위 테스트(형식·진단·근거·유출)"],
], { bold: [0], size: 17, valign: VerticalAlign.TOP }));
s3.push(H2("6.4 적용 효과(실제 사례)"));
s3.push(P("근거 인용 정확도가 목표(95%)에 못 미쳤을 때, 규칙(EvidenceRule)은 그대로 두고 생성기 쪽(프롬프트 fb-v3, 컴파일 옵션)만 고쳐 92.3% → 95.4%로 올렸습니다. 규칙이 독립된 클래스였기 때문에 '검증 기준은 고정하고 생성기만 바꿨다'는 것을 코드 변경 범위로 보여 줄 수 있었습니다. 운영에서는 Gemini 첫 생성 중 근거를 지어낸 10건을 이 규칙들이 걸러 재생성·대체했습니다.", { size: 20 }));

// ───────── 7. Repository + UoW
s3.push(H1("7. ④ Repository + Unit of Work: 데이터 접근"));
s3.push(H2("7.1 적용 지점"));
s3.push(table([2300, 6726], ["역할", "클래스(파일)"], [
  ["Repository(인터페이스)", "UserRepository, CourseRepository, AssignmentRepository, SubmissionRepository, FeedbackRepository, ReviewRepository, EvaluationRepository (domain/ports.py)"],
  ["Unit of Work(인터페이스)", "UnitOfWork: 저장소 묶음과 commit(), with 문으로 트랜잭션 범위 지정"],
  ["구현", "SqlAlchemyUnitOfWork(infra/db/uow.py), Sql*Repository(infra/db/repositories/), 엔티티↔ORM 변환은 mappers.py에만"],
  ["사용", "모든 *Service는 uow_factory만 받고, 도메인 엔티티만 다룸"],
], { bold: [0], size: 18 }));
s3.push(H2("7.2 적용 근거: 무엇이 자주 바뀌는가"));
s3.push(...bullets([
  "제약(C-03) 때문에 지금은 SQLite지만, 동시 쓰기 한계 때문에 규모가 커지면 PostgreSQL로 옮길 가능성이 큽니다(설계서 2.3 트레이드오프). 저장 기술이 바뀌어도 서비스(업무 규칙)는 그대로여야 합니다.",
  "SQLite는 동시 쓰기에 약하므로 트랜잭션을 짧고 명확하게 관리해야 합니다. 유스케이스 하나가 Unit of Work 하나를 쓰도록 해 트랜잭션 범위를 한눈에 보이게 했습니다.",
  "채점 큐의 작업 선점(claim_next_queued)처럼 DB에 특화된 처리를 저장소 안에 숨겨, 서비스는 '다음 작업을 가져온다'는 의도만 표현합니다.",
]));
s3.push(H2("7.3 적용 전후 클래스 비교"));
s3.push(img(IMG("pattern_repository_uow.png"), 620, 300, "저장소 적용 전후"));
s3.push(caption("그림 4. 데이터 접근: 적용 전(왼쪽)과 적용 후(오른쪽)"));
s3.push(table([1700, 3663, 3663], ["비교 항목", "적용 전", "적용 후"], [
  ["서비스의 의존", "SQLAlchemy Session, ORM 모델, SQL", "UnitOfWork·Repository 인터페이스, 도메인 엔티티"],
  ["트랜잭션", "서비스마다 commit 시점이 제각각", "with uow: … uow.commit() 한 가지 방식"],
  ["DB 교체", "모든 서비스 수정", "infra/db 구현만 교체"],
  ["의존 방향 검사", "없음", "import-linter 계약 5개(services → infra 금지 등)로 CI에서 강제"],
], { bold: [0], size: 17, valign: VerticalAlign.TOP }));
s3.push(H2("7.4 적용 효과"));
s3.push(P("services 계층의 모든 모듈이 SQLAlchemy를 import하지 않습니다(import-linter 계약으로 검사). 동시 작업 선점 오류나 정확도 측정의 중복 기록 오류를 고칠 때도 저장소 구현이나 서비스의 한 메서드만 고치면 됐습니다. 다만 테스트는 가짜 저장소 대신 실제 SQLite(임시 DB)로 돌려, 매핑과 제약 조건까지 함께 검증합니다.", { size: 20 }));

// ───────── 8. 보조 패턴, 적용하지 않은 패턴
const s4 = [];
s4.push(H1("8. 보조 패턴"));
s4.push(table([1900, 3300, 3826], ["패턴", "적용 지점", "근거"], [
  ["Adapter", "ClaudeFeedbackGenerator·GeminiFeedbackGenerator(SDK 응답 → GeneratedFeedback, SDK 예외 → FeedbackGenerationError), DockerSandboxRunner(docker SDK → RunResult), JwtTokenService(PyJWT), BcryptPasswordHasher(bcrypt)", "외부 라이브러리의 인터페이스와 예외를 도메인 인터페이스로 바꿔, 라이브러리 버전·공급자가 바뀌어도 영향이 어댑터 한 파일에 머물게 합니다."],
  ["Composition Root\n(Factory Method 모음)", "bootstrap.py Container: auth_service(), grading_service(), feedback_service(), feedback_generators(), code_runner() 등", "구현체를 만드는 코드를 한 곳에 모아, 설정만 바꿔 조합을 바꿉니다. API·워커·명령줄 도구가 같은 조립 방식을 씁니다."],
], { bold: [0], size: 17, valign: VerticalAlign.TOP }));

s4.push(H1("9. 검토했으나 적용하지 않은 패턴"));
s4.push(table([1900, 3300, 3826], ["패턴", "검토한 지점", "적용하지 않은 이유"], [
  ["State", "제출 상태(QUEUED → RUNNING → GRADED/ERROR), 피드백 상태(PENDING → VERIFIED/NEEDS_REVIEW/…)", "상태별 행동 차이가 작고 전이가 서비스 몇 곳에만 있습니다. 열거형과 가드 조건으로 충분하며, 상태 클래스를 만들면 코드가 늘기만 합니다."],
  ["Observer", "채점 완료 → 피드백 생성 알림", "워커가 한 루프에서 채점 → 피드백 → 측정 순으로 처리하므로 이벤트 발행이 필요 없습니다. 실시간 알림이 필요해지면 도입을 검토합니다."],
  ["Template Method", "Claude·Gemini 생성기의 공통 흐름", "공통 부분(프롬프트)은 상속 대신 prompt.py 모듈로 공유했습니다. 상속 계층을 만들지 않아 생성기끼리 결합되지 않습니다."],
  ["Strategy(채점 판정)", "judge(), compute_score()", "판정·점수 규칙은 결정론적 채점 원칙상 바뀌면 안 되는 부분입니다. 바뀌지 않을 곳에 인터페이스를 두지 않았습니다."],
], { bold: [0], size: 17, valign: VerticalAlign.TOP }));

s4.push(H1("10. 패턴 적용의 검증"));
s4.push(table([2600, 6426], ["검증 항목", "방법과 결과"], [
  ["의존 방향", "import-linter 계약 5개(api·services가 infra를 직접 import하지 않음 등)를 전체 검사(check.ps1)와 CI에서 실행 — 통과"],
  ["Strategy 교체 가능성", "같은 평가 세트 65건을 규칙 기반·Gemini(fb-v2, fb-v3) 생성기로 측정해 결과 비교. 실행기는 가짜·Docker 두 구현으로 같은 서비스 테스트 통과"],
  ["검증 규칙", "규칙별 단위 테스트와 검증 파이프라인 흐름 테스트(재생성·대체·검토 라우팅)"],
  ["전체", "백엔드 402개, 실제 샌드박스 81개, 프런트엔드 43개 테스트 통과(테스트 케이스·결과표 참고)"],
], { bold: [0], size: 18 }));

build(OUT, [
  section(s0, TITLE, { noFooter: true }),
  section([...s1, ...s2, ...s3, ...s4], TITLE),
], TITLE);
