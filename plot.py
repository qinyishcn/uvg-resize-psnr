"""Plot per-sequence and pooled PSNR-Y from the benchmark summary."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results"))
    args = parser.parse_args()
    with (args.results / "summary.csv").open(encoding="utf-8", newline="") as source:
        rows = {
            (row["sequence"], row["target"]): float(row["psnr_y"])
            for row in csv.DictReader(source)
        }
    sequences = ["All", *(seq for seq, target in rows if target == "720p" and seq != "All")]
    y_positions = list(range(len(sequences)))
    high = [rows[(sequence, "720p")] for sequence in sequences]
    low = [rows[(sequence, "480p")] for sequence in sequences]

    fig, ax = plt.subplots(figsize=(9, 5))
    fig.subplots_adjust(left=0.17, right=0.96, top=0.77, bottom=0.19)
    fig.text(0.17, 0.94, "UVG round-trip resize quality", weight="bold", fontsize=18)
    fig.text(0.17, 0.88, "1080p reference  |  Area downsampling, bicubic upsampling", fontsize=10, color="#425570")
    ax.axhspan(-0.5, 0.5, color="#eef3f8", zorder=0)
    ax.hlines(y_positions, low, high, color="#b5c3d1", linewidth=2, zorder=2)
    ax.scatter(high, y_positions, color="#12637c", s=39, label="720p", zorder=3)
    ax.scatter(low, y_positions, color="#a74722", s=39, label="480p", zorder=3)
    for y, score_480, score_720 in zip(y_positions, low, high):
        ax.annotate(f"{score_480:.2f}", (score_480, y), xytext=(-8, 0), textcoords="offset points",
                    ha="right", va="center", color="#783513", fontsize=9)
        ax.annotate(f"{score_720:.2f}", (score_720, y), xytext=(8, 0), textcoords="offset points",
                    ha="left", va="center", color="#0b5268", fontsize=9)

    scores = low + high
    margin = max((max(scores) - min(scores)) * 0.11, 1)
    ax.set_xlim(min(scores) - margin, max(scores) + margin)
    ax.set_ylim(len(sequences) - 0.5, -0.5)
    ax.set_yticks(y_positions, ["All (pooled)", *sequences[1:]])
    ax.set_xlabel("PSNR-Y (dB)")
    ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=8))
    ax.grid(axis="x", color="#e3e8ee", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", length=0, pad=8)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.legend(loc="lower right", bbox_to_anchor=(1, 1.02), ncol=2, frameon=False)
    fig.text(0.17, 0.045, "Pooled PSNR uses the mean squared error across all source frames.", fontsize=9,
             color="#425570")
    fig.savefig(args.results / "psnr-y.png", dpi=170)


if __name__ == "__main__":
    main()
