"""Rebuild figures and measurement tables from the verified publication."""

import json
import csv
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from ml.evaluate import ROOT, NAMES, FEATURES, EXTRA

COLORS = ["#00736f", "#7342af"]
LABELS = [
    "Shell waters",
    "H bonds",
    "O–O peak",
    "Peak radius (Å)",
    "Residence (ps)",
    "Dipole cosine",
    "Tetrahedral q",
]
DOC = ROOT / "docs"


def report():
    data = json.loads((ROOT / "data/benchmark.json").read_text())
    runs, ml = data["runs"], data["ml"]
    plt.rcParams.update(
        {
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titleweight": "bold",
            "font.size": 10,
            "axes.titlepad": 12,
            "text.color": "#14273f",
        }
    )
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    for i, name in enumerate(NAMES):
        group = [r for r in runs if r["molecule"] == name]
        for ax, key, title in zip(
            axes[0],
            ["g_polar_oxygen", "g_nonpolar_carbon"],
            ["Alcohol O to water O", "Carbon to water O"],
        ):
            x = [b["r_angstrom"] for b in group[0]["rdf"]]
            values = np.array([[b[key] for b in r["rdf"]] for r in group])
            mean, sd = values.mean(axis=0), values.std(axis=0, ddof=1)
            ax.plot(x, mean, label=name, color=COLORS[i])
            ax.fill_between(x, mean - sd, mean + sd, color=COLORS[i], alpha=0.14)
            ax.set(xlim=(2, 9), xlabel="Separation (Å)", ylabel="g(r)", title=title)
            ax.legend(frameon=False)
        for j, (k, label) in enumerate(
            [
                ("water_count", "First-shell waters"),
                ("hydrogen_bonds", "Solute–water H bonds"),
            ]
        ):
            ax = axes[1, j]
            vals = [r["features"][k] for r in group]
            ax.scatter(
                np.arange(3) + (i - 0.5) * 0.12, vals, s=55, color=COLORS[i], label=name
            )
            ax.axhline(np.mean(vals), color=COLORS[i], ls="--", lw=1)
            ax.set_xticks([0, 1, 2], ["101", "202", "303"])
            ax.set(
                xlim=(-0.4, 2.4), xlabel="Seed", ylabel="Trajectory mean", title=label
            )
            ax.margins(y=0.25)
    fig.suptitle(
        "Hydration of propanol isomers   /   Three 3 ns runs per molecule", fontsize=16
    )
    fig.savefig(DOC / "hydration.png", dpi=170)
    plt.close(fig)
    fig = plt.figure(figsize=(12, 8), layout="constrained")
    g = fig.add_gridspec(2, 6)
    ax = fig.add_subplot(g[0, :3])
    for i, name in enumerate(NAMES):
        pts = [p for p in ml["points"] if p["molecule"] == name]
        ax.scatter(
            [p["x"] for p in pts],
            [p["y"] for p in pts],
            color=COLORS[i],
            s=60,
            label=name,
        )
        for p in pts:
            ax.annotate(
                str(p["seed"]),
                (p["x"], p["y"]),
                xytext=(6, 5),
                textcoords="offset points",
            )
    ax.margins(0.2)
    ax.set(
        xlabel=f"PC1 ({ml['variance'][0]:.1%})",
        ylabel=f"PC2 ({ml['variance'][1]:.1%})",
        title="PCA · descriptive projection",
    )
    ax.legend(frameon=False, loc="best")
    ax = fig.add_subplot(g[0, 3:])
    ax.barh(LABELS, [ml["importance"][k] for k in FEATURES], color="#33597c")
    ax.invert_yaxis()
    ax.set(title="Random forest · training folds", xlabel="Mean impurity importance")
    for i, score in enumerate(ml["scores"]):
        ax = fig.add_subplot(g[1, i * 2 : i * 2 + 2])
        matrix = np.array(score["matrix"])
        ax.imshow(matrix, cmap="BuGn", vmin=0, vmax=3)
        for (a, b), n in np.ndenumerate(matrix):
            ax.text(
                b,
                a,
                str(n),
                ha="center",
                va="center",
                fontsize=17,
                color="white" if n >= 2 else "#14273f",
            )
        for setter in (ax.set_xticks, ax.set_yticks):
            setter([0, 1], NAMES)
        ax.set(
            xlabel="Predicted",
            ylabel="Actual",
            title=score["name"] + f" · {score['accuracy']:.1%}",
        )
    fig.suptitle(
        "Exploratory classification   /   Six held-out predictions per model",
        fontsize=16,
    )
    fig.savefig(DOC / "learning.png", dpi=170)
    plt.close(fig)
    lines = [
        "# Run-level measurements",
        "",
        "The ± values are sample SD across three seeds. Δ is 2-propanol minus 1-propanol. Standard errors are in the JSON publication.",
        "",
        "|Descriptor|1-propanol|2-propanol|Δ|",
        "|---|---:|---:|---:|",
    ]
    for key in FEATURES + EXTRA:
        a, b = [data["stats"][m][key] for m in NAMES]
        lines.append(
            f"|{key}|{a['mean']:.5f} ± {a['sd']:.5f}|{b['mean']:.5f} ± {b['sd']:.5f}|{b['mean'] - a['mean']:+.5f}|"
        )
    lines += [
        "",
        "## Thermodynamic diagnostics",
        "",
        "Each half covers 1.5 ns. U is potential energy in kJ/mol. Different box sizes preclude comparing total energies as solute binding strengths.",
        "",
        "|Solute|Seed|Mean K|Mean g/mL|U first half|U second half|",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in runs:
        with (
            ROOT / "simulation/outputs" / r["provenance"]["outputs"]["state_csv"]
        ).open() as file:
            v = np.array(list(csv.reader(file))[1:], float)
        assert v.shape == (3000, 7) and np.isfinite(v).all()
        lines.append(
            f"|{r['molecule']}|{r['seed']}|{v[:, 4].mean():.3f}|{v[:, 6].mean():.5f}|{v[:1500, 2].mean():.2f}|{v[1500:, 2].mean():.2f}|"
        )
    lines += [
        "",
        "## Grouped evaluation",
        "",
        "|Model|Correct / 6|Macro F1|Confusion matrix|",
        "|---|---:|---:|---|",
    ]
    for s in ml["scores"]:
        lines.append(
            f"|{s['name']}|{np.trace(s['matrix'])}|{s['macroF1']:.3f}|{s['matrix']}|"
        )
    (DOC / "MEASUREMENTS.md").write_text("\n".join(lines) + "\n", encoding="utf8")


if __name__ == "__main__":
    report()
