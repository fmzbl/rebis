"""Rebuild the manuscript's vector diagrams from the implemented equations."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import numpy as np

OUT = Path(__file__).resolve().parents[1] / "figures"
INK = "#213340"
BLUE = "#286C8D"
TEAL = "#227B75"
PURPLE = "#795878"
GOLD = "#99672E"
GRAY = "#667580"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 12, "text.color": INK,
    "pdf.fonttype": 42, "svg.fonttype": "none",
})


def canvas(width=12, height=7, inches=(9.4, 5.5)):
    fig, ax = plt.subplots(figsize=inches)
    fig.subplots_adjust(left=.012, right=.988, bottom=.015, top=.985)
    ax.set(xlim=(0, width), ylim=(0, height))
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, color=BLUE, fill="#EFF5F8", size=12):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.035,rounding_size=0.09",
        linewidth=1.35, edgecolor=color, facecolor=fill, zorder=3,
    ))
    ax.text(x+w/2, y+h/2, text, ha="center", va="center",
            fontsize=size, linespacing=1.4, zorder=4)


def arrow(ax, start, end, color=INK, style="-|>", bend=0, dashed=False):
    ax.add_patch(FancyArrowPatch(
        start, end, arrowstyle=style, mutation_scale=12,
        linewidth=1.35, color=color, connectionstyle=f"arc3,rad={bend}",
        linestyle="--" if dashed else "-", zorder=2,
    ))


def route(ax, points, color=INK, dashed=False):
    xs, ys = zip(*points[:-1])
    ax.plot(xs, ys, color=color, lw=1.35, ls="--" if dashed else "-", zorder=2)
    arrow(ax, points[-2], points[-1], color=color, dashed=dashed)


def save(fig, name):
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / f"{name}.pdf", metadata={"Title": name.replace("_", " ")})
    plt.close(fig)


def care():
    fig, ax = canvas()
    box(ax, .25, 5.55, 2.75, 1.1, "Observed history\n"+r"$H_t=\{A_\tau,Y_\tau\}_{\tau\leq t}$")
    box(ax, 4.15, 5.55, 3.0, 1.1, "Recurrent predictor\nlearned from outcomes", TEAL, "#EFF7F4")
    box(ax, 8.3, 5.55, 3.45, 1.1, "Benefit probabilities\n"+r"$p_{t,a}=P(\Theta_{t+1,a}=1\mid H_t)$", size=11)
    arrow(ax, (3.02, 6.1), (4.11, 6.1))
    arrow(ax, (7.18, 6.1), (8.26, 6.1))
    box(ax, .25, 2.45, 4.75, 1.7,
        "Observed-report training loss\n"
        +r"$q_{t,a}=0.1+0.8p_{t,a}$"+"\n"
        +r"$\mathrm{BCE}(q_{t,A_{t+1}},Y_{t+1})$",
        PURPLE, "#F6F1F6")
    box(ax, 7.0, 2.45, 4.75, 1.7,
        "Costly-care decision\n"
        +r"$L(a)=2p_{t,a}-1-0.5c_{t+1,a}$"+"\n"
        "Best permitted positive score; else abstain",
        GOLD, "#FBF5EB", size=11)
    route(ax, [(9.45, 5.51), (9.45, 4.9), (2.63, 4.9), (2.63, 4.2)], PURPLE)
    route(ax, [(10.7, 5.51), (10.7, 4.65), (9.38, 4.65), (9.38, 4.2)], GOLD)
    ax.text(3.6, 4.66, "Learning", fontsize=10, color=PURPLE)
    ax.text(10.8, 4.8, "Decision", fontsize=10, color=GOLD)
    box(ax, .25, .45, 4.75, 1.1,
        "Next randomized action and report\n"+r"$A_{t+1},\,Y_{t+1}$",
        GRAY, "#F5F7F8")
    box(ax, 7.0, .45, 4.75, 1.1,
        "Externally supplied cost and permission\n"+r"$c_{t+1,a},\,m_{t+1,a}$",
        GRAY, "#F5F7F8", size=11)
    arrow(ax, (2.63, 1.6), (2.63, 2.4), PURPLE)
    arrow(ax, (9.38, 1.6), (9.38, 2.4), GOLD)
    save(fig, "care_computation")


def architecture():
    fig, ax = canvas(height=7.2, inches=(9.4, 5.6))
    nodes = [
        (.2, 1.65, "Task input\nbytes / history"),
        (2.25, 1.9, "Embedding /\ninput projection"),
        (4.55, 1.65, "Residual\nblock 1"),
        (6.6, 1.65, "Residual\nblock 2"),
        (8.65, 3.15, "Final norm + task head\n256 byte / 4 care logits"),
    ]
    for x, w, label in nodes:
        box(ax, x, 5.45, w, 1.1, label, size=11)
    for (x, w, _), (nx, _, _) in zip(nodes, nodes[1:]):
        arrow(ax, (x+w+.04, 6.0), (nx-.04, 6.0))
    ax.text(6, 4.84, "Shared architecture; language and care have separately trained weights",
            ha="center", fontsize=11, color=GRAY)
    ax.add_patch(FancyBboxPatch(
        (.2, .45), 11.6, 3.75, boxstyle="round,pad=0.02,rounding_size=0.08",
        facecolor="#FAFBFC", edgecolor="#AFBCC4", linestyle="--", linewidth=1.15,
    ))
    ax.text(.45, 3.83, "Inside each residual block", weight="bold", fontsize=12)
    box(ax, 1.4, 1.25, 3.25, 1.7,
        "LayerNorm\npaired recurrent operator\noutput projection",
        TEAL, "#EFF7F4", size=11)
    box(ax, 6.9, 1.25, 2.85, 1.7,
        "LayerNorm\nlinear → GELU → linear\nwidth C → 2C → C",
        BLUE, "#EFF5F8", size=11)
    for x in [5.65, 10.8]:
        ax.text(x, 2.1, "+", fontsize=23, ha="center", va="center",
                bbox=dict(boxstyle="circle,pad=.02", facecolor="white",
                          edgecolor=INK, linewidth=1.1), zorder=4)
    ax.text(.48, 2.1, r"$x$", fontsize=16, ha="center", va="center")
    arrow(ax, (.75, 2.1), (1.35, 2.1))
    arrow(ax, (4.7, 2.1), (5.41, 2.1))
    arrow(ax, (5.9, 2.1), (6.85, 2.1))
    arrow(ax, (9.8, 2.1), (10.55, 2.1))
    arrow(ax, (11.06, 2.1), (11.57, 2.1))
    route(ax, [(1.0, 2.1), (1.0, 3.25), (5.65, 3.25), (5.65, 2.42)])
    route(ax, [(6.3, 2.1), (6.3, 3.25), (10.8, 3.25), (10.8, 2.42)])
    ax.text(3.02, .8, r"$z_t=A_tz_{t-1}+b_t$", ha="center", fontsize=12, color=TEAL)
    ax.text(8.32, .8, "Pointwise feedforward", ha="center", fontsize=11, color=BLUE)
    save(fig, "recurrent_architecture")


def operators():
    fig, ax = canvas(height=6.7, inches=(9.4, 5.25))
    ax.text(6, 6.33,
            r"Shared proposal: $\bar z_t=D_tz_{t-1}+(I-D_t)v_t$",
            ha="center", fontsize=14)
    ax.plot([6, 6], [.25, 5.83], color="#D6DFE4", lw=1)
    ax.text(2.9, 5.6, "A   Reciprocal exchange", ha="center", weight="bold", fontsize=13)
    ax.text(9.08, 5.6, "B   Gated reflection", ha="center", weight="bold", fontsize=13)
    for y, bar, state in [(3.55, r"$\bar h_t$", r"$h_t$"), (1.85, r"$\bar s_t$", r"$s_t$")]:
        box(ax, .4, y, 1.25, .85, bar, size=17)
        box(ax, 3.58, y, 1.45, .85, state, TEAL, "#EFF7F4", size=17)
        arrow(ax, (1.7, y+.425), (3.53, y+.425))
    arrow(ax, (4.06, 2.76), (4.06, 3.48), TEAL)
    arrow(ax, (4.57, 3.48), (4.57, 2.76), TEAL)
    ax.text(3.76, 3.1, r"$\kappa_t$", ha="center", fontsize=13, color=TEAL)
    ax.text(4.95, 3.1, r"$\eta_t$", ha="center", fontsize=13, color=TEAL)
    ax.text(2.65, 4.85, "Two completed values constrain one another",
            ha="center", fontsize=10)
    ax.text(2.85, 1.27, "One simultaneous linear solve", ha="center", fontsize=11, color=GRAY)
    ax.text(2.85, .58,
            r"$h_t-s_t=(\bar h_t-\bar s_t)/(1+\kappa_t+\eta_t)$",
            ha="center", fontsize=11)
    origin = np.array([9.0, 2.6])
    scale = 2.05
    arrow(ax, origin+[-2.15, 0], origin+[2.15, 0], GRAY, style="<->")
    arrow(ax, origin+[0, -.7], origin+[0, 2.23], GRAY)
    ax.text(11.27, 2.6, r"$u$", va="center", fontsize=13, color=GRAY)
    ax.text(9.16, 4.71, r"$u^\perp$", fontsize=12, color=GRAY)
    proposal = np.array([.8, .65])
    u = np.array([1., 0.])
    g = .85
    reflected = (np.eye(2)-2*g*np.outer(u, u)) @ proposal
    tip = origin+scale*proposal
    new_tip = origin+scale*reflected
    ax.plot([new_tip[0], tip[0]], [new_tip[1], tip[1]], "--", color="#BBC7CF", lw=1)
    arrow(ax, origin, tip, BLUE)
    arrow(ax, origin, new_tip, PURPLE)
    ax.text(tip[0]+.08, tip[1]+.12, r"$\bar z_t$", color=BLUE, fontsize=15)
    ax.text(new_tip[0]-.15, new_tip[1]+.13, r"$R_t\bar z_t$", color=PURPLE,
            fontsize=13, ha="center")
    ax.text(9.05, 1.52, "Illustrative gate g = 0.85", ha="center", fontsize=10, color=GRAY)
    ax.text(9.05, .91, r"$R_t=I-2g_tu_tu_t^\top$", ha="center", fontsize=13)
    ax.text(9.05, .35, r"Eigenvalues: $1$ and $1-2g_t$", ha="center", fontsize=11)
    save(fig, "paired_operators")


def protected_write():
    fig, ax = canvas(height=7.4, inches=(9.4, 5.8))
    box(ax, .25, 5.9, 3.15, 1.0, "Previous read query\n"+r"$r_t=q_{t-1}$", PURPLE, "#F6F1F6")
    box(ax, 4.35, 5.9, 3.15, 1.0, "Current key + write strength\n"+r"$k_t,\ \kappa_t$", size=11)
    box(ax, 8.45, 5.9, 3.3, 1.0, "Decayed memory + new value\n"+r"$\bar S_t=\alpha_tS_{t-1},\ v_t$", size=11)
    box(ax, .25, 3.55, 3.15, 1.4, "Preservation metric\n"+r"$P_t=I-\gamma_t r_tr_t^\top$", PURPLE, "#F6F1F6")
    box(ax, 4.35, 3.55, 3.15, 1.4, "Write address\n"+r"$a_t=\frac{\kappa_tP_tk_t}{1+\kappa_tk_t^\top P_tk_t}$", TEAL, "#EFF7F4")
    box(ax, 8.45, 3.55, 3.3, 1.4, "Prediction residual\n"+r"$e_t=v_t-\bar S_tk_t$", TEAL, "#EFF7F4")
    for x in [1.825, 5.925, 10.1]:
        arrow(ax, (x, 5.85), (x, 5.0))
    arrow(ax, (3.45, 4.25), (4.3, 4.25), PURPLE)
    route(ax, [(7.55, 6.4), (7.95, 6.4), (7.95, 4.25), (8.4, 4.25)])
    box(ax, 4.35, .45, 7.4, 1.65, "Revise memory, then read with the current query\n"
        +r"$S_t=\bar S_t+e_ta_t^\top$"+"\n"
        +r"Read $S_tq_t$; apply output gate and projection",
        BLUE, "#EFF5F8", size=12)
    route(ax, [(5.925, 3.5), (5.925, 2.15)], TEAL)
    route(ax, [(10.1, 3.5), (10.1, 2.15)], TEAL)
    ax.text(1.825, 1.45, "Soft protection\npermits revision\n"+r"$0\leq\gamma_t<0.95$",
            ha="center", va="center", fontsize=12, color=PURPLE, linespacing=1.5)
    save(fig, "protected_write")


if __name__ == "__main__":
    care()
    architecture()
    operators()
    protected_write()
