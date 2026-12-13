"""Measure downscale-and-upscale distortion on the official UVG 1080p YUV files."""

import argparse
import csv
import hashlib
import math
import re
import subprocess
import tempfile
from pathlib import Path


SEQUENCES = {
    "Beauty": 600,
    "Bosphorus": 600,
    "HoneyBee": 600,
    "Jockey": 600,
    "ReadySetGo": 600,
    "ShakeNDry": 300,
    "YachtRide": 600,
}
DIMENSIONS = {"1080p": (1920, 1080), "720p": (1280, 720), "480p": (854, 480)}
FRAME_BYTES = 1920 * 1080 * 3 // 2
PLANES = ("y", "u", "v", "avg")
PEAK_SQUARED = 255**2
ROUNDING = "accurate_rnd+bitexact"
SUMMARY_RE = re.compile(
    r"\[psnr@psnr_(\d+p) @ [^\]]+\] PSNR y:(\S+) u:(\S+) v:(\S+) average:(\S+)"
)


def source_file(data_dir, sequence, expected_frames, tar):
    stem = f"{sequence}_1920x1080_120fps_420_8bit_YUV_RAW"
    path = data_dir / f"{stem}.yuv"
    expected_bytes = expected_frames * FRAME_BYTES
    if not path.is_file() or path.stat().st_size != expected_bytes:
        archive = data_dir / f"{stem}.7z"
        listing = subprocess.check_output([tar, "-tf", str(archive)], text=True)
        members = [member for member in listing.splitlines() if member.lower().endswith(".yuv")]
        if len(members) != 1:
            raise ValueError(f"{archive.name}: expected one .yuv member, got {members}")
        with tempfile.TemporaryDirectory(dir=data_dir) as scratch:
            temporary = Path(scratch) / path.name
            with temporary.open("wb") as output:
                subprocess.run([tar, "-xOf", str(archive), members[0]], stdout=output, check=True)
            if temporary.stat().st_size != expected_bytes:
                raise ValueError(f"{archive.name}: expected {expected_bytes} raw bytes")
            temporary.replace(path)
    return path


def filter_graph():
    return ";".join(
        [
            "[0:v]setsar=1,split=4[ref][identity][low720][low480]",
            "[ref]split=3[ref1080][ref720][ref480]",
            *[
                f"[low{height}]scale={width}:{height}:flags=area+{ROUNDING},format=yuv420p,"
                f"scale=1920:1080:flags=bicubic+{ROUNDING},format=yuv420p[up{height}]"
                for width, height in (DIMENSIONS["720p"], DIMENSIONS["480p"])
            ],
            *[
                f"[{source}][ref{target[:-1]}]psnr@psnr_{target}=stats_file={target}.log:"
                f"shortest=1[out{target}]"
                for target, source in zip(DIMENSIONS, ("identity", "up720", "up480"))
            ],
        ]
    )


def measure(ffmpeg, path, sequence, count):
    with tempfile.TemporaryDirectory() as scratch:
        command = [
            ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-xerror",
            "-noauto_conversion_filters", "-filter_complex_threads", "3",
            "-f", "rawvideo", "-pixel_format", "yuv420p", "-video_size", "1920x1080",
            "-framerate", "120", "-i", str(path), "-filter_complex", filter_graph(),
        ]
        for target in DIMENSIONS:
            command.extend(["-map", f"[out{target}]"])
        command.extend(["-f", "null", "-"])
        run = subprocess.run(command, cwd=scratch, capture_output=True, text=True)
        if run.returncode:
            raise RuntimeError(run.stderr)
        measured = {target: tuple(map(float, scores)) for target, *scores in SUMMARY_RE.findall(run.stderr)}
        if set(measured) != DIMENSIONS.keys() or measured["1080p"] != (math.inf,) * 4:
            raise ValueError(f"{sequence}: missing summary or invalid identity comparison\n{run.stderr}")

        rows = []
        summaries = []
        for target, (width, height) in DIMENSIONS.items():
            records = (Path(scratch) / f"{target}.log").read_text(encoding="ascii").splitlines()
            if len(records) != count:
                raise ValueError(f"{sequence} {target}: expected {count} comparisons, got {len(records)}")
            for index, record in enumerate(records, start=1):
                fields = dict(item.split(":", 1) for item in record.split())
                if int(fields["n"]) != index:
                    raise ValueError(f"{sequence} {target}: missing or out-of-order frame {index}")
                rows.append({
                    "sequence": sequence, "target": target, "frame": index,
                    **{f"{metric}_{p}": fields[f"{metric}_{p}"] for metric in ("mse", "psnr") for p in PLANES},
                })
            summaries.append({
                "sequence": sequence, "target": target, "width": width, "height": height, "frames": count,
                **{f"psnr_{p}": value for p, value in zip(PLANES, measured[target])},
            })
        return rows, summaries


def pooled(summaries):
    """Average the plane MSE over frames before converting back to decibels."""
    for target, (width, height) in DIMENSIONS.items():
        clips = [row for row in summaries if row["target"] == target]
        frames = sum(row["frames"] for row in clips)
        metrics = {}
        for plane in PLANES:
            key = f"psnr_{plane}"
            total_mse = math.fsum(
                row["frames"] * PEAK_SQUARED * 10 ** (-row[key] / 10) for row in clips
            )
            metrics[key] = 10 * math.log10(PEAK_SQUARED * frames / total_mse) if total_mse else math.inf
        yield {"sequence": "All", "target": target, "width": width, "height": height, "frames": frames, **metrics}


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--output-dir", type=Path, default=Path("results"))
    parser.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg executable on PATH or absolute path")
    parser.add_argument("--tar", default="tar", help="7z-capable bsdtar executable")
    args = parser.parse_args()
    data_dir = args.data_dir.resolve()
    version = subprocess.check_output([args.ffmpeg, "-version"], text=True)
    frames, summaries, inputs = [], [], []
    for sequence, count in SEQUENCES.items():
        print(f"Measuring {sequence} ({count} frames)", flush=True)
        path = source_file(data_dir, sequence, count, args.tar)
        with path.open("rb") as input_yuv:
            digest = hashlib.file_digest(input_yuv, "sha256").hexdigest()
        inputs.append({"sequence": sequence, "file": path.name, "bytes": path.stat().st_size, "sha256": digest})
        per_frame, summary = measure(args.ffmpeg, path, sequence, count)
        frames.extend(per_frame)
        summaries.extend(summary)

    summaries.extend(list(pooled(summaries)))
    for row in summaries:
        for plane in PLANES:
            key = f"psnr_{plane}"
            row[key] = f"{row[key]:.6f}"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "summary.csv", summaries)
    write_csv(args.output_dir / "per-frame.csv", frames)
    write_csv(args.output_dir / "inputs.csv", inputs)
    # Publish component versions without build configuration or local paths.
    version_lines = [line for line in version.splitlines() if line.startswith(("ffmpeg version", "lib"))]
    (args.output_dir / "ffmpeg-version.txt").write_text("\n".join(version_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
