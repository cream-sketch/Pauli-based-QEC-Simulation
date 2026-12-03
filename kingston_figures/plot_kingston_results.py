"""
Figures and LaTeX tables for the IBM Kingston factory results (README.md, run 2026-12-02).

    python plot_kingston_results.py
        -> kingston_out/fig_factory_tradeoff.pdf/.png     acceptance vs. output fidelity
           kingston_out/fig_factory_resources.pdf/.png    cost of one accepted output
           kingston_out/fig_logical_primitives.pdf/.png   distance-3 logical primitives
           kingston_out/tables.tex                        four tables (needs \\usepackage{booktabs})

Every number is copied from README.md into section 1. The script checks the numbers
against each other (acceptance = accepted/attempts, attempts = 1/acceptance, ...) before
plotting, so a typo stops it with an AssertionError.
"""
import os
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.transforms import blended_transform_factory
from matplotlib.ticker import FixedLocator, FuncFormatter, LogLocator, NullFormatter, NullLocator

OUT = "kingston_out"

# ============================================================================ 1. DATA
RAW_RESOURCE_F = 74.72   # raw logical resource fidelity from the IBM Kingston counts (%)

# (model, circuit, probe) -> (accepted, attempts, acceptance as printed (%), fidelity (%))
RUNS = {
    ("physical", "before", "plus"): (2083, 320000, "0.651", 84.49),
    ("physical", "before", "bell"): (2037, 320000, "0.637", 88.38),
    ("encoded",  "before", "plus"): (1908, 300000, "0.636", 48.51),
    ("encoded",  "before", "bell"): (1877, 300000, "0.626", 65.67),
    ("physical", "after",  "plus"): (62426, 160000, "39.016", 93.71),
    ("physical", "after",  "bell"): (62785, 160000, "39.241", 92.31),
    ("encoded",  "after",  "plus"): (19238, 300000, "6.413", 50.63),
    ("encoded",  "after",  "bell"): (18763, 300000, "6.254", 54.99),
}

# Cost of one accepted output (None = not reported for that model).
RESOURCES = {
    ("physical", "before"): dict(attempts=153.62, raw=2304.37, cz=61142.58, time_ms=9.9936, src=None),
    ("physical", "after"):  dict(attempts=2.56,   raw=38.45,   cz=353.70,   time_ms=0.1009, src=None),
    ("encoded",  "before"): dict(attempts=157.23, raw=2358.49, cz=None,     time_ms=None,   src=3119.70),
    ("encoded",  "after"):  dict(attempts=15.59,  raw=233.91,  cz=None,     time_ms=None,   src=309.41),
}
RESOURCE_PROBE = "plus"   # the resource table uses the plus-probe acceptance
RAW_PER_ATTEMPT = 15      # raw states per attempt (raw states = 15 x expected attempts)
SOURCE_YIELD = 0.756      # source-preparation yield of the encoded model

# Bell-probe residual of the physical T injection (4,096 shots).
F_AVG_T = 99.637                                       # average gate fidelity (%)
PAULI_T = {"I": 0.99455, "X": 0.0, "Y": 0.0, "Z": 0.00545}

# Distance-3 logical primitives (1,000,000 shots each): name, infidelity (%), no-syndrome fraction, kind.
PRIMITIVES = [
    ("H",     0.000267, 0.9970, "gate"),
    ("S",     0.646067, 0.9508, "gate"),
    ("CNOT",  3.345920, 0.7196, "gate"),
    ("idle",  0.154267, 0.8940, "idle"),
    ("prepZ", 5.220300, 0.7845, "prep"),
    ("prepX", 3.794100, 0.7403, "prep"),
    ("measZ", 0.359900, 0.8789, "meas"),
    ("measX", 0.285400, 0.8762, "meas"),
]
PRIM_TEX = {"prepZ": "prep$_Z$", "prepX": "prep$_X$", "measZ": "meas$_Z$", "measX": "meas$_X$"}


def acc(model, circuit, probe):
    """Acceptance in % from the raw counts."""
    a, n, _, _ = RUNS[(model, circuit, probe)]
    return 100.0 * a / n


def reductions(model):
    """before/after ratio of every cost in RESOURCES. Costs proportional to 1/acceptance use the counts."""
    b, a = RESOURCES[(model, "before")], RESOURCES[(model, "after")]
    g = acc(model, "after", RESOURCE_PROBE) / acc(model, "before", RESOURCE_PROBE)
    out = {"attempts": g, "raw": g}
    if b["src"] is not None:
        out["src"] = g
    for k in ("cz", "time_ms"):
        if b[k] is not None:
            out[k] = b[k] / a[k]
    return out


def check():
    for key, (a, n, printed, _) in RUNS.items():
        assert f"{100 * a / n:.3f}" == printed, f"acceptance of {key}: {100 * a / n:.4f} vs {printed}"
    for (m, c), r in RESOURCES.items():
        att = 100.0 / acc(m, c, RESOURCE_PROBE)
        assert abs(att - r["attempts"]) < 0.006, (m, c, "attempts", att)
        assert abs(RAW_PER_ATTEMPT * att - r["raw"]) < 0.006, (m, c, "raw states")
        if r["src"] is not None:
            assert abs(RAW_PER_ATTEMPT * att / SOURCE_YIELD - r["src"]) < 0.006, (m, c, "source preps")
    assert abs(sum(PAULI_T.values()) - 1.0) < 1e-9
    assert abs(100 * (2 * PAULI_T["I"] + 1) / 3 - F_AVG_T) < 5e-4, "F_avg != (2 p_I + 1)/3"
    print("data checks passed")


# ============================================================================ 2. STYLE
BLUE, VERMILION = "#0072B2", "#D55E00"
MODEL = {"physical": (BLUE, "Physical"), "encoded": (VERMILION, "Encoded")}
PROBE = {"plus": ("o", "-", "plus probe"), "bell": ("s", (0, (3.5, 1.8)), "Bell probe")}
KIND = {"gate": ("#0072B2", "o", "gate"), "idle": ("#009E73", "D", "idle"),
        "prep": ("#E69F00", "s", "prep"), "meas": ("#CC79A7", "^", "meas")}
COL_W = 3.5   # IEEE single-column width (in)
TRADE_W, RES_W = 3.33, 2.62   # canvas widths chosen so the saved (tight) figures come out ~3.5 in wide

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.weight": "bold", "font.size": 8,
    "axes.labelweight": "bold", "axes.labelsize": 8.5, "axes.linewidth": 0.9,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 7.5,
    "mathtext.default": "regular", "pdf.fonttype": 42, "ps.fonttype": 42,
})


def style_axes(ax):
    ax.grid(True, color="0.8", lw=0.6, alpha=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(width=0.9, length=3.5)


def save(fig, name):
    for ext, kw in (("pdf", {}), ("png", {"dpi": 300})):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), bbox_inches="tight", pad_inches=0.02, **kw)
    plt.close(fig)


def fmt_factor(r):
    return f"{r:.0f}" if r >= 100 else f"{r:.1f}"


# ============================================================================ 3. FIGURES
def fig_tradeoff():
    """Acceptance vs. output fidelity; each arrow goes from the 'before' circuit to the 'after' circuit."""
    fig, ax = plt.subplots(figsize=(TRADE_W, 2.9))
    for model in ("physical", "encoded"):
        c = MODEL[model][0]
        for probe in ("plus", "bell"):
            mk, ls, _ = PROBE[probe]
            x0, f0 = acc(model, "before", probe), RUNS[(model, "before", probe)][3]
            x1, f1 = acc(model, "after", probe), RUNS[(model, "after", probe)][3]
            ax.annotate("", xy=(x1, f1), xytext=(x0, f0), zorder=3,
                        arrowprops=dict(arrowstyle="-|>", color=c, lw=1.8, ls=ls,
                                        shrinkA=5.5, shrinkB=6.5, mutation_scale=11))
            ax.plot(x0, f0, ls="none", marker=mk, ms=7.5, mfc="white", mec=c, mew=1.8, zorder=5)
            ax.plot(x1, f1, ls="none", marker=mk, ms=7.5, mfc=c, mec="black", mew=0.8,
                    zorder=7 if probe == "plus" else 6)

    ax.axhline(RAW_RESOURCE_F, color="0.2", lw=1.3, ls=(0, (1.2, 1.4)), zorder=1)
    trans = blended_transform_factory(ax.transAxes, ax.transData)
    ax.text(0.98, RAW_RESOURCE_F + 0.8, f"raw input {RAW_RESOURCE_F:.2f}%", transform=trans,
            ha="right", va="bottom", fontsize=7.5, color="0.2")

    g_p = acc("physical", "after", "plus") / acc("physical", "before", "plus")
    g_e = acc("encoded", "after", "plus") / acc("encoded", "before", "plus")
    ax.text(4.6, 81.0, f"≈{g_p:.0f}× acceptance", color=BLUE, ha="center", va="center", fontsize=7.5)
    ax.text(8.3, 52.8, f"≈{g_e:.0f}× acceptance", color=VERMILION, ha="left", va="center", fontsize=7.5)

    ax.set_xscale("log")
    ax.set_xlim(0.4, 70)
    ax.xaxis.set_major_locator(FixedLocator([0.5, 1, 2, 5, 10, 20, 50]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_ylim(40, 100)
    ax.set_xlabel("Acceptance probability (%)")
    ax.set_ylabel("Output fidelity (%)")
    style_axes(ax)

    handles = [
        Line2D([], [], color=BLUE, lw=1.8, label="Physical"),
        Line2D([], [], color=VERMILION, lw=1.8, label="Encoded"),
        Line2D([], [], color="black", lw=1.4, ls="-", marker="o", ms=6, label="plus probe"),
        Line2D([], [], color="black", lw=1.4, ls=(0, (3.5, 1.8)), marker="s", ms=6, label="Bell probe"),
        Line2D([], [], ls="none", marker="o", ms=6.5, mfc="white", mec="black", mew=1.5, label="before"),
        Line2D([], [], ls="none", marker="o", ms=6.5, mfc="black", mec="black", label="after"),
        Line2D([], [], color="0.2", lw=1.3, ls=(0, (1.2, 1.4)), label="raw input"),
    ]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=4,
              frameon=True, fancybox=True, edgecolor="0.75", handlelength=2.2,
              columnspacing=0.9, handletextpad=0.5, borderpad=0.4)
    save(fig, "fig_factory_tradeoff")


def fig_resources():
    """Cost of one accepted output, before -> after, with the reduction factor on the right."""
    rp, re_ = reductions("physical"), reductions("encoded")
    pb, pa = RESOURCES[("physical", "before")], RESOURCES[("physical", "after")]
    eb, ea = RESOURCES[("encoded", "before")], RESOURCES[("encoded", "after")]
    rows = [  # y, model, label, before, after, factor
        (7, "physical", "Exp. attempts",   pb["attempts"], pa["attempts"], rp["attempts"]),
        (6, "physical", "Raw states",      pb["raw"], pa["raw"], rp["raw"]),
        (5, "physical", "Native CZs",      pb["cz"], pa["cz"], rp["cz"]),
        (4, "physical", "Serial time (µs)",    1e3 * pb["time_ms"], 1e3 * pa["time_ms"], rp["time_ms"]),
        (2, "encoded",  "Exp. attempts",   eb["attempts"], ea["attempts"], re_["attempts"]),
        (1, "encoded",  "Raw states",      eb["raw"], ea["raw"], re_["raw"]),
        (0, "encoded",  "Source preps",    eb["src"], ea["src"], re_["src"]),
    ]
    fig, ax = plt.subplots(figsize=(RES_W, 2.75))
    trans = blended_transform_factory(ax.transAxes, ax.transData)
    for y, m, _, vb, va, f in rows:
        c = MODEL[m][0]
        ax.annotate("", xy=(va, y), xytext=(vb, y), zorder=3,
                    arrowprops=dict(arrowstyle="-|>", color=c, lw=2.0, shrinkA=5, shrinkB=5.5,
                                    mutation_scale=10))
        ax.plot(vb, y, ls="none", marker="o", ms=7, mfc="white", mec=c, mew=1.8, zorder=5)
        ax.plot(va, y, ls="none", marker="o", ms=7, mfc=c, mec="black", mew=0.8, zorder=6)
        ax.text(1.03, y, f"{fmt_factor(f)}×", transform=trans, ha="left", va="center",
                color=c, clip_on=False)
    ax.text(1.03, 7.75, "reduction", transform=trans, ha="left", va="center", fontsize=7,
            fontweight="normal", clip_on=False)
    ax.text(1.3, 7.72, "Physical", color=BLUE, ha="left", va="center")
    ax.text(1.3, 2.72, "Encoded", color=VERMILION, ha="left", va="center")

    ax.set_yticks([r[0] for r in rows])
    ax.set_yticklabels([r[2] for r in rows])
    for lab, r in zip(ax.get_yticklabels(), rows):
        lab.set_color(MODEL[r[1]][0])
    ax.set_ylim(-0.6, 8.2)
    ax.set_xscale("log")
    ax.set_xlim(1, 1.6e5)
    ax.xaxis.set_major_locator(LogLocator(base=10, numticks=10))
    ax.xaxis.set_minor_locator(LogLocator(base=10, subs=range(2, 10), numticks=60))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("Cost per accepted output (log scale)")
    style_axes(ax)
    ax.grid(False, axis="y")
    ax.tick_params(axis="y", length=0)

    handles = [Line2D([], [], ls="none", marker="o", ms=6.5, mfc="white", mec="black", mew=1.5, label="before"),
               Line2D([], [], ls="none", marker="o", ms=6.5, mfc="black", mec="black", label="after")]
    ax.legend(handles=handles, loc="upper right", frameon=True, fancybox=True, edgecolor="0.75",
              handletextpad=0.4, borderpad=0.4, labelspacing=0.35)
    save(fig, "fig_factory_resources")


def fig_primitives():
    """(left) logical infidelity on a log axis, (right) fraction of shots with no syndrome."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(COL_W, 2.55), sharey=True,
                                   gridspec_kw=dict(width_ratios=[1.6, 1], wspace=0.08))
    ys = list(range(len(PRIMITIVES)))[::-1]
    for y, (name, inf, ns, kind) in zip(ys, PRIMITIVES):
        c, mk, _ = KIND[kind]
        p = inf / 100
        ax1.plot(p, y, ls="none", marker=mk, ms=7, mfc=c, mec="black", mew=0.8, zorder=4)
        ax1.text(p * 1.8, y, f"{inf:#.3g}%", ha="left", va="center", fontsize=6.8)
        ax2.barh(y, ns, height=0.62, color=c, alpha=0.55, edgecolor=c, lw=1.0, zorder=3)
        ax2.text(ns - 0.025, y, f"{ns:.3f}", ha="right", va="center", fontsize=6.8, zorder=4)

    ax1.set_xscale("log")
    ax1.set_xlim(1e-6, 3)
    ax1.xaxis.set_major_locator(FixedLocator([1e-6, 1e-4, 1e-2, 1]))
    ax1.xaxis.set_minor_locator(LogLocator(base=10, subs=(1.0,), numticks=20))
    ax1.xaxis.set_minor_formatter(NullFormatter())
    ax1.set_xlabel("Logical infidelity")
    ax1.set_yticks(ys)
    ax1.set_yticklabels([PRIM_TEX.get(n, n) for n, *_ in PRIMITIVES])
    ax1.set_ylim(-0.6, len(PRIMITIVES) - 0.4)
    ax2.set_xlim(0, 1)
    ax2.set_xticks([0, 0.5, 1])
    ax2.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax2.set_xlabel("No-syndrome fraction")
    for ax in (ax1, ax2):
        style_axes(ax)
        ax.tick_params(axis="y", length=0)
    ax2.grid(False, axis="y")

    handles = [Line2D([], [], ls="none", marker=mk, ms=6.5, mfc=c, mec="black", mew=0.8, label=lab)
               for c, mk, lab in KIND.values()]
    ax1.legend(handles=handles, loc="lower left", frameon=True, fancybox=True, edgecolor="0.75",
               handletextpad=0.3, borderpad=0.35, labelspacing=0.3, framealpha=1.0)
    save(fig, "fig_logical_primitives")


# ============================================================================ 4. TABLES
def tex_tables():
    L = [r"% Generated by plot_kingston_results.py. Requires \usepackage{booktabs}.", ""]

    # ---- Table 1: production runs, before vs. after side by side
    L += [r"\begin{table*}[t]", r"\centering",
          r"\caption{Factory production runs from the IBM Kingston counts. Acceptance is accepted/attempts and"
          r" $F$ is the output fidelity; the gain is the after/before acceptance ratio."
          rf" The raw logical resource fidelity is {RAW_RESOURCE_F:.2f}\%.}}",
          r"\label{tab:kingston-runs}", r"\small",
          r"\begin{tabular}{llrrrrrrr}", r"\toprule",
          r" & & \multicolumn{3}{c}{Before} & \multicolumn{3}{c}{After} & \\",
          r"\cmidrule(lr){3-5}\cmidrule(lr){6-8}",
          r"Model & Probe & Accepted / attempts & Acc.\ (\%) & $F$ (\%)"
          r" & Accepted / attempts & Acc.\ (\%) & $F$ (\%) & Acc.\ gain \\",
          r"\midrule"]
    for i, m in enumerate(("physical", "encoded")):
        if i:
            L.append(r"\addlinespace")
        for p in ("plus", "bell"):
            a0, n0, s0, f0 = RUNS[(m, "before", p)]
            a1, n1, s1, f1 = RUNS[(m, "after", p)]
            gain = (a1 / n1) / (a0 / n0)
            probe = "Bell" if p == "bell" else "plus"
            first = MODEL[m][1] if p == "plus" else ""
            L.append(f"{first} & {probe} & {a0:,} / {n0:,} & {s0} & {f0:.2f} & "
                     f"{a1:,} / {n1:,} & {s1} & {f1:.2f} & {gain:.1f}$\\times$ \\\\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table*}", ""]

    # ---- Table 2: resources per accepted output
    L += [r"\begin{table*}[t]", r"\centering",
          r"\caption{Expected cost of one accepted factory output. Acceptance is taken from the plus-probe runs;"
          rf" raw states $={RAW_PER_ATTEMPT}\times$ expected attempts; source preparations assume a"
          rf" {100 * SOURCE_YIELD:.1f}\% yield. The reduction row is the before/after ratio.}}",
          r"\label{tab:kingston-resources}", r"\small",
          r"\begin{tabular}{llrrrrrr}", r"\toprule",
          r"Model & Circuit & Acc.\ (\%) & Exp.\ attempts & Raw states & Native CZs"
          r" & Serial time (ms) & Source preps \\",
          r"\midrule"]
    dash = "--"
    for i, m in enumerate(("physical", "encoded")):
        if i:
            L.append(r"\addlinespace")
        for c in ("before", "after"):
            r = RESOURCES[(m, c)]
            cz = f"{r['cz']:,.2f}" if r["cz"] is not None else dash
            tm = f"{r['time_ms']:.4f}" if r["time_ms"] is not None else dash
            src = f"{r['src']:,.2f}" if r["src"] is not None else dash
            first = MODEL[m][1] if c == "before" else ""
            L.append(f"{first} & {c} & {RUNS[(m, c, RESOURCE_PROBE)][2]} & {r['attempts']:,.2f} & "
                     f"{r['raw']:,.2f} & {cz} & {tm} & {src} \\\\")
        red = reductions(m)
        cell = lambda k: f"{red[k]:.1f}$\\times$" if k in red else dash
        L.append(f" & \\emph{{reduction}} & & {cell('attempts')} & {cell('raw')} & {cell('cz')} & "
                 f"{cell('time_ms')} & {cell('src')} \\\\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table*}", ""]

    # ---- Table 3: logical primitives
    L += [r"\begin{table}[t]", r"\centering",
          r"\caption{Distance-three logical primitives ($10^6$ shots each).}",
          r"\label{tab:kingston-primitives}",
          r"\begin{tabular}{lrr}", r"\toprule",
          r"Primitive & Infidelity (\%) & No-syndrome fraction \\", r"\midrule"]
    for name, inf, ns, _ in PRIMITIVES:
        L.append(f"{PRIM_TEX.get(name, name)} & {inf:.6f} & {ns:.4f} \\\\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]

    # ---- Table 4: residual of the physical T injection
    L += [r"\begin{table}[t]", r"\centering",
          r"\caption{Twirled Pauli channel of the physical $T$ injection from 4,096 Bell-probe shots;"
          r" $F_\mathrm{avg} = (2p_I + 1)/3$.}",
          r"\label{tab:kingston-t-residual}",
          r"\begin{tabular}{rrrrr}", r"\toprule",
          r"$F_\mathrm{avg}$ (\%) & $p_I$ & $p_X$ & $p_Y$ & $p_Z$ \\", r"\midrule",
          f"{F_AVG_T:.3f} & {PAULI_T['I']:.5f} & {PAULI_T['X']:g} & {PAULI_T['Y']:g} & {PAULI_T['Z']:.5f} \\\\",
          r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]

    with open(os.path.join(OUT, "tables.tex"), "w") as fh:
        fh.write("\n".join(L))


def main():
    os.makedirs(OUT, exist_ok=True)
    check()
    fig_tradeoff()
    fig_resources()
    fig_primitives()
    tex_tables()
    print(f"wrote figures and tables.tex to {OUT}/")


if __name__ == "__main__":
    main()
