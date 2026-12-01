"""문서용 다이어그램 공통 유틸 (matplotlib 기반, 한글 폰트: 맑은 고딕)."""
import math
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager as fm  # noqa: E402
from matplotlib.patches import Circle, Ellipse, Polygon, Rectangle  # noqa: E402

for _f in ("malgun.ttf", "malgunbd.ttf"):
    fm.fontManager.addfont(os.path.join("C:/Windows/Fonts", _f))
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

C = dict(
    ink="#1E293B",
    navy="#1F3A5F",
    navy_l="#E8EEF7",
    teal="#0F766E",
    teal_l="#E3F3F0",
    amber="#B45309",
    amber_l="#FEF1DC",
    gray="#64748B",
    gray_l="#F1F5F9",
    line="#334155",
    red="#B91C1C",
    white="#FFFFFF",
)

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.normpath(os.path.join(HERE, "..", "img"))      # 다이어그램 이미지 출력 폴더
DOCS = os.path.normpath(os.path.join(HERE, "..", "docs"))    # 최종 산출물(docx, png) 출력 폴더


def canvas(xlim, ylim, scale=0.8):
    """데이터 좌표 1단위 = scale 인치. 가로세로 비율이 좌표와 일치하도록 만든다."""
    w = (xlim[1] - xlim[0]) * scale
    h = (ylim[1] - ylim[0]) * scale
    fig = plt.figure(figsize=(w, h), dpi=150)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    return fig, ax


def save(fig, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)
    print("saved", path)


def arrow(ax, p, q, color=None, lw=1.4, style="->", ls="-", ms=14, z=3):
    ax.annotate(
        "",
        xy=q,
        xytext=p,
        arrowprops=dict(
            arrowstyle=style,
            color=color or C["line"],
            lw=lw,
            linestyle=ls,
            shrinkA=0,
            shrinkB=0,
            mutation_scale=ms,
        ),
        zorder=z,
    )


def line(ax, pts, color=None, lw=1.4, ls="-", z=2):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    ax.plot(xs, ys, color=color or C["line"], lw=lw, ls=ls, zorder=z, solid_capstyle="butt")


def ell_pt(cx, cy, a, b, tx, ty):
    """타원(cx,cy,a,b)의 경계 중 (tx,ty) 방향 점."""
    dx, dy = tx - cx, ty - cy
    t = 1.0 / math.sqrt((dx / a) ** 2 + (dy / b) ** 2)
    return cx + dx * t, cy + dy * t


def tag(ax, x, y, s, size=8.5, color=None, **kw):
    ax.text(
        x,
        y,
        s,
        ha="center",
        va="center",
        fontsize=size,
        color=color or C["ink"],
        bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none"),
        zorder=6,
        **kw,
    )
