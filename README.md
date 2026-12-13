# UVG 1080p 视频缩放 PSNR

在 UVG 官网发布的 7 段 1080p 序列上测量两种空间缩放的失真。将每帧从 1080p 降为 720p 或 480p，再恢复至 1080p，与同一帧原始 1080p YUV 比较。整个实验本地离线运行，测量路径全程使用未压缩 YUV。

## 结果

七段序列合并后，720p 的 PSNR-Y 为 **44.21 dB**，480p 为 **39.98 dB**。从 720p 降到 480p，PSNR-Y 低 **4.23 dB**，PSNR-YUV 低 **4.04 dB**。

| 序列 | 帧数 | 720p PSNR-Y | 480p PSNR-Y | Y 差值（720p − 480p） | 720p PSNR-YUV | 480p PSNR-YUV |
|---|---:|---:|---:|---:|---:|---:|
| Beauty | 600 | 43.16 | 40.83 | 2.32 | 43.61 | 41.28 |
| Bosphorus | 600 | 47.36 | 42.50 | 4.86 | 48.24 | 43.64 |
| HoneyBee | 600 | 45.91 | 42.77 | 3.14 | 46.47 | 43.27 |
| Jockey | 600 | 46.64 | 43.58 | 3.06 | 47.35 | 44.38 |
| ReadySetGo | 600 | 42.58 | 37.29 | 5.29 | 43.77 | 38.65 |
| ShakeNDry | 300 | 45.57 | 41.51 | 4.06 | 46.28 | 42.41 |
| YachtRide | 600 | 41.97 | 37.09 | 4.89 | 43.28 | 38.52 |
| **全数据集** | 3,900 | 44.21 | 39.98 | 4.23 | 45.11 | 41.08 |

表中指标及差值的单位均为 dB。差值用未四舍五入的数据计算。原始 1080p 自比较在所有帧、所有分量均为 +∞ dB，因此用两档缩放结果的差值衡量从 720p 继续降到 480p 的影响。

![七段 UVG 序列及全数据集在 720p、480p 往返缩放后的 PSNR-Y](results/psnr-y.png)

[汇总 CSV](results/summary.csv) · [逐帧 CSV](results/per-frame.csv) · [源文件大小和 SHA-256](results/inputs.csv) · [FFmpeg 版本](results/ffmpeg-version.txt)

## 测试条件

- 输入为 UVG 官方提供的 1920×1080、120 fps、8-bit YUV 4:2:0 RAW。Beauty、Bosphorus、HoneyBee、Jockey、ReadySetGo、YachtRide 各 600 帧，ShakeNDry 300 帧，共 3,900 帧。全部使用原始帧序，一一配对。
- 720p 为 1280×720，480p 为 854×480。480p 选用最接近 16:9 的偶数宽度，以匹配 4:2:0 色度采样。
- 采用开源 FFmpeg 8.1。两档都以 `libswscale` 的 `area` 下采样，以 `bicubic` 上采样至 1920×1080，并启用 `accurate_rnd+bitexact`。缩放过程保持 `yuv420p`。
- 用 `libavfilter` 的 `psnr` 比较原始帧和恢复后的帧。8-bit 峰值取 255，计算式为 `10 × log10(255² / MSE)`。PSNR-Y（CSV 中的 `psnr_y`）使用亮度平面，PSNR-YUV（`psnr_avg`）按 Y、U、V 实际采样数以 4:1:1 合并 MSE 后计算。
- 单序列及全数据集均先合并 MSE 再换算 dB。全数据集以帧数加权，对 FFmpeg 输出至小数点后六位的序列 PSNR 反算 MSE 后合并。原始 1080p 自比较的 MSE 为 0，对应 +∞ dB。

## 复现

需要 Python 3.11 或更新版本、FFmpeg（测试使用 8.1）、能读取 `.7z` 的 bsdtar。以下命令使用 aria2 下载官网压缩包，约 4.9 GiB，解包另外需要约 11.3 GiB 空间。

```sh
aria2c --input-file=uvg-1080p-urls.txt --dir=data --continue=true
python run.py
```

如果系统的 `tar` 无法读取 7z 压缩包，例如使用 GNU tar 的 Linux 系统，安装 bsdtar 后运行 `python run.py --tar bsdtar`。

如果已经下载了压缩包，可以直接将它们放入 `data/` 并运行 `python run.py`。也可以通过 `--data-dir` 指定压缩包所在目录，或将已解包的 YUV 按 `results/inputs.csv` 中的文件名放入该目录。

用 Matplotlib 重新生成图表。

```sh
python -m pip install matplotlib==3.10.9
python plot.py
```

## 数据与工具

- [UVG 官方数据集](https://ultravideo.fi/dataset.html)采用 [CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/)。本仓库发布指标和复现脚本，视频通过 `uvg-1080p-urls.txt` 从 UVG 下载。
- A. Mercat, M. Viitanen, and J. Vanne. “UVG dataset: 50/120fps 4K sequences for video codec analysis and development.” ACM MMSys 2020. [论文](https://doi.org/10.1145/3339825.3394937)
- [FFmpeg 源码](https://github.com/FFmpeg/FFmpeg/tree/n8.1)、[libswscale 缩放文档](https://ffmpeg.org/ffmpeg-scaler.html)及 [PSNR 滤镜文档](https://ffmpeg.org/ffmpeg-filters.html#psnr)。
