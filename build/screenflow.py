"""화면 흐름도 생성."""
import os

from common import *  # noqa: F401,F403

XL, YL = (-0.5, 24.5), (-0.6, 14.1)
fig, ax = canvas(XL, YL, scale=0.55)

# 역할별 스윔레인
lanes = [
    (8.2, 13.2, "학생", C["navy_l"]),
    (1.9, 8.0, "교수/조교", C["amber_l"]),
    (-0.4, 1.7, "관리자", C["gray_l"]),
]
for y0, y1, name, fc in lanes:
    ax.add_patch(Rectangle((4.3, y0), 20.0, y1 - y0, fc=fc, ec=C["gray"], lw=1.0, alpha=0.7, zorder=0))
    ax.text(24.1, y1 - 0.3, name, fontsize=11, weight="bold", color=C["ink"], va="center", ha="right", zorder=1)

BW, BH = 3.2, 1.4
S = {}


def screen(key, x, y, title, color="navy"):
    ec = {"navy": C["navy"], "teal": C["teal"], "amber": C["amber"], "gray": C["gray"]}[color]
    ax.add_patch(Rectangle((x - BW / 2, y - BH / 2), BW, BH, fc="white", ec=ec, lw=1.8, zorder=3))
    ax.add_patch(Rectangle((x - BW / 2, y + BH / 2 - 0.4), BW, 0.4, fc=ec, ec=ec, zorder=4))
    ax.text(x, y + BH / 2 - 0.2, key, ha="center", va="center", color="white", fontsize=9.5, weight="bold", zorder=5)
    ax.text(x, y - 0.12, title, ha="center", va="center", fontsize=10, color=C["ink"], zorder=5, linespacing=1.3)
    S[key] = (x, y)


def edge(a, b, label="", sa="r", sb="l", via=None, ls="-", lpos=None, color=None):
    ax0, ay0 = S[a]
    bx0, by0 = S[b]

    def anchor(x, y, side, off=0.0):
        return {"l": (x - BW / 2, y + off), "r": (x + BW / 2, y + off),
                "t": (x + off, y + BH / 2), "b": (x + off, y - BH / 2)}[side]

    p = anchor(ax0, ay0, sa)
    q = anchor(bx0, by0, sb)
    pts = [p] + (via or []) + [q]
    if len(pts) > 2:
        line(ax, pts[:-1], color=color or C["line"], lw=1.5, ls=ls)
        arrow(ax, pts[-2], pts[-1], color=color or C["line"], lw=1.5, ls=ls)
    else:
        arrow(ax, p, q, color=color or C["line"], lw=1.5, ls=ls)
    if label:
        if lpos is None:
            lpos = ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
        tag(ax, lpos[0], lpos[1], label, size=8.5, color=C["gray"])


# 로그인
screen("S01", 2.0, 6.6, "로그인\n(역할별 라우팅)", "gray")

# 학생
screen("S02", 6.5, 10.8, "과제 목록")
screen("S03", 11.5, 10.8, "과제 상세·\n코드 제출(에디터)")
screen("S04", 16.5, 10.8, "채점 진행·결과", "navy")
screen("S05", 21.5, 10.8, "AI 피드백 상세\n(힌트 단계별)", "teal")
screen("S06", 6.5, 8.9, "제출 이력")

# 교수
screen("S07", 6.5, 5.0, "교수 대시보드\n(제출 현황·통계)", "amber")
screen("S08", 11.5, 7.0, "과제 관리\n(생성·수정)", "amber")
screen("S09", 16.5, 7.0, "테스트케이스\n관리", "amber")
screen("S10", 11.5, 5.0, "AI 피드백\n검토 큐", "amber")
screen("S11", 16.5, 5.0, "검토 상세\n(승인·수정·반려)", "amber")
screen("S12", 11.5, 3.0, "AI 정확도\n리포트", "teal")

# 관리자
screen("S13", 6.5, 0.65, "사용자·가상 데이터\n관리", "gray")

# 로그인 → 각 역할
edge("S01", "S02", "학생", sa="t", sb="l", via=[(2.0, 10.8)], lpos=(2.0, 9.0))
edge("S01", "S07", "교수/조교", sa="r", sb="l", lpos=(4.0, 5.9),
     via=[(3.6, 6.6), (3.6, 5.0)])
edge("S01", "S13", "관리자", sa="b", sb="l", via=[(2.0, 0.65)], lpos=(2.0, 3.0))

# 학생 흐름
edge("S02", "S03", "과제 선택")
edge("S03", "S04", "제출", lpos=(14.0, 11.15))
edge("S04", "S05", "피드백 보기")
edge("S02", "S06", "이력", sa="b", sb="t")
edge("S06", "S04", "결과 보기", sa="r", sb="b", via=[(16.5, 8.9)], lpos=(11.5, 8.9))
S05_top = (21.5, 10.8 + BH / 2)
S03_top = (11.5, 10.8 + BH / 2)
line(ax, [S05_top, (21.5, 12.6), (11.5, 12.6)], color=C["line"], lw=1.5)
arrow(ax, (11.5, 12.6), S03_top, color=C["line"], lw=1.5)
tag(ax, 16.5, 12.6, "재제출 (횟수 제한 내)", size=8.5, color=C["gray"])

# 교수 흐름
edge("S07", "S08", "과제 관리", sa="r", sb="l", via=[(8.7, 5.0), (8.7, 7.0)], lpos=(9.3, 7.0))
edge("S07", "S10", "검토 대기", sa="r", sb="l", lpos=(9.3, 5.0))
edge("S07", "S12", "정확도", sa="r", sb="l", via=[(8.7, 5.0), (8.7, 3.0)], lpos=(9.3, 3.0))
edge("S08", "S09", "테스트 등록")
edge("S10", "S11", "건 선택")

# 승인 결과가 학생에게 공개
arrow(ax, (18.1, 5.3), (21.5, 10.1), color=C["teal"], lw=1.5, ls=(0, (5, 3)))
tag(ax, 20.2, 7.6, "승인된 피드백\n학생에게 공개", size=8.5, color=C["teal"])

ax.text(12.0, 13.6, "화면 흐름도 (역할별)", ha="center", va="center", fontsize=14, weight="bold", color=C["navy"])

save(fig, os.path.join(IMG, "screenflow.png"))
