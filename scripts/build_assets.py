"""Build the research GIFs in ``assets/research/`` from the portfolio's media.

The sources are the videos and pages already published on the portfolio
site (repo ``ruthkb/ruthkb-minimal``). Every gallery tile is 480x300 so the
grid in the README lines up; ``art-atlas.gif`` is the wide feature below it.
Needs ffmpeg on PATH; the atlas recording also needs Node 22+ and Edge or
Chrome. Point --site at a clean checkout (uncommitted work would be recorded).

    python scripts/build_assets.py --site ../ruthkb-minimal
    python scripts/build_assets.py --only galaxy atlas

The signed-network SVG is built by ``scripts/build_signed_network.py``.
"""

from __future__ import annotations

import argparse
import shutil
import sys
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


def seamless(length: float, fade: float) -> str:
    """Filter that closes a loop: the clip's end dissolves into its start.

    The output starts `fade` seconds in and ends where it started, so a GIF
    viewer that jumps from the last frame to the first shows no seam.
    """
    return (f"split[a][b];[a][b]xfade=transition=fade:duration={fade}:offset={length - fade},"
            f"trim={fade}:{length},setpts=PTS-STARTPTS")


def galaxy(site: Path, tmp: Path) -> None:
    """The Atlas's Galaxy room: 92,378 works going from colour to SigLIP 2 and back."""
    src = site / "assets" / "video" / "art" / "galaxy.mp4"
    mp4 = tmp / "galaxy.mp4"
    length = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
        check=True, capture_output=True, text=True).stdout)
    # 432x540 portrait on black: trim 10 px top and bottom, pad the sides black.
    ffmpeg("-i", str(src), "-filter_complex",
           f"[0:v]fps=25,scale=-2:320:flags=lanczos,crop=iw:{H},"
           f"pad={W}:{H}:(ow-iw)/2:0:black,format=yuv444p,{seamless(length, 0.8)}",
           "-an", "-c:v", "libx264", "-crf", "12", str(mp4))
    to_gif(mp4, OUT / "art-galaxy.gif", fps=10)


def atlas(site: Path, tmp: Path, url: str | None) -> None:
    """The art page's opening pair, captured live: the 2015 streamgraph whose
    colours fall into place, beside six centuries of colour, 25 years at a time.

    Both are drawn by the page's JavaScript, so they are recorded from the page
    itself (scripts/capture_page.mjs, headless Edge/Chrome, Node 22+). One
    cycle of the six centuries lasts 29.3 s at the page's own pace.
    """
    server = None
    if not url:
        port = 8700 + (hash(str(tmp)) % 200)
        server = subprocess.Popen(
            [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"],
            cwd=site, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        url = f"http://127.0.0.1:{port}/research/art-movement-recognition/"
    cycle, fps = 29.3, 10
    common = ["--from", ".top-pair .top-head", "--to", ".top-stream, .top-years",
              "--seconds", str(cycle), "--fps", str(fps), "--width", "1440", "--height", "1300",
              # page around the pair, so labels and the last lines are not on the edge
              "--pad", "18 28 22 28",
              # the controls under the charts: invisible, but keeping their space
              "--conceal", ".top-pair .top-readout, .top-pair .top-bar, .top-pair .top-links"]
    # The page has no dark mode for its canvases. The dark take switches the
    # site's own dark theme on at capture time, on a mid-dark #2b3235 so the
    # near-black bands and dots stay visible, and turns the fixed dark grey of
    # the cloud's frame and dot rims light. The painting colours are untouched.
    # name: (capture options, palette size). The dark take has more mid-tones
    # to spend colours on, so it gets a smaller palette to stay near 5 MB.
    themes = {"art-atlas.gif": ([], 128),
              "art-atlas-dark.gif": (["--theme", "dark", "--bg", "#2b3235"], 96)}
    try:
        for name, (extra, colours) in themes.items():
            frames = tmp / f"frames-{name}"
            subprocess.run(["node", str(ROOT / "scripts" / "capture_page.mjs"), "--url", url,
                            "--out", str(frames), *common, *extra], check=True)
            mp4 = tmp / f"{name}.mp4"
            ffmpeg("-framerate", str(fps), "-i", str(frames / "f%04d.png"), "-filter_complex",
                   f"[0:v]scale=720:-2:flags=lanczos,format=yuv444p,{seamless(cycle, 0.6)}",
                   "-c:v", "libx264", "-crf", "12", str(mp4))
            # 6 fps keeps the 29 s loop near 5 MB; the cloud turns slowly enough for it.
            to_gif(mp4, OUT / name, fps=6, colors=colours, dither="bayer:bayer_scale=5")
    finally:
        if server:
            server.terminate()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site", type=Path, default=ROOT.parent / "ruthkb-minimal",
                   help="local clone of ruthkb/ruthkb-minimal")
    p.add_argument("--font", default="C:/Windows/Fonts/consola.ttf",
                   help="TTF used for the in-frame labels")
    p.add_argument("--atlas-url", help="page to record the atlas animation from "
                   "(default: serve --site locally)")
    p.add_argument("--only", nargs="+", choices=["libras", "pets", "galaxy", "atlas"],
                   help="build only these assets")
    a = p.parse_args()
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg not found on PATH")
    OUT.mkdir(parents=True, exist_ok=True)
    font = font_arg(a.font if Path(a.font).exists() else None)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        todo = a.only or ["libras", "pets", "galaxy", "atlas"]
        if "libras" in todo:
            libras(a.site, tmp, font)
        if "pets" in todo:
            pets(a.site, tmp)
        if "galaxy" in todo:
            galaxy(a.site, tmp)
        if "atlas" in todo:
            atlas(a.site, tmp, a.atlas_url)
    for f in sorted(OUT.glob("*.gif")):
        print(f"{f.name:28s} {f.stat().st_size / 1e6:5.2f} MB")


if __name__ == "__main__":
    main()
