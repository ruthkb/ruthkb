"""Draw ``assets/research/signed-network.svg`` from the real Slashdot Zoo data.

Reads ``data/edges.npz`` from a local clone of ``ruthkb/slashdot-zoo-signs``
(run that repo's pipeline once to create it), picks a small, readable
neighbourhood of the network, lays it out with a force-directed layout and
writes an animated SVG: friend edges draw themselves in, foe edges fade in
dashed, then the picture rests and starts again. It follows the reader's
light or dark theme. Only numpy is needed.

    python scripts/build_signed_network.py --repo ../slashdot-zoo-signs
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "research" / "signed-network.svg"
W, H = 480, 300
SEED = 1992  # same seed as the research repo


def load(repo: Path):
    d = np.load(repo / "data" / "edges.npz")
    sign: dict[tuple[int, int], int] = {}
    for s, t, g in zip(d["src"].tolist(), d["dst"].tolist(), d["sign"].tolist()):
        if s != t:
            sign.setdefault((min(s, t), max(s, t)), g)
    adj: dict[int, set[int]] = defaultdict(set)
    for a, b in sign:
        adj[a].add(b)
        adj[b].add(a)
    return sign, adj


def pick(sign, adj, rng, n_nodes=42):
    """Grow a neighbourhood around a busy user with plenty of foes."""
    deg = {v: len(n) for v, n in adj.items()}
    cands = []
    for v, nb in adj.items():
        if 40 <= deg[v] <= 400:
            neg = sum(sign[(min(v, u), max(v, u))] < 0 for u in nb) / deg[v]
            if 0.2 <= neg <= 0.45:
                cands.append(v)
    seed = int(rng.choice(sorted(cands)))
    # Greedy growth: always add the neighbour with the most links into the
    # sample, so the picture shows structure (triangles) rather than a star.
    chosen = {seed}
    links: dict[int, int] = defaultdict(int)
    for u in adj[seed]:
        links[u] += 1
    while len(chosen) < n_nodes and links:
        u = max(links, key=lambda c: (links[c], -abs(len(adj[c]) - 60), -c))
        del links[u]
        chosen.add(u)
        if len(adj[u]) > 2000:  # skip hubs' neighbourhoods, they swamp the sample
            continue
        for w in adj[u]:
            if w not in chosen:
                links[w] += 1
    edges = [(a, b, g) for (a, b), g in sign.items() if a in chosen and b in chosen]
    return seed, sorted(chosen), edges


def layout(nodes, edges, rng, iters=600):
    idx = {v: i for i, v in enumerate(nodes)}
    n = len(nodes)
    pos = rng.uniform(-1, 1, (n, 2))
    e = np.array([(idx[a], idx[b]) for a, b, _ in edges])
    k = 1.6 / np.sqrt(n)
    temp = 0.12
    for _ in range(iters):
        delta = pos[:, None, :] - pos[None, :, :]
        dist = np.linalg.norm(delta, axis=-1) + 1e-6
        disp = ((k * k / dist**2)[:, :, None] * delta).sum(1)
        d = pos[e[:, 0]] - pos[e[:, 1]]
        dl = np.linalg.norm(d, axis=1)[:, None] + 1e-6
        f = d * dl / k
        np.add.at(disp, e[:, 0], -f)
        np.add.at(disp, e[:, 1], f)
        disp -= 0.02 * pos  # gentle pull to the centre
        ln = np.linalg.norm(disp, axis=1)[:, None] + 1e-6
        pos += disp / ln * np.minimum(ln, temp)
        temp *= 0.993
    # fit to the canvas, leaving room for the caption at the bottom
    # fit the 3rd-97th percentile box, so one stray user cannot squash the rest
    lo, hi = np.percentile(pos, 3, axis=0), np.percentile(pos, 97, axis=0)
    pos = np.clip((pos - lo) / (hi - lo), -0.04, 1.04)
    pos = (pos + 0.04) / 1.08
    pad_x, top, bottom = 26, 30, 34
    pos[:, 0] = pad_x + pos[:, 0] * (W - 2 * pad_x)
    pos[:, 1] = top + pos[:, 1] * (H - top - bottom)
    return {v: pos[i] for v, i in idx.items()}


def svg(seed, nodes, edges, pos) -> str:
    cycle = 9  # seconds per loop
    deg = defaultdict(int)
    for a, b, _ in edges:
        deg[a] += 1
        deg[b] += 1
    # draw edges outward from the best-connected user so the network "grows"
    seed = max(nodes, key=lambda v: deg[v])
    d0 = {v: float(np.linalg.norm(pos[v] - pos[seed])) for v in nodes}
    order = sorted(edges, key=lambda e: d0[e[0]] + d0[e[1]])
    span = 0.42 * cycle
    lines = []
    first: dict[int, float] = {}  # when each user's first link starts
    for i, (a, b, g) in enumerate(order):
        (x1, y1), (x2, y2) = pos[a], pos[b]
        delay = span * i / max(1, len(order) - 1)
        first.setdefault(a, delay)
        first.setdefault(b, delay)
        cls = "p" if g > 0 else "n"
        lines.append(
            f'<path class="e {cls}" pathLength="1" style="animation-delay:{delay:.2f}s" '
            f'd="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}"/>')
    dots = []
    for v in sorted(nodes, key=lambda v: d0[v]):
        x, y = pos[v]
        r = 2.4 + 0.45 * np.sqrt(deg[v]) if v != seed else 6.5
        delay = first.get(v, 0.0)
        cls = "v s" if v == seed else "v"
        dots.append(
            f'<circle class="{cls}" style="animation-delay:{delay:.2f}s" '
            f'cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}"/>')
    n_pos = sum(g > 0 for *_, g in edges)
    n_neg = len(edges) - n_pos
    caption = (f"Slashdot Zoo · {len(nodes)} users · "
               f"{n_pos} friend · {n_neg} foe links")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d">
<title id="t">A signed social network</title>
<desc id="d">A neighbourhood of the Slashdot Zoo network. Teal solid lines are friend links, amber dashed lines are foe links. The links draw in from the most connected user outward.</desc>
<style>
:root{{--bg:#ffffff;--ink:#10171a;--ink2:#464f52;--now:#00746b;--then:#9b540c;--line:#d5dcdd}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0a0d0e;--ink:#eceff0;--ink2:#aab3b5;--now:#5bd5c8;--then:#f4b768;--line:#2a3133}}}}
.bg{{fill:var(--bg)}}
.e{{fill:none;stroke-linecap:round;animation:{cycle}s linear infinite both}}
.p{{stroke:var(--now);stroke-width:.9;stroke-opacity:.6;stroke-dasharray:1 1;stroke-dashoffset:1;animation-name:draw}}
.n{{stroke:var(--then);stroke-width:1.1;stroke-dasharray:3 2.5;opacity:0;animation-name:fade}}
.v{{fill:var(--ink);stroke:var(--bg);stroke-width:1.2;opacity:0;animation:{cycle}s ease-out infinite both;animation-name:pop}}
.s{{fill:var(--now)}}
text{{font:500 10.5px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:var(--ink2);letter-spacing:.02em}}
.k{{stroke-width:2}}
@keyframes draw{{0%{{stroke-dashoffset:1}}8%,88%{{stroke-dashoffset:0;opacity:1}}97%,100%{{stroke-dashoffset:0;opacity:0}}}}
@keyframes fade{{0%{{opacity:0}}8%,88%{{opacity:.95}}97%,100%{{opacity:0}}}}
@keyframes pop{{0%{{opacity:0}}5%,88%{{opacity:1}}97%,100%{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{.e,.v{{animation:none;opacity:1;stroke-dashoffset:0}}}}
</style>
<rect class="bg" width="{W}" height="{H}" rx="6"/>
<g>{''.join(lines)}</g>
<g>{''.join(dots)}</g>
<g transform="translate(24 {H - 16})">
<text x="0" y="0">{caption}</text>
</g>
<g transform="translate({W - 146} 16)">
<path class="k" d="M0 0h18" style="stroke:var(--now)"/><text x="23" y="3.5">friend</text>
<path class="k" d="M74 0h18" style="stroke:var(--then);stroke-dasharray:3 2.5"/><text x="97" y="3.5">foe</text>
</g>
</svg>
"""


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=ROOT.parent / "slashdot-zoo-signs",
                   help="local clone of ruthkb/slashdot-zoo-signs")
    a = p.parse_args()
    rng = np.random.default_rng(SEED)
    sign, adj = load(a.repo)
    seed, nodes, edges = pick(sign, adj, rng)
    pos = layout(nodes, edges, rng)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(svg(seed, nodes, edges, pos), encoding="utf-8")
    print(f"{OUT.name}: {len(nodes)} nodes, {len(edges)} edges, "
          f"{OUT.stat().st_size / 1e3:.1f} kB")


if __name__ == "__main__":
    main()
