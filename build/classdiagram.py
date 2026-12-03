"""클래스 다이어그램(PNG) 생성 — 요약형(핵심 멤버만) + 큰 글자.
관계 6종(상속·실체화·연관·집합·구성·의존) 구분 표기 + SOLID 점검표."""
import math
import os
import textwrap

from common import *  # noqa: F401,F403

# ───────── 글자 크기(pt) ─────────
F_NAME, F_STEREO, F_MEMBER, F_MULT, F_REL = 12.5, 10, 10.6, 10.8, 10
F_TITLE, F_ZONE = 17, 13

PITCH = 0.34  # 멤버 한 줄 높이(좌표 단위)
fig, ax = canvas((0, 39.4), (-1.8, 32.0), scale=0.7)
B = {}

# ───────── 클래스 명세 (요약형: 타입 생략, 핵심 멤버만) ─────────
# name: (attrs, methods, kind, stereo, abstract)
SPEC = {
    "User": (["+id", "+username", "+role"], ["+authenticate(pw)"], "domain", "abstract", True),
    "Course": (["+code", "+title"], ["+enroll(student)"], "domain", None, False),
    "Student": (["+studentNo"], ["+submitCode()"], "domain", None, False),
    "Instructor": (["+department"], ["+createAssignment()", "+approve(feedback)"], "domain", None, False),
    "Assignment": (["+title", "+languages", "+timeLimitMs", "+dueAt"], ["+isOpen()", "+totalWeight()"], "domain", None, False),
    "TestCase": (["+input", "+expectedOutput", "+weight", "+isHidden"], ["+matches(actual)"], "domain", None, False),
    "Submission": (["+language", "+sourceCode", "+status", "+score"], ["+markGraded(score)"], "domain", None, False),
    "TestResult": (["+verdict", "+actualOutput", "+timeMs", "+points"], ["+passed()"], "domain", None, False),
    "Feedback": (["+content", "+confidence", "+status"], ["+isPublishable()"], "domain", None, False),
    "Review": (["+decision", "+editedContent", "+comment"], ["+applyTo(feedback)"], "domain", None, False),
    "ReviewService": ([], ["+queue()", "+decide(feedback, decision)"], "service", None, False),
    "GradingWorker": (["-pollIntervalSec"], ["+run()", "+processNext()"], "service", None, False),
    "EvaluationService": ([], ["+runEval()", "+metrics()"], "service", None, False),
    "GradingService": (["-runner"], ["+grade(submission)", "+computeScore(results)"], "service", None, False),
    "FeedbackService": ([], ["+createFeedback(sub)", "+publish(feedback)"], "service", None, False),
    "FeedbackVerifier": (["-threshold"], ["+verify(draft, ctx)"], "service", None, False),
    "CodeRunner": ([], ["+run(assignment, lang, code)"], "iface", "interface", False),
    "FeedbackGenerator": ([], ["+generate(ctx)"], "iface", "interface", False),
    "VerificationRule": ([], ["+check(draft, ctx)"], "iface", "interface", False),
    "DockerSandboxRunner": (["-image", "-cpus"], ["+run()"], "service", None, False),
    "FakeCodeRunner": ([], ["+run()"], "service", None, False),
    "ClaudeFeedbackGenerator": (["-model"], ["+generate()"], "service", None, False),
    "GeminiFeedbackGenerator": (["-model"], ["+generate()"], "service", None, False),
    "RuleBasedFeedbackGenerator": (["-templates"], ["+generate()"], "service", None, False),
    "EvidenceRule": ([], ["+check()"], "service", None, False),
    "LeakRule": ([], ["+check()"], "service", None, False),
}


def H(n):
    attrs, methods, kind, stereo, _ = SPEC[n]
    hdr = 0.68 + (0.34 if stereo else 0)
    ah = len(attrs) * PITCH + 0.22 if attrs else 0.3
    mh = len(methods) * PITCH + 0.22 if methods else 0.3
    return hdr + ah + mh


def cls(name, x, ytop, w=4.4):
    attrs, methods, kind, stereo, abstract = SPEC[name]
    hdr = 0.68 + (0.34 if stereo else 0)
    ah = len(attrs) * PITCH + 0.22 if attrs else 0.3
    h = H(name)
    ec, fc = {"domain": (C["navy"], C["navy_l"]), "service": (C["teal"], C["teal_l"]),
              "iface": (C["amber"], C["amber_l"])}[kind]
    ax.add_patch(Rectangle((x, ytop - h), w, h, fc="white", ec=ec, lw=1.8, zorder=3))
    ax.add_patch(Rectangle((x, ytop - hdr), w, hdr, fc=fc, ec=ec, lw=1.8, zorder=4))
    style = "italic" if abstract else "normal"
    if stereo:
        ax.text(x + w / 2, ytop - 0.25, f"«{stereo}»", ha="center", va="center", fontsize=F_STEREO, color=C["ink"], zorder=6)
        ax.text(x + w / 2, ytop - 0.72, name, ha="center", va="center", fontsize=F_NAME, weight="bold",
                color=C["ink"], zorder=6, style=style)
    else:
        ax.text(x + w / 2, ytop - hdr / 2, name, ha="center", va="center", fontsize=F_NAME, weight="bold",
                color=C["ink"], zorder=6, style=style)
    ya = ytop - hdr
    for i, a in enumerate(attrs):
        ax.text(x + 0.18, ya - 0.28 - i * PITCH, a, ha="left", va="center", fontsize=F_MEMBER, color=C["ink"], zorder=6)
    ym = ya - ah
    ax.plot([x, x + w], [ym, ym], color=ec, lw=1.3, zorder=5)
    for i, m in enumerate(methods):
        ax.text(x + 0.18, ym - 0.28 - i * PITCH, m, ha="left", va="center", fontsize=F_MEMBER, color=C["ink"], zorder=6)
    B[name] = (x, ytop, w, h)


def T(n, f=0.5):
    x, yt, w, h = B[n]
    return (x + w * f, yt)


def Bt(n, f=0.5):
    x, yt, w, h = B[n]
    return (x + w * f, yt - h)


def Lf(n, y):
    return (B[n][0], y)


def Rt(n, y):
    x, yt, w, h = B[n]
    return (x + w, y)


def ymid(n):
    return B[n][1] - B[n][3] / 2


# ───────── 관계선 ─────────
def unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    return dx / n, dy / n


def rel(kind, pts, ls=None, le=None, name=None, npos=None):
    pts = [tuple(p) for p in pts]
    orig = list(pts)
    col = C["line"]
    start_marker = kind in ("aggr", "comp")
    end_marker = kind in ("inherit", "realize", "assoc", "depend")
    if start_marker:
        ux, uy = unit(pts[1], pts[0])
        px, py = -uy, ux
        p0 = pts[0]
        mid1 = (p0[0] - ux * 0.325 + px * 0.2, p0[1] - uy * 0.325 + py * 0.2)
        mid2 = (p0[0] - ux * 0.325 - px * 0.2, p0[1] - uy * 0.325 - py * 0.2)
        back = (p0[0] - ux * 0.65, p0[1] - uy * 0.65)
        ax.add_patch(Polygon([p0, mid1, back, mid2], closed=True, fc=col if kind == "comp" else "white", ec=col,
                             lw=1.5, zorder=5))
        pts[0] = back
    if end_marker:
        ux, uy = unit(pts[-2], pts[-1])
        px, py = -uy, ux
        p1 = pts[-1]
        if kind in ("inherit", "realize"):
            base = (p1[0] - ux * 0.6, p1[1] - uy * 0.6)
            ax.add_patch(Polygon([p1, (base[0] + px * 0.27, base[1] + py * 0.27),
                                  (base[0] - px * 0.27, base[1] - py * 0.27)], closed=True, fc="white", ec=col,
                                 lw=1.5, zorder=5))
            pts[-1] = base
        else:
            a1 = (p1[0] - ux * 0.45 + px * 0.2, p1[1] - uy * 0.45 + py * 0.2)
            a2 = (p1[0] - ux * 0.45 - px * 0.2, p1[1] - uy * 0.45 - py * 0.2)
            line(ax, [a1, p1, a2], color=col, lw=1.6, z=5)
    line(ax, pts, color=col, lw=1.6, ls=(0, (5, 3)) if kind in ("realize", "depend") else "-", z=2)

    def lab(txt, p, nxt, off):
        if not txt:
            return
        ux, uy = unit(p, nxt)
        px, py = -uy, ux
        ax.text(p[0] + ux * off + px * 0.34, p[1] + uy * off + py * 0.34, txt, fontsize=F_MULT, weight="bold",
                color=C["navy"], ha="center", va="center", zorder=7)

    lab(ls, orig[0], orig[1], 0.95 if start_marker else 0.55)
    lab(le, orig[-1], orig[-2], 0.85 if end_marker else 0.55)
    if name:
        if npos is None:
            a, b = orig[0], orig[1]
            npos = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        tag(ax, npos[0], npos[1], name, size=F_REL, color=C["gray"], style="italic")


# ═════════════════════════ 위치 계산 ═════════════════════════
X = [0.5, 6.1, 11.7, 17.3]          # 도메인 4열
R1, R2, R3 = 23.2, 28.8, 34.4      # 서비스 3열
yR1 = 30.0
ubottom = yR1 - H("User")
yR2 = ubottom - 1.9
yR3 = yR2 - H("TestCase") - 2.3
yR4 = yR3 - max(H("TestResult"), H("Submission")) - 1.9
yR5 = yR4 - H("Review") - 1.5

yA = 30.0
yB = yA - max(H("GradingWorker"), H("EvaluationService")) - 1.5
yC = yB - max(H("GradingService"), H("FeedbackService"), H("FeedbackVerifier")) - 1.7
yD = yC - H("CodeRunner") - 1.2
yE = yD - H("DockerSandboxRunner") - 0.9
yF = yE - H("GeminiFeedbackGenerator") - 0.9

ax.text(39.0, 31.4, "클래스 다이어그램 — AI 기반 프로그래밍 실습 자동 채점·피드백 시스템", ha="right", va="center",
        fontsize=F_TITLE, weight="bold", color=C["navy"])
ax.text(0.5, 30.95, "■ 도메인 모델", fontsize=F_ZONE, weight="bold", color=C["navy"], va="center")
ax.text(R1, 30.95, "■ 서비스 · 포트(인터페이스) · 어댑터", fontsize=F_ZONE, weight="bold", color=C["teal"], va="center")

# ═════════════════════════ 클래스 배치 ═════════════════════════
cls("User", 3.3, yR1)
cls("Course", X[2], yR1)
cls("Student", X[0], yR2)
cls("Instructor", X[1], yR2)
cls("Assignment", X[2], yR2)
cls("TestCase", X[3], yR2)
cls("Submission", X[1], yR3)
cls("TestResult", X[3], yR3)
cls("Feedback", X[2], yR4)
cls("Review", X[3], yR4)
cls("ReviewService", X[3], yR5)

cls("GradingWorker", R1, yA)
cls("EvaluationService", R3, yA)
cls("GradingService", R1, yB)
cls("FeedbackService", R2, yB)
cls("FeedbackVerifier", R3, yB)
cls("CodeRunner", R1, yC)
cls("FeedbackGenerator", R2, yC)
cls("VerificationRule", R3, yC)
cls("DockerSandboxRunner", R1, yD)
cls("FakeCodeRunner", R1, yE)
cls("ClaudeFeedbackGenerator", R2, yD)
cls("GeminiFeedbackGenerator", R2, yE)
cls("RuleBasedFeedbackGenerator", R2, yF)
cls("EvidenceRule", R3, yD)
cls("LeakRule", R3, yE)

# ═════════════════════════ 관계 ═════════════════════════
# 상속
ub = Bt("User")[1]
yt = ub - 0.95
cS = X[0] + 2.2
cI = X[1] + 2.2
rel("inherit", [T("Student"), (cS, yt), (4.1, yt), (4.1, ub)])
rel("inherit", [T("Instructor"), (cI, yt), (6.9, yt), (6.9, ub)])

# 구성 / 집합
y = yR2 - 1.3
rel("comp", [Rt("Assignment", y), Lf("TestCase", y)], "1", "1..*")
rel("aggr", [Bt("Course"), T("Assignment")], "1", "0..*")
y2 = yR3 - 1.5
rel("comp", [Rt("Submission", y2), Lf("TestResult", y2)], "1", "1..*")

# 연관
ys = yR3 - 0.6
rel("assoc", [Bt("Student"), (cS, ys), Lf("Submission", ys)], "1", "0..*", "제출", npos=(4.3, ys + 0.45))
yi = yR2 - 1.5
rel("assoc", [Rt("Instructor", yi), Lf("Assignment", yi)], "1", "0..*", "출제", npos=(X[1] + 4.4 + 0.6, yi + 0.6))
y1 = yR3 - 0.6
xa = X[2] + 1.0
rel("assoc", [Rt("Submission", y1), (xa, y1), (xa, yR2 - H("Assignment"))], "0..*", "1")
y3 = yR3 - 2.3
yfl = yR4 - 1.4
xm = X[1] + 4.4 + 0.6
rel("assoc", [Rt("Submission", y3), (xm, y3), (xm, yfl), Lf("Feedback", yfl)], "1", "0..*")
yrf = yR4 - 1.2
rel("assoc", [Lf("Review", yrf), Rt("Feedback", yrf)], "0..*", "1")
rel("assoc", [T("TestResult"), Bt("TestCase")], "0..*", "1", "기준 케이스",
    npos=(X[3] + 2.2 + 1.3, (yR3 + Bt("TestCase")[1]) / 2))
tag(ax, xm + 1.2, (y3 + yfl) / 2 + 0.4, "AI 피드백", size=F_REL, color=C["gray"], style="italic")
tag(ax, (X[1] + 4.4 + X[3]) / 2 + 0.5, y2 + 0.45, "채점 결과", size=F_REL, color=C["gray"], style="italic")
tag(ax, xa + 1.4, (y1 + yR2 - H("Assignment")) / 2, "대상 과제", size=F_REL, color=C["gray"], style="italic")

# 서비스 영역 연관·집합
rel("assoc", [Bt("GradingService"), T("CodeRunner")], "1", "1")
rel("assoc", [Bt("FeedbackService"), T("FeedbackGenerator")], "1", "1")
yv = yB - 1.0
rel("assoc", [Rt("FeedbackService", yv), Lf("FeedbackVerifier", yv)], "1", "1")
rel("aggr", [Bt("FeedbackVerifier"), T("VerificationRule")], "1", "1..*")

# 의존
rel("depend", [Bt("GradingWorker"), T("GradingService")])
rel("depend", [Rt("GradingWorker", yA - 1.0), (R2 + 1.4, yA - 1.0), (R2 + 1.4, yB)])
rel("depend", [Lf("EvaluationService", yA - 1.0), (R2 + 3.0, yA - 1.0), (R2 + 3.0, yB)])
rel("depend", [T("ReviewService"), Bt("Review")])

# 실체화
for child, parent, trunk in [("DockerSandboxRunner", "CodeRunner", R1 - 0.6), ("FakeCodeRunner", "CodeRunner", R1 - 0.6),
                             ("ClaudeFeedbackGenerator", "FeedbackGenerator", R2 - 0.6),
                             ("GeminiFeedbackGenerator", "FeedbackGenerator", R2 - 0.6),
                             ("RuleBasedFeedbackGenerator", "FeedbackGenerator", R2 - 0.6),
                             ("EvidenceRule", "VerificationRule", R3 - 0.6),
                             ("LeakRule", "VerificationRule", R3 - 0.6)]:
    yc, yp = ymid(child), ymid(parent)
    rel("realize", [(B[child][0], yc), (trunk, yc), (trunk, yp), (B[parent][0], yp)])

# ═════════════════════════ 범례 ═════════════════════════
lg_top = Bt("Submission")[1] - 1.0
lg_h = 9.4
ax.add_patch(Rectangle((0.5, lg_top - lg_h), 9.6, lg_h, fc="white", ec=C["gray"], lw=1.3, zorder=1))
ax.text(0.8, lg_top - 0.5, "관계 표기 범례 (6종)", fontsize=F_ZONE, weight="bold", color=C["navy"], va="center")
legend = [
    ("inherit", "상속 (Generalization)", "실선 + 속 빈 삼각형, 자식 → 부모"),
    ("realize", "실체화 (Realization)", "점선 + 속 빈 삼각형, 구현 → 인터페이스"),
    ("assoc", "연관 (Association)", "실선 + 열린 화살표, 다중도 표기"),
    ("aggr", "집합 (Aggregation)", "속 빈 마름모, 부분이 독립적 수명"),
    ("comp", "구성 (Composition)", "속 찬 마름모, 전체와 함께 소멸"),
    ("depend", "의존 (Dependency)", "점선 + 열린 화살표, 일시적 사용"),
]
for i, (k, t, d) in enumerate(legend):
    yy = lg_top - 1.55 - i * 1.3
    rel(k, [(1.0, yy), (3.7, yy)])
    ax.text(4.2, yy + 0.3, t, fontsize=11.5, weight="bold", color=C["ink"], va="center")
    ax.text(4.2, yy - 0.32, d, fontsize=10, color=C["gray"], va="center")

# ═════════════════════════ 설계 포인트 ═════════════════════════
nb_top = lg_top - lg_h - 0.6
nb_bot = 2.1
ax.add_patch(Rectangle((0.5, nb_bot), 21.2, nb_top - nb_bot, fc=C["gray_l"], ec=C["gray"], lw=1.3, zorder=1))
ax.text(0.8, nb_top - 0.5, "설계 포인트", fontsize=F_ZONE, weight="bold", color=C["navy"], va="center")
notes = [
    "점수는 TestResult 합산(결정론적)으로만 산정하고, 생성형 AI(Gemini·Claude)는 설명 생성에만 사용합니다.",
    "생성·검증이 반복 실패하면 RuleBasedFeedbackGenerator로 폴백합니다 (치환 가능성).",
    "FeedbackVerifier는 VerificationRule 목록(형식·진단·근거 대조·정답 유출)을 순회해 결과를 집계합니다.",
    "검토 대상 Feedback만 Review(사람 확인)를 거쳐 승인되면 공개됩니다.",
    "새 실행기는 CodeRunner, 새 검증 규칙은 VerificationRule 구현체를 추가해 확장합니다.",
]
for i, n in enumerate(notes):
    ax.text(0.8, nb_top - 1.25 - i * 0.62, "• " + n, fontsize=10.6, color=C["ink"], va="center")

# ═════════════════════════ SOLID 위반 의심 지점과 개선 ═════════════════════════
vb_top = nb_bot - 0.5
vb_bot = -1.4
ax.add_patch(Rectangle((0.5, vb_bot), 21.2, vb_top - vb_bot, fc="white", ec=C["navy"], lw=1.5, zorder=1))
ax.text(0.8, vb_top - 0.45, "SOLID 위반 의심 지점과 개선", fontsize=F_ZONE, weight="bold", color=C["navy"], va="center")
viol = [
    ("① SRP·OCP (개선 완료)",
     "위반 의심: ClaudeFeedbackGenerator가 API 호출과 프롬프트 작성을 함께 맡아, Gemini 생성기를 추가하면 프롬프트 코드를 복사해야 했습니다. "
     "개선(커밋 01b7da3): 프롬프트를 공용 모듈 prompt.py로 분리하고 생성기는 API 호출만 맡도록 했습니다. "
     "효과: 이후 프롬프트 개선(fb-v3)은 prompt.py 한 곳만 고쳤고 두 생성기는 수정하지 않았습니다."),
    ("② OCP (개선 방향)",
     "위반 의심: sandbox/judge.py의 run_command가 언어별 조건문을 가져 새 언어를 추가하면 함수를 고쳐야 합니다. "
     "개선 방향: 소스 파일·컴파일 명령처럼 실행 명령도 언어별 설정 표로 옮깁니다(언어 3개라 현재는 유지)."),
]
yy = vb_top - 1.05
for head, body in viol:
    ax.text(0.8, yy, head, fontsize=10.8, weight="bold", color=C["teal"], va="top")
    wrapped = textwrap.fill(body, 118, break_long_words=False)
    ax.text(4.6, yy, wrapped, fontsize=10, color=C["ink"], va="top", linespacing=1.35)
    yy -= 0.42 * len(wrapped.splitlines()) + 0.35

# ═════════════════════════ SOLID 점검표 ═════════════════════════
tx = R1 - 0.6
ty = yF - H("RuleBasedFeedbackGenerator") - 1.4
cw = [2.7, 10.5, 2.3]
tw = sum(cw)
ax.text(tx, ty + 0.55, "SOLID 원칙 점검표", fontsize=14, weight="bold", color=C["navy"], va="center")
ax.add_patch(Rectangle((tx, ty - 0.8), tw, 0.8, fc=C["navy"], ec=C["navy"], zorder=3))
for x0, t in zip([tx, tx + cw[0], tx + cw[0] + cw[1]], ["원칙", "적용 위치 및 근거", "점검 결과"]):
    ax.text(x0 + 0.2, ty - 0.4, t, color="white", fontsize=11.5, weight="bold", va="center", zorder=4)
solid = [
    ("S", "단일 책임\n(SRP)",
     "채점(GradingService), 피드백(FeedbackService), 검증(FeedbackVerifier), 검토(ReviewService), 평가(EvaluationService)를 서비스별로 분리했습니다. 생성기의 프롬프트 작성 책임은 prompt.py로 분리했습니다(왼쪽 아래 ①).", "개선 후\n충족"),
    ("O", "개방-폐쇄\n(OCP)",
     "새 실행기는 CodeRunner, 새 AI는 FeedbackGenerator, 새 검증 규칙은 VerificationRule 구현체를 추가하며 기존 서비스는 수정하지 않습니다.", "충족"),
    ("L", "리스코프 치환\n(LSP)",
     "DockerSandboxRunner와 FakeCodeRunner, Claude·Gemini·RuleBased 생성기는 같은 규약을 지켜 서로 치환됩니다.", "충족"),
    ("I", "인터페이스 분리\n(ISP)",
     "CodeRunner, FeedbackGenerator, VerificationRule을 역할별 소형 인터페이스로 나눠 불필요한 의존이 없습니다.", "충족"),
    ("D", "의존성 역전\n(DIP)",
     "서비스는 domain/ports.py의 포트에 의존하고, 구현체는 Composition Root(app/bootstrap.py)에서 조립해 주입합니다. import-linter로 강제합니다.", "충족"),
]
rh = 1.85
for i, (letter, nm, desc, res) in enumerate(solid):
    y1_ = ty - 0.8 - i * rh
    ax.add_patch(Rectangle((tx, y1_ - rh), tw, rh, fc=C["gray_l"] if i % 2 == 0 else "white", ec=C["gray"], lw=0.9,
                           zorder=2))
    ax.text(tx + 0.25, y1_ - rh / 2, letter, fontsize=24, weight="bold", color=C["navy"], va="center", zorder=4)
    ax.text(tx + 1.0, y1_ - rh / 2, nm, fontsize=10.6, color=C["ink"], va="center", zorder=4, linespacing=1.3)
    ax.text(tx + cw[0] + 0.2, y1_ - rh / 2, textwrap.fill(desc, 40, break_long_words=False), fontsize=10.4,
            color=C["ink"], va="center", zorder=4, linespacing=1.4)
    ax.text(tx + cw[0] + cw[1] + cw[2] / 2, y1_ - rh / 2, res, fontsize=12.5, weight="bold", color=C["teal"],
            ha="center", va="center", zorder=4)
bottom = ty - 0.8 - len(solid) * rh
ax.text(tx, bottom - 0.3,
        textwrap.fill("※ 구현 후 코드 기준으로 재점검한 결과입니다(ruff·mypy·import-linter 통과). "
                      "개선 메모: 언어별 컴파일·실행 명령은 sandbox/judge.py에 모여 있어 언어가 늘면 분리합니다.", 66),
        fontsize=10, color=C["gray"], va="top", linespacing=1.4)

save(fig, os.path.join(DOCS, "클래스_다이어그램.png"))
