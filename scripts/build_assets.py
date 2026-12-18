"""Build the research GIFs in ``assets/research/`` from the portfolio's media.

The sources are the videos and figures already published on the portfolio
site (repo ``ruthkb/ruthkb-minimal``). Every tile is 480x300 so the gallery
in the README lines up. Needs ffmpeg on PATH.

    python scripts/build_assets.py --site ../ruthkb-minimal

The signed-network SVG is built by ``scripts/build_signed_network.py``.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "research"
W, H = 480, 300


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", *args], check=True)


def to_gif(mp4: Path, gif: Path, fps: int, colors: int = 128,
           dither: str = "bayer:bayer_scale=3") -> None:
    """Two-pass palette GIF: much smaller and cleaner than a one-pass encode."""
    with tempfile.TemporaryDirectory() as tmp:
        palette = Path(tmp) / "palette.png"
        ffmpeg("-i", str(mp4), "-vf",
               f"fps={fps},palettegen=max_colors={colors}:stats_mode=diff", str(palette))
        ffmpeg("-i", str(mp4), "-i", str(palette), "-lavfi",
               f"fps={fps}[x];[x][1:v]paletteuse=dither={dither}:diff_mode=rectangle",
               "-loop", "0", str(gif))


def font_arg(font: str | None) -> str:
    if not font:
        return ""
    # ffmpeg filter syntax: escape the drive colon of Windows paths.
    return "fontfile='" + font.replace("\\", "/").replace(":", "\\:") + "':"


def label(text: str, font: str, x: str) -> str:
    return (f"drawtext={font}text='{text}':fontsize=13:fontcolor=white:"
            f"box=1:boxcolor=black@0.55:boxborderw=6:x={x}:y=h-th-12")


def libras(site: Path, tmp: Path, font: str) -> None:
    """2015 trajectory prototype next to the 2026 landmark pipeline."""
    v = site / "assets" / "video" / "libras"
    mp4 = tmp / "libras.mp4"
    half = W // 2
    ffmpeg(
        "-i", str(v / "feliz.mp4"), "-i", str(v / "webcam-2026-signing.mp4"),
        "-filter_complex",
        f"[0:v]fps=15,trim=0:3,setpts=PTS-STARTPTS,scale=-2:{H},crop={half}:{H},"
        f"{label('2015 · trajectories + SVM', font, '8')}[a];"
        f"[1:v]fps=15,trim=0:3,setpts=PTS-STARTPTS,scale={half}:{H}:force_original_aspect_ratio=increase,"
        f"crop={half}:{H},{label('2026 · landmarks + GRU', font, '8')}[b];"
        f"[a][b]hstack=2,drawbox=x={half - 1}:y=0:w=2:h={H}:color=black@0.9:t=fill",
        "-an", str(mp4))
    to_gif(mp4, OUT / "libras-comparison.gif", fps=12)


def pets(site: Path, tmp: Path) -> None:
    """The recovered 2013 code replaying its decisions on the test clips."""
    v = site / "assets" / "video" / "pets"
    mp4 = tmp / "pets.mp4"
    # Keep the bottom caption bar (ground truth vs. 2013 prediction).
    ffmpeg("-i", str(v / "replay-2013.mp4"), "-vf",
           f"trim=0:16,setpts=PTS-STARTPTS,scale={W}:320,crop={W}:{H}:0:20",
           "-an", str(mp4))
    to_gif(mp4, OUT / "pet-recognition.gif", fps=3)


def art(site: Path, tmp: Path) -> None:
    """2015 scatter of paintings, then the colour streamgraph drawing in."""
    img = site / "assets" / "img" / "art"
    fps = 10
    scatter = tmp / "scatter.mp4"
    stream = tmp / "stream.mp4"
    mp4 = tmp / "art.mp4"
    # A: slow zoom into the dark scatterplot of painting thumbnails.
    ffmpeg("-loop", "1", "-i", str(img / "scatter-2015-dark.webp"), "-vf",
           f"scale=1440:-2,crop=1440:900:0:(ih-900)/2,"
           f"zoompan=z='1+0.0035*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
           f"d=1:s={W}x{H}:fps={fps},format=yuv420p",
           "-t", "3.5", str(scatter))
    # B: the streamgraph wipes in left to right, then the hover view (with a
    # painting tooltip) fades over it.
    sg_h = round(W * 626 / 1322)
    pad = f"scale={W}:{sg_h},pad={W}:{H}:0:(oh-ih)/2:white"
    ffmpeg(
        "-loop", "1", "-t", "5", "-i", str(img / "streamgraph-2015.webp"),
        "-loop", "1", "-t", "5", "-i", str(img / "streamgraph-hover-2015.webp"),
        "-f", "lavfi", "-t", "5", "-i", f"color=white:s={W}x{H}:r={fps}",
        "-filter_complex",
        f"[0:v]{pad},fps={fps},format=yuv420p,settb=AVTB[s];"
        f"[1:v]{pad},fps={fps},format=yuv420p,settb=AVTB[hv];"
        # a white sheet slides off to the right, uncovering the chart
        f"[2:v]format=yuv420p,settb=AVTB[cover];"
        f"[s][cover]overlay=x='min({W},{W}*t/1.8)':y=0:eval=frame[drawn];"
        f"[drawn][hv]xfade=transition=fade:duration=0.6:offset=3[sb];"
        f"[sb]format=yuv420p",
        "-t", "5", str(stream))
    ffmpeg("-i", str(scatter), "-i", str(stream), "-filter_complex",
           "[0:v][1:v]xfade=transition=fade:duration=0.6:offset=2.9,format=yuv420p",
           str(mp4))
    to_gif(mp4, OUT / "art-history.gif", fps=fps, colors=160)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site", type=Path, default=ROOT.parent / "ruthkb-minimal",
                   help="local clone of ruthkb/ruthkb-minimal")
    p.add_argument("--font", default="C:/Windows/Fonts/consola.ttf",
                   help="TTF used for the in-frame labels")
    a = p.parse_args()
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg not found on PATH")
    OUT.mkdir(parents=True, exist_ok=True)
    font = font_arg(a.font if Path(a.font).exists() else None)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        libras(a.site, tmp, font)
        pets(a.site, tmp)
        art(a.site, tmp)
    for f in sorted(OUT.glob("*.gif")):
        print(f"{f.name:28s} {f.stat().st_size / 1e6:5.2f} MB")


if __name__ == "__main__":
    main()
