#!/usr/bin/env python3
"""Update adarshshukla4312 GitHub profile SVG cards (Hero + Contributions + Social Badges)
using live GitHub GraphQL API data. Zero external dependencies (Python 3 stdlib only).

Design system: Unslop 9-pass Ink ramp (tinted cool-ink neutrals, single sky/cobalt accent,
sentence-case typography weights 400-500, 4px/8px grid, concentric radii, one-shot ease-out motion).
"""
from __future__ import annotations

import json
import math
import os
import urllib.request
from collections import OrderedDict
from datetime import datetime
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "adarshshukla4312")
DISPLAY_NAME = "Adarsh Shukla"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# Toned semantic language hues tuned to sit calmly inside the Ink ramp (dark, light)
LANG_PALETTE = {
    "Python":           ("#38bdf8", "#1d4ed8"),
    "TypeScript":       ("#6096d6", "#2b6cb0"),
    "JavaScript":       ("#d4b64e", "#9a7b18"),
    "Java":             ("#c98a4b", "#a36324"),
    "Rust":             ("#cc7e54", "#a8572c"),
    "Go":               ("#52b3c2", "#1e7e8c"),
    "C++":              ("#b978a6", "#8c4a79"),
    "HTML":             ("#cf6f61", "#b84334"),
    "CSS":              ("#8e7cc3", "#6450a1"),
    "PHP":              ("#7d86c6", "#4f5999"),
    "Shell":            ("#6aa879", "#3d7a4c"),
    "Jupyter Notebook": ("#d48c4e", "#a85d1f"),
}

# Unslop Ink Ramp (from unslop/references/tokens.md — zero pure #000000/#ffffff body grays)
INK = {
    "dark": {
        "bg":        "#0b0d14",
        "card":      "#11141c",
        "raised":    "#1a1e28",
        "text":      "#eef0f5",
        "secondary": "#a3a9b8",
        "muted":     "#7a8296",
        "hairline":  "#eef0f5",
        "hair_op":   "0.08",
        "bevel_op":  "0.11",
        "accent":    "#38bdf8",
        "track":     "#1a1e28",
    },
    "light": {
        "bg":        "#f5f7fa",
        "card":      "#ffffff",
        "raised":    "#eceff4",
        "text":      "#111827",
        "secondary": "#4b5565",
        "muted":     "#6b7487",
        "hairline":  "#111827",
        "hair_op":   "0.09",
        "bevel_op":  "0.0",
        "accent":    "#1d4ed8",
        "track":     "#e5e9f0",
    },
}


def fetch_github_stats(token: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        name
        createdAt
        repositories(privacy: PUBLIC, ownerAffiliations: OWNER, first: 100) {
          totalCount
        }
        contributionsCollection {
          commitContributionsByRepository(maxRepositories: 100) {
            repository {
              isPrivate
              isFork
              languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
                edges {
                  size
                  node { name }
                }
              }
            }
            contributions { totalCount }
          }
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "adarshshukla4312-profile-updater",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def compute_top_languages(user: dict) -> list[tuple[str, float, str, str]]:
    """Aggregate actual code bytes across all languages in public non-fork repos
    committed to during the rolling 12-month contribution window."""
    byte_totals: dict[str, int] = {}
    for item in user["contributionsCollection"]["commitContributionsByRepository"]:
        repo = item["repository"]
        if repo.get("isFork") or repo.get("isPrivate"):
            continue
        for edge in (repo.get("languages") or {}).get("edges", []):
            name = (edge.get("node") or {}).get("name")
            size = int(edge.get("size") or 0)
            if not name or size <= 0:
                continue
            byte_totals[name] = byte_totals.get(name, 0) + size
    if not byte_totals:
        return [
            ("Python", 36.4, *LANG_PALETTE["Python"]),
            ("TypeScript", 19.9, *LANG_PALETTE["TypeScript"]),
            ("JavaScript", 18.4, *LANG_PALETTE["JavaScript"]),
            ("HTML", 14.6, *LANG_PALETTE["HTML"]),
            ("CSS", 10.6, *LANG_PALETTE["CSS"]),
        ]
    top = sorted(byte_totals.items(), key=lambda kv: kv[1], reverse=True)[:5]
    total = sum(v for _, v in top) or 1
    out = []
    for name, val in top:
        pct = round((val / total) * 100.0, 1)
        cd, cl = LANG_PALETTE.get(name, ("#8b95a8", "#64748b"))
        out.append((name, pct, cd, cl))
    return out


def compute_monthly_series(user: dict) -> list[tuple[str, int]]:
    by_month: OrderedDict[str, int] = OrderedDict()
    for w in user["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for d in w["contributionDays"]:
            ym = d["date"][:7]
            by_month[ym] = by_month.get(ym, 0) + int(d["contributionCount"])
    items = list(by_month.items())[-12:]
    return [(datetime.strptime(ym, "%Y-%m").strftime("%b"), cnt) for ym, cnt in items]


def smooth_spline_path(points: list[tuple[float, float]]) -> str:
    """Monotone-clamped cubic Bezier spline (zero overshoot below baseline)."""
    n = len(points)
    if n < 2:
        return ""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    deltas = [(ys[i + 1] - ys[i]) / max(1e-6, xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [0.0] * n
    m[0] = deltas[0]
    m[-1] = deltas[-1]
    for i in range(1, n - 1):
        m[i] = 0.0 if deltas[i - 1] * deltas[i] <= 0 else 0.5 * (deltas[i - 1] + deltas[i])
    for i in range(n - 1):
        if abs(deltas[i]) < 1e-9:
            m[i] = 0.0
            m[i + 1] = 0.0
        else:
            a, b = m[i] / deltas[i], m[i + 1] / deltas[i]
            s = a * a + b * b
            if s > 9.0:
                tau = 3.0 / math.sqrt(s)
                m[i] = tau * a * deltas[i]
                m[i + 1] = tau * b * deltas[i]
    segs = [f"M {xs[0]:.1f} {ys[0]:.1f}"]
    for i in range(n - 1):
        dx = (xs[i + 1] - xs[i]) / 3.0
        segs.append(
            f"C {xs[i] + dx:.1f} {ys[i] + m[i] * dx:.1f}, "
            f"{xs[i + 1] - dx:.1f} {ys[i + 1] - m[i + 1] * dx:.1f}, "
            f"{xs[i + 1]:.1f} {ys[i + 1]:.1f}"
        )
    return " ".join(segs)


def build_hero_svg(theme: str, langs: list[tuple[str, float, str, str]]) -> str:
    t = INK[theme]
    is_dark = theme == "dark"
    sans = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
    mono = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

    # Strict 4px/8px geometry:
    # Outer panel: 960 x 272, rx=16, padding=24
    # Header bar: y=0..48 (hairline at y=48)
    # Right inner card: x=608, y=64, w=328, h=184, rx=8 (concentric: 16 - 8 = 8, padding=16)
    cx, cy, r = 864, 176, 44
    circ = 2 * math.pi * r
    gap = 2.4

    donut_segs = []
    legend_rows = []
    offset_acc = 0.0
    for idx, (name, pct, col_dark, col_light) in enumerate(langs):
        col = col_dark if is_dark else col_light
        seg_len = max(2.0, (pct / 100.0) * circ - gap)
        dash_offset = -offset_acc
        begin_s = f"{0.08 + idx * 0.05:.2f}s"
        donut_segs.append(
            f'    <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="12" '
            f'stroke-dasharray="{seg_len:.2f} {circ:.2f}" stroke-dashoffset="{dash_offset:.2f}" '
            f'transform="rotate(-90 {cx} {cy})">\n'
            f'      <animate attributeName="stroke-dasharray" values="0 {circ:.2f};{seg_len:.2f} {circ:.2f}" '
            f'calcMode="spline" keyTimes="0;1" keySplines="0.22 1 0.36 1" '
            f'dur="0.6s" begin="{begin_s}" fill="freeze"/>\n'
            f'    </circle>'
        )
        offset_acc += (pct / 100.0) * circ

        # 24px row rhythm starting at y=124 (all 4px multiples)
        ry = 124 + idx * 24
        legend_rows.append(
            f'  <g>\n'
            f'    <rect x="628" y="{ry - 9}" width="8" height="8" rx="2" fill="{col}"/>\n'
            f'    <text x="644" y="{ry}" fill="{t["secondary"]}" font-family="{sans}" font-size="13" font-weight="400">{name}</text>\n'
            f'    <text x="780" y="{ry}" text-anchor="end" fill="{t["muted"]}" font-family="{mono}" font-size="12" font-weight="400">{pct:.0f}%</text>\n'
            f'  </g>'
        )

    bevel_hero = (
        f'  <line x1="16" y1="1.5" x2="944" y2="1.5" stroke="{t["hairline"]}" stroke-opacity="{t["bevel_op"]}" stroke-width="1"/>'
        if is_dark else ""
    )
    bevel_inner = (
        f'  <line x1="616" y1="65" x2="928" y2="65" stroke="{t["hairline"]}" stroke-opacity="{t["bevel_op"]}" stroke-width="1"/>'
        if is_dark else ""
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 272" width="960" height="272">
  <title>{DISPLAY_NAME} — Applied AI Engineer</title>

  <!-- Quiet tinted Ink surface, 16px outer radius, 8% hairline, subtle dark top bevel -->
  <rect x="0.5" y="0.5" width="959" height="271" rx="16" fill="{t["bg"]}" stroke="{t["hairline"]}" stroke-opacity="{t["hair_op"]}" stroke-width="1"/>
{bevel_hero}

  <!-- Quiet terminal header bar (48px height, zero macOS traffic-light clutter) -->
  <text x="24" y="29" fill="{t["muted"]}" font-family="{mono}" font-size="12" font-weight="400">~/adarsh</text>
  <text x="936" y="29" text-anchor="end" fill="{t["muted"]}" font-family="{mono}" font-size="12" font-weight="400">New Delhi, India</text>
  <line x1="24" y1="48" x2="936" y2="48" stroke="{t["hairline"]}" stroke-opacity="{t["hair_op"]}" stroke-width="1"/>

  <!-- Left column: Identity & focus (weights 400-500, strict 4px/8px vertical rhythm) -->
  <text x="24" y="100" fill="{t["text"]}" font-family="{sans}" font-size="32" font-weight="500" letter-spacing="-0.64">{DISPLAY_NAME}</text>
  <text x="24" y="128" fill="{t["secondary"]}" font-family="{sans}" font-size="15" font-weight="400">Applied AI Engineer - BCA (AI/ML) @ BVIMR</text>

  <!-- Three focus lines: quiet single accent arrow, calm body copy, zero trailing periods -->
  <text x="24" y="168" fill="{t["accent"]}" font-family="{mono}" font-size="13" font-weight="400">→</text>
  <text x="44" y="168" fill="{t["secondary"]}" font-family="{mono}" font-size="13" font-weight="400">Building adaptive AI inference, voice, and agent systems</text>

  <text x="24" y="196" fill="{t["accent"]}" font-family="{mono}" font-size="13" font-weight="400">→</text>
  <text x="44" y="196" fill="{t["secondary"]}" font-family="{mono}" font-size="13" font-weight="400">Python, FastAPI, ONNX, Docker, LangGraph, RAG, Voice AI</text>

  <text x="24" y="224" fill="{t["accent"]}" font-family="{mono}" font-size="13" font-weight="400">→</text>
  <text x="44" y="224" fill="{t["muted"]}" font-family="{mono}" font-size="13" font-weight="400">Learning every single day (Better than yesterday)</text>

  <!-- Right column: Moment 1 - Top languages across active repos (concentric 8px inner card) -->
  <rect x="608" y="64" width="328" height="184" rx="8" fill="{t["card"]}" stroke="{t["hairline"]}" stroke-opacity="{t["hair_op"]}" stroke-width="1"/>
{bevel_inner}
  <text x="628" y="92" fill="{t["text"]}" font-family="{sans}" font-size="13" font-weight="500">Top languages (active repos)</text>
  <line x1="628" y1="104" x2="916" y2="104" stroke="{t["hairline"]}" stroke-opacity="{t["hair_op"]}" stroke-width="1"/>

{chr(10).join(legend_rows)}

  <!-- Animated Donut (one-shot ease-out sweep, zero infinite spinning rings) -->
  <g>
    <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["track"]}" stroke-width="12"/>
{chr(10).join(donut_segs)}
    <text x="{cx}" y="{cy - 2}" text-anchor="middle" fill="{t["text"]}" font-family="{mono}" font-size="14" font-weight="500">{len(langs)}</text>
    <text x="{cx}" y="{cy + 14}" text-anchor="middle" fill="{t["muted"]}" font-family="{sans}" font-size="11" font-weight="400">languages</text>
  </g>
</svg>
"""


def build_contributions_svg(
    theme: str,
    total_contribs: int,
    public_repos: int,
    joined_label: str,
    monthly: list[tuple[str, int]],
) -> str:
    t = INK[theme]
    is_dark = theme == "dark"
    sans = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
    mono = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

    # Strict 4px/8px geometry:
    # Outer panel: 960 x 232, rx=16, 24px outer padding
    # Left column (x=24..264, w=240): Open typographic hierarchy (1 hero KPI + 2 quiet secondary stats below hairline)
    # Right column (x=312..896): Main chart spanning ~2/3 width (Unslop chart hierarchy rule)
    x0, x1 = 312.0, 896.0
    y_top, y_bot = 68.0, 188.0
    chart_w = x1 - x0
    chart_h = y_bot - y_top

    max_val = max((v for _, v in monthly), default=20)
    y_max = max(40, int(math.ceil(max_val / 20.0) * 20))

    n = len(monthly)
    pts: list[tuple[float, float]] = []
    for i, (_, val) in enumerate(monthly):
        px = x0 + (i / max(1, n - 1)) * chart_w
        py = y_bot - (val / y_max) * chart_h
        pts.append((px, py))

    line_d = smooth_spline_path(pts)
    area_d = f"{line_d} L {pts[-1][0]:.1f} {y_bot:.1f} L {pts[0][0]:.1f} {y_bot:.1f} Z"

    # Approximate true spline length for crisp, zero-lag draw-in animation
    path_len = 0.0
    for i in range(n - 1):
        path_len += math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
    path_len = max(200.0, round(path_len * 1.12, 1))

    peak_idx = max(range(n), key=lambda i: monthly[i][1])
    peak_x, peak_y = pts[peak_idx]
    peak_month, peak_val = monthly[peak_idx]

    # 4 horizontal hairline grid levels
    grid_svg = []
    for step in range(5):
        frac = step / 4.0
        gy = y_bot - frac * chart_h
        val_lbl = int(round(frac * y_max))
        dash = "" if step == 0 else ' stroke-dasharray="2 4"'
        grid_svg.append(
            f'  <line x1="{x0:.1f}" y1="{gy:.1f}" x2="{x1:.1f}" y2="{gy:.1f}" stroke="{t["hairline"]}" stroke-opacity="{t["hair_op"]}" stroke-width="1"{dash}/>\n'
            f'  <text x="{x1 + 12:.1f}" y="{gy + 4:.1f}" fill="{t["muted"]}" font-family="{mono}" font-size="11" font-weight="400">{val_lbl}</text>'
        )

    # X-axis labels (every 2nd month + last)
    x_labels = []
    for i, (lbl, _) in enumerate(monthly):
        if i % 2 == 0 or i == n - 1:
            col = t["secondary"] if i == peak_idx else t["muted"]
            x_labels.append(
                f'  <text x="{pts[i][0]:.1f}" y="{y_bot + 20:.1f}" text-anchor="middle" fill="{col}" font-family="{mono}" font-size="11" font-weight="400">{lbl}</text>'
            )

    bevel_outer = (
        f'  <line x1="16" y1="1.5" x2="944" y2="1.5" stroke="{t["hairline"]}" stroke-opacity="{t["bevel_op"]}" stroke-width="1"/>'
        if is_dark else ""
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 232" width="960" height="232">
  <title>{DISPLAY_NAME} — Contributions</title>
  <defs>
    <linearGradient id="area-wash-{theme}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t["accent"]}" stop-opacity="{"0.16" if is_dark else "0.11"}"/>
      <stop offset="100%" stop-color="{t["accent"]}" stop-opacity="0.0"/>
    </linearGradient>
  </defs>

  <rect x="0.5" y="0.5" width="959" height="231" rx="16" fill="{t["bg"]}" stroke="{t["hairline"]}" stroke-opacity="{t["hair_op"]}" stroke-width="1"/>
{bevel_outer}

  <!-- Left column: Open typographic hierarchy (zero box-in-a-box clutter, name only) -->
  <text x="24" y="40" fill="{t["text"]}" font-family="{sans}" font-size="16" font-weight="500" letter-spacing="-0.16">{DISPLAY_NAME}</text>
  <text x="24" y="58" fill="{t["muted"]}" font-family="{sans}" font-size="12" font-weight="400">Last 12 months</text>

  <!-- Hero figure (focal point of left column) -->
  <text x="24" y="112" fill="{t["text"]}" font-family="{mono}" font-size="36" font-weight="500" letter-spacing="-0.72">{total_contribs:,}</text>
  <text x="24" y="132" fill="{t["secondary"]}" font-family="{sans}" font-size="12" font-weight="400">Contributions</text>

  <!-- Quiet hairline separating primary KPI from secondary metadata -->
  <line x1="24" y1="152" x2="264" y2="152" stroke="{t["hairline"]}" stroke-opacity="{t["hair_op"]}" stroke-width="1"/>

  <!-- Two secondary figures side-by-side -->
  <text x="24" y="180" fill="{t["text"]}" font-family="{mono}" font-size="16" font-weight="500">{public_repos}</text>
  <text x="24" y="198" fill="{t["muted"]}" font-family="{sans}" font-size="12" font-weight="400">Public repos</text>

  <text x="148" y="180" fill="{t["text"]}" font-family="{mono}" font-size="16" font-weight="500">{joined_label}</text>
  <text x="148" y="198" fill="{t["muted"]}" font-family="{sans}" font-size="12" font-weight="400">Active since</text>

  <!-- Vertical hairline divider -->
  <line x1="288" y1="24" x2="288" y2="208" stroke="{t["hairline"]}" stroke-opacity="{t["hair_op"]}" stroke-width="1"/>

  <!-- Right column: Primary chart (2/3 width, single accent, hairline peak guide) -->
  <text x="312" y="40" fill="{t["text"]}" font-family="{sans}" font-size="13" font-weight="500">Monthly contributions</text>
  <text x="896" y="40" text-anchor="end" fill="{t["accent"]}" font-family="{mono}" font-size="12" font-weight="500">Peak {peak_val} · {peak_month}</text>

{chr(10).join(grid_svg)}

  <!-- Subtle vertical reference hairline locked to peak month -->
  <line x1="{peak_x:.1f}" y1="{peak_y:.1f}" x2="{peak_x:.1f}" y2="{y_bot:.1f}" stroke="{t["accent"]}" stroke-opacity="0.28" stroke-width="1" stroke-dasharray="2 3"/>

  <!-- Calm single-hue area wash -->
  <path d="{area_d}" fill="url(#area-wash-{theme})">
    <animate attributeName="opacity" values="0;1" calcMode="spline" keyTimes="0;1" keySplines="0.22 1 0.36 1" dur="0.65s" fill="freeze"/>
  </path>

  <!-- Crisp single-accent monotone spline (exact-length ease-out draw-in, zero infinite pulsing) -->
  <path d="{line_d}" fill="none" stroke="{t["accent"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="{path_len}" stroke-dashoffset="0">
    <animate attributeName="stroke-dashoffset" values="{path_len};0" calcMode="spline" keyTimes="0;1" keySplines="0.22 1 0.36 1" dur="0.75s" fill="freeze"/>
  </path>

  <!-- Single crisp peak marker (no glowing halo, no noisy dots on flat months) -->
  <circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="4" fill="{t["accent"]}" stroke="{t["bg"]}" stroke-width="2"/>

{chr(10).join(x_labels)}
</svg>
"""


def build_social_badges() -> None:
    """Emit three cohesive, theme-aware social badges on the exact Ink ramp (uniform height 28px,
    6px radius, 1:2 optical padding, 14px muted icons in one stroke family, weight 500)."""
    sans = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"

    # 1. LinkedIn (width 104, height 28)
    # 2. Email (width 218, height 28)
    # 3. Location (width 144, height 28)
    specs = [
        (
            "badge-linkedin",
            104,
            "LinkedIn",
            # Clean 14x14 monochrome LinkedIn glyph (even-odd)
            '<path fill="{icon}" fill-rule="evenodd" clip-rule="evenodd" d="M13.5 7h11a1.5 1.5 0 0 1 1.5 1.5v11a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 12 19.5v-11A1.5 1.5 0 0 1 13.5 7zm2.4 4.7a1.05 1.05 0 1 0 0-2.1 1.05 1.05 0 0 0 0 2.1zm-.9 1.2v5.1h1.8v-5.1H15zm3.1 0v5.1h1.8v-2.7c0-.72.14-1.42 1.04-1.42.88 0 .9.82.9 1.46V18h1.8v-3.02c0-1.48-.32-2.62-2.05-2.62-.83 0-1.39.46-1.62.89h-.02v-.74h-1.85z"/>',
        ),
        (
            "badge-email",
            218,
            "adarshshukla4312@gmail.com",
            # Clean Lucide-style 14x14 mail outline (stroke 1.5)
            '<rect x="12" y="9" width="14" height="10" rx="2" fill="none" stroke="{icon}" stroke-width="1.5"/>'
            '<path d="M12.8 10.2 L19 14.8 L25.2 10.2" fill="none" stroke="{icon}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>',
        ),
        (
            "badge-location",
            142,
            "New Delhi, India",
            # Clean Lucide-style 14x14 map-pin outline (stroke 1.5)
            '<path d="M19 20.5s5-4.1 5-8a5 5 0 1 0-10 0c0 3.9 5 8 5 8Z" fill="none" stroke="{icon}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
            '<circle cx="19" cy="12.5" r="1.6" fill="none" stroke="{icon}" stroke-width="1.5"/>',
        ),
    ]

    for base, w, label, icon_tpl in specs:
        for theme in ("dark", "light"):
            t = INK[theme]
            is_dark = theme == "dark"
            bevel = (
                f'  <line x1="6" y1="1.2" x2="{w - 6}" y2="1.2" stroke="{t["hairline"]}" stroke-opacity="0.10" stroke-width="1"/>\n'
                if is_dark else ""
            )
            svg = (
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 28" width="{w}" height="28">\n'
                f'  <title>{label}</title>\n'
                f'  <rect x="0.5" y="0.5" width="{w - 1}" height="27" rx="6" fill="{t["card"]}" stroke="{t["hairline"]}" stroke-opacity="{t["hair_op"]}" stroke-width="1"/>\n'
                f'{bevel}'
                f'  {icon_tpl.format(icon=t["muted"])}\n'
                f'  <text x="34" y="18" fill="{t["secondary"]}" font-family="{sans}" font-size="12" font-weight="500">{label}</text>\n'
                f'</svg>\n'
            )
            (ASSETS / f"{base}-{theme}.svg").write_text(svg, encoding="utf-8")


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is required to fetch live GitHub GraphQL stats.")
    user = fetch_github_stats(token)
    langs = compute_top_languages(user)
    monthly = compute_monthly_series(user)
    total_contribs = int(user["contributionsCollection"]["contributionCalendar"]["totalContributions"])
    public_repos = int(user["repositories"]["totalCount"])
    created_dt = datetime.strptime(user["createdAt"][:10], "%Y-%m-%d")
    joined_label = created_dt.strftime("%b %Y")

    ASSETS.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        (ASSETS / f"hero-{theme}.svg").write_text(build_hero_svg(theme, langs), encoding="utf-8")
        (ASSETS / f"activity-{theme}.svg").write_text(
            build_contributions_svg(theme, total_contribs, public_repos, joined_label, monthly),
            encoding="utf-8",
        )
    build_social_badges()
    print(f"Updated unslopped profile SVGs ({total_contribs} contribs, {public_repos} repos, top={[l[0] for l in langs]}).")


if __name__ == "__main__":
    main()
