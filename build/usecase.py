"""유스케이스 다이어그램 생성."""
import os

from common import *  # noqa: F401,F403

XL, YL = (0, 20), (-1.5, 12.8)
fig, ax = canvas(XL, YL, scale=0.62)

# 시스템 경계
ax.add_patch(Rectangle((3.4, 0.2), 12.4, 12.1, fill=False, ec=C["navy"], lw=2.2))
ax.text(9.6, 11.95, "AI 기반 프로그래밍 실습 자동 채점·피드백 시스템", ha="center", va="center",
        fontsize=13.5, weight="bold", color=C["navy"])

A, B = 2.2, 0.55  # 타원 반지름
UC = {}


def uc(key, x, y, label, kind="plain"):
    fc = {"plain": C["navy_l"], "ai": C["teal_l"], "human": C["amber_l"]}[kind]
    ec = {"plain": C["navy"], "ai": C["teal"], "human": C["amber"]}[kind]
    ax.add_patch(Ellipse((x, y), 2 * A, 2 * B, fc=fc, ec=ec, lw=1.6, zorder=4))
    ax.text(x, y, label, ha="center", va="center", fontsize=10, color=C["ink"], zorder=5, linespacing=1.25)
    UC[key] = (x, y)


X1, X2 = 6.2, 12.0
# 학생
uc("02", X1, 10.2, "UC-02\n과제 조회")
uc("03", X1, 9.0, "UC-03\n코드 제출")
uc("04", X1, 7.8, "UC-04\n채점 결과·이력 조회")
uc("05", X1, 6.6, "UC-05\nAI 피드백 확인", "ai")
# 교수
uc("07", X1, 5.0, "UC-06\n과제·테스트케이스 관리")
uc("08", X1, 3.7, "UC-07\nAI 피드백 검토·승인", "human")
uc("09", X1, 2.4, "UC-08\n통계·정확도 리포트 조회")
# 관리자
uc("10", X1, 1.0, "UC-09\n사용자·가상 데이터 관리")
# 처리 흐름
uc("01", X2, 11.0, "UC-01\n로그인")
uc("11", X2, 9.0, "UC-10\n샌드박스 채점 실행")
uc("12", X2, 7.2, "UC-11\nAI 피드백 생성", "ai")
uc("13", X2, 5.4, "UC-12\n피드백 자동 검증", "ai")
uc("14", X2, 2.9, "UC-13\nAI 정확도 측정 실행", "ai")


def actor(x, y, label):
    ax.add_patch(Circle((x, y + 0.62), 0.27, fc="white", ec=C["ink"], lw=1.6, zorder=4))
    line(ax, [(x, y + 0.35), (x, y - 0.25)], color=C["ink"], lw=1.6)
    line(ax, [(x - 0.42, y + 0.1), (x + 0.42, y + 0.1)], color=C["ink"], lw=1.6)
    line(ax, [(x, y - 0.25), (x - 0.35, y - 0.8)], color=C["ink"], lw=1.6)
    line(ax, [(x, y - 0.25), (x + 0.35, y - 0.8)], color=C["ink"], lw=1.6)
    ax.text(x, y - 1.15, label, ha="center", va="center", fontsize=11, weight="bold", color=C["ink"])


def sysbox(x, y, label):
    ax.add_patch(Rectangle((x - 1.3, y - 0.6), 2.6, 1.2, fc=C["gray_l"], ec=C["gray"], lw=1.6, zorder=4))
    ax.text(x, y, "«외부 시스템»\n" + label, ha="center", va="center", fontsize=10, color=C["ink"], zorder=5,
            linespacing=1.3)


AX = {"student": (1.6, 8.4), "inst": (1.6, 4.5), "admin": (1.6, 1.5)}
actor(*AX["student"], "학생")
actor(*AX["inst"], "교수/조교")
actor(*AX["admin"], "관리자")
EX = {"sandbox": (18.4, 9.0), "claude": (18.4, 5.0)}
sysbox(*EX["sandbox"], "Docker 샌드박스")
sysbox(*EX["claude"], "Claude API")


def assoc(frm, key):
    fx, fy = frm
    cx, cy = UC[key]
    p = ell_pt(cx, cy, A, B, fx, fy)
    line(ax, [(fx + 0.45, fy + 0.1), p], color=C["line"], lw=1.2, z=3)


for k in ("02", "03", "04", "05"):
    assoc(AX["student"], k)
for k in ("07", "08", "09"):
    assoc(AX["inst"], k)
assoc(AX["admin"], "10")


def ext_assoc(ex, key, side="left"):
    ex_x, ex_y = ex
    cx, cy = UC[key]
    p = ell_pt(cx, cy, A, B, ex_x, ex_y)
    line(ax, [(ex_x - 1.3, ex_y), p], color=C["line"], lw=1.2, z=3)


ext_assoc(EX["sandbox"], "11")
ext_assoc(EX["claude"], "12")
ext_assoc(EX["claude"], "14")


def rel(a, b, label):
    ax_, ay_ = UC[a]
    bx_, by_ = UC[b]
    p = ell_pt(ax_, ay_, A, B, bx_, by_)
    q = ell_pt(bx_, by_, A, B, ax_, ay_)
    arrow(ax, p, q, color=C["gray"], ls=(0, (5, 3)), lw=1.3, ms=13)
    tag(ax, (p[0] + q[0]) / 2, (p[1] + q[1]) / 2, label, size=8.5, color=C["gray"], style="italic")


rel("03", "11", "«include»")
rel("11", "12", "«include»")
rel("12", "13", "«include»")
rel("02", "01", "«include»")
rel("08", "13", "«extend»")
rel("14", "09", "«extend»")

ax.text(9.6, -0.55,
        "※ UC-03~UC-09도 UC-01(로그인)을 «include»합니다 (도식 단순화를 위해 생략).\n"
        "UC-07은 검증 경고·신뢰도 저하 시에만 UC-12를 «extend»합니다 (사람 확인 단계).",
        ha="center", va="center", fontsize=8.5, color=C["gray"], linespacing=1.4)

# 범례
lx, ly = 16.3, 12.0
for i, (fc, ec, t) in enumerate([(C["navy_l"], C["navy"], "일반 기능"),
                                  (C["teal_l"], C["teal"], "AI 관련 기능"),
                                  (C["amber_l"], C["amber"], "사람 확인 단계")]):
    ax.add_patch(Rectangle((lx, ly - i * 0.55 - 0.15), 0.4, 0.3, fc=fc, ec=ec, lw=1.2))
    ax.text(lx + 0.55, ly - i * 0.55, t, va="center", fontsize=9, color=C["ink"])

save(fig, os.path.join(IMG, "usecase.png"))
