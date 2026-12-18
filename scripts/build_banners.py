"""Write ``assets/banner-light.svg`` and ``assets/banner-dark.svg``.

Both come from one template so they never drift apart. The look follows the
portfolio (ruthkb.github.io): the hand-drawn "Ruth K." signature, one thread
that runs from *then* (amber) to *now* (teal), a tight grotesque headline and
mono labels. GitHub shows images through a proxy that blocks web fonts, so
the text uses system font stacks.

    python scripts/build_banners.py
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

THEMES = {
    "light": dict(bg="#ffffff", surface="#f3f7f7", ink="#10171a", ink2="#464f52",
                  line="#d5dcdd", now="#00746b", then="#9b540c"),
    "dark": dict(bg="#0a0d0e", surface="#121617", ink="#eceff0", ink2="#aab3b5",
                 line="#2a3133", now="#5bd5c8", then="#f4b768"),
}

# The signature mark from the portfolio's research page (viewBox 6 0 166 72).
SIGNATURE = [
    "M26 12 C24 28 22 44 18 62 C16 67 11 64 15 58 C21 46 29 26 34 13 C39 4 58 6 56 19 "
    "C54 31 41 36 30 36 C38 38 42 48 46 58 C48 63 53 62 56 56 C58 50 59 45 60 41 "
    "C59 50 59 60 66 60 C72 60 75 50 76 41 C75 50 76 60 82 60 C86 55 89 34 92 18 "
    "C90 34 88 50 90 58 C92 63 97 62 100 56 C104 44 110 24 112 13 C113 5 104 5 104 15 "
    "C103 30 102 46 100 61 C104 47 110 41 116 41 C122 41 122 50 122 57 C122 63 129 62 "
    "133 56 C137 46 141 26 143 13 C144 6 138 6 138 14 C138 30 137 46 136 62",
    "M83 30 C90 28 97 28 104 30",
    "M160 15 C153 25 146 33 138 38 C148 40 153 50 157 58 C159 63 164 62 167 57",
]

# One thread under everything: leaves the signature, meanders, ends at the edge.
THREAD = ("M64 236 C180 236 230 206 330 214 C430 222 470 252 590 246 "
          "C720 240 770 224 880 226 C1000 228 1050 248 1150 238 C1185 235 1205 232 1216 232")

TEMPLATE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 280" width="1280" height="280" role="img" aria-labelledby="t">
<title id="t">Ruth Keglevich: software architect and independent researcher</title>
<defs>
<linearGradient id="g" x1="64" y1="0" x2="1216" y2="0" gradientUnits="userSpaceOnUse">
<stop offset="0" stop-color="{then}"/><stop offset=".55" stop-color="{then}" stop-opacity=".9"/><stop offset="1" stop-color="{now}"/>
</linearGradient>
</defs>
<style>
.sig{{fill:none;stroke:{ink};stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:1;stroke-dashoffset:1;animation:draw 2.4s cubic-bezier(.65,0,.35,1) .2s forwards}}
.sig.b{{animation-delay:2.1s;animation-duration:.5s}}
.sig.c{{animation-delay:2.4s;animation-duration:.7s}}
.thread{{fill:none;stroke:url(#g);stroke-width:2.2;stroke-linecap:round;stroke-dasharray:1;stroke-dashoffset:1;animation:draw 2.6s cubic-bezier(.16,1,.3,1) 2.6s forwards}}
.fade{{opacity:0;animation:in .9s cubic-bezier(.16,1,.3,1) forwards}}
.mono{{font-family:ui-monospace,SFMono-Regular,"JetBrains Mono",Menlo,Consolas,monospace;font-weight:500;letter-spacing:.14em;text-transform:uppercase}}
.sans{{font-family:"Archivo","Inter Tight","Helvetica Neue",Helvetica,Arial,sans-serif;font-weight:700;letter-spacing:-.025em}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
@keyframes in{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:none}}}}
@media (prefers-reduced-motion:reduce){{.sig,.thread{{animation:none;stroke-dashoffset:0}}.fade{{animation:none;opacity:1}}}}
</style>
<rect width="1280" height="280" rx="14" fill="{surface}"/>
<rect x=".5" y=".5" width="1279" height="279" rx="13.5" fill="none" stroke="{line}"/>
<g transform="translate(52 38) scale(2.15) translate(-6 0)">
<path class="sig" pathLength="1" d="{sig0}"/>
<path class="sig b" pathLength="1" d="{sig1}"/>
<path class="sig c" pathLength="1" d="{sig2}"/>
</g>
<path class="thread" pathLength="1" d="{thread}"/>
<circle class="fade" style="animation-delay:2.7s" cx="64" cy="236" r="4.5" fill="{then}"/>
<circle class="fade" style="animation-delay:4.4s" cx="1216" cy="232" r="4.5" fill="{now}"/>
<text class="mono fade" style="animation-delay:2.8s" x="64" y="266" font-size="15" fill="{then}">then</text>
<text class="mono fade" style="animation-delay:4.5s" x="1216" y="262" font-size="15" fill="{now}" text-anchor="end">now</text>
<g class="fade" style="animation-delay:.6s">
<text class="mono" x="520" y="68" font-size="16" fill="{ink2}">Belo Horizonte, Brazil · UTC−3</text>
</g>
<g class="fade" style="animation-delay:.9s">
<text class="sans" x="516" y="124" font-size="46" fill="{ink}">Software Architect</text>
<text class="sans" x="516" y="174" font-size="46" fill="{ink}">&amp; Independent Researcher</text>
</g>
<g class="fade" style="animation-delay:1.3s">
<text class="mono" x="520" y="210" font-size="14.5" style="letter-spacing:.07em" fill="{ink2}">SAP BTP &amp; Business AI · <tspan fill="{now}">Computer Vision · Machine Learning · AI Agents</tspan></text>
</g>
</svg>
"""


def main() -> None:
    out = ROOT / "assets"
    out.mkdir(exist_ok=True)
    for name, colours in THEMES.items():
        svg = TEMPLATE.format(**colours, thread=THREAD, sig0=SIGNATURE[0],
                              sig1=SIGNATURE[1], sig2=SIGNATURE[2])
        path = out / f"banner-{name}.svg"
        path.write_text(svg, encoding="utf-8")
        print(f"{path.name}: {path.stat().st_size / 1e3:.1f} kB")


if __name__ == "__main__":
    main()
