#!/usr/bin/env python3
"""Update adarshshukla4312 GitHub profile animated SVG cards (Terminal Hero + Contributions Graph)
using live GitHub GraphQL API data. Zero external dependencies (Python 3 stdlib only)."""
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

LANG_PALETTE = {
    "Java":       ("#d98a2b", "#b07219"),
    "Python":     ("#38bdf8", "#3572A5"),
    "PHP":        ("#818cf8", "#4F5D95"),
    "TypeScript": ("#60a5fa", "#3178c6"),
    "JavaScript": ("#facc15", "#ca8a04"),
    "HTML":       ("#fb7185", "#e34c26"),
    "Rust":       ("#fb923c", "#c2410c"),
    "C++":        ("#f472b6", "#db2777"),
    "CSS":        ("#a78bfa", "#7c3aed"),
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
              primaryLanguage { name }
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
    counts: dict[str, int] = {}
    for item in user["contributionsCollection"]["commitContributionsByRepository"]:
        repo = item["repository"]
        if repo.get("isFork"):
            continue
        lang = (repo.get("primaryLanguage") or {}).get("name")
        if not lang:
            continue
        counts[lang] = counts.get(lang, 0) + int(item["contributions"]["totalCount"])
    if not counts:
        return [
            ("Java", 46.1, *LANG_PALETTE["Java"]),
            ("Python", 23.9, *LANG_PALETTE["Python"]),
            ("PHP", 12.4, *LANG_PALETTE["PHP"]),
            ("TypeScript", 10.3, *LANG_PALETTE["TypeScript"]),
            ("HTML", 7.3, *LANG_PALETTE["HTML"]),
        ]
    top = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:5]
    total = sum(v for _, v in top) or 1
    out = []
    for name, val in top:
        pct = round((val / total) * 100.0, 1)
        cd, cl = LANG_PALETTE.get(name, ("#94a3b8", "#64748b"))
        out.append((name, pct, cd, cl))
    return out


def compute_monthly_series(user: dict) -> list[tuple[str, int]]:
    by_month: OrderedDict[str, int] = OrderedDict()
    for w in user["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for d in w["contributionDays"]:
            ym = d["date"][:7]
            by_month[ym] = by_month.get(ym, 0) + int(d["contributionCount"])
    # Keep the latest 12 full/current months for a balanced 12-point spline
    items = list(by_month.items())[-12:]
    formatted = []
    for ym, cnt in items:
        dt = datetime.strptime(ym, "%Y-%m")
        formatted.append((dt.strftime("%b '%y"), cnt))
    return formatted


def smooth_spline_path(points: list[tuple[float, float]]) -> str:
    """Monotone-clamped cubic Bezier spline through (x, y) points (prevents overshoot below baseline)."""
    n = len(points)
    if n < 2:
        return ""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    # Compute secant slopes
    deltas = [(ys[i + 1] - ys[i]) / max(1e-6, xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [0.0] * n
    m[0] = deltas[0]
    m[-1] = deltas[-1]
    for i in range(1, n - 1):
        if deltas[i - 1] * deltas[i] <= 0:
            m[i] = 0.0
        else:
            m[i] = 0.5 * (deltas[i - 1] + deltas[i])
    # Fritsch-Carlson monotonicity constraint
    for i in range(n - 1):
        if abs(deltas[i]) < 1e-9:
            m[i] = 0.0
            m[i + 1] = 0.0
        else:
            a = m[i] / deltas[i]
            b = m[i + 1] / deltas[i]
            s = a * a + b * b
            if s > 9.0:
                tau = 3.0 / math.sqrt(s)
                m[i] = tau * a * deltas[i]
                m[i + 1] = tau * b * deltas[i]

    segs = [f"M {xs[0]:.1f} {ys[0]:.1f}"]
    for i in range(n - 1):
        dx = (xs[i + 1] - xs[i]) / 3.0
        c1x, c1y = xs[i] + dx, ys[i] + m[i] * dx
        c2x, c2y = xs[i + 1] - dx, ys[i + 1] - m[i + 1] * dx
        segs.append(f"C {c1x:.1f} {c1y:.1f}, {c2x:.1f} {c2y:.1f}, {xs[i + 1]:.1f} {ys[i + 1]:.1f}")
    return " ".join(segs)


def build_hero_svg(theme: str, langs: list[tuple[str, float, str, str]]) -> str:
    is_dark = theme == "dark"
    bg1 = "#0d1117" if is_dark else "#f8fafc"
    bg2 = "#111827" if is_dark else "#f1f5f9"
    grid = "#1e293b" if is_dark else "#e2e8f0"
    border = "#30363d" if is_dark else "#cbd5e1"
    divider = "#1e293b" if is_dark else "#e2e8f0"
    card_bg = "#0b1120" if is_dark else "#ffffff"
    card_border = "#1e293b" if is_dark else "#cbd5e1"
    title_col = "#f8fafc" if is_dark else "#0f172a"
    sub_col = "#94a3b8" if is_dark else "#475569"
    body_col = "#cbd5e1" if is_dark else "#334155"
    muted_col = "#64748b"
    accent1 = "#38bdf8" if is_dark else "#2563eb"
    accent2 = "#818cf8" if is_dark else "#6366f1"
    accent3 = "#34d399" if is_dark else "#059669"
    ring_track = "#1e293b" if is_dark else "#e2e8f0"

    cx, cy, r = 858, 174, 46
    circ = 2 * math.pi * r
    gap = 2.6

    donut_segs = []
    legend_rows = []
    offset_acc = 0.0
    for idx, (name, pct, col_dark, col_light) in enumerate(langs):
        col = col_dark if is_dark else col_light
        seg_len = max(2.0, (pct / 100.0) * circ - gap)
        dash_offset_final = -offset_acc
        begin_s = f"{0.10 + idx * 0.12:.2f}s"
        donut_segs.append(
            f'    <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="15" '
            f'stroke-dasharray="{seg_len:.2f} {circ:.2f}" stroke-dashoffset="{dash_offset_final:.2f}" '
            f'transform="rotate(-90 {cx} {cy})">\n'
            f'      <animate attributeName="stroke-dasharray" from="0 {circ:.2f}" to="{seg_len:.2f} {circ:.2f}" '
            f'dur="0.75s" begin="{begin_s}" fill="freeze"/>\n'
            f'    </circle>'
        )
        offset_acc += (pct / 100.0) * circ

        ry = 122 + idx * 25
        legend_rows.append(
            f'  <g>\n'
            f'    <animate attributeName="opacity" from="0.25" to="1" dur="0.45s" begin="{begin_s}" fill="freeze"/>\n'
            f'    <rect x="642" y="{ry - 10}" width="11" height="11" rx="2.5" fill="{col}"/>\n'
            f'    <text x="660" y="{ry}" fill="{body_col}" font-family="system-ui, -apple-system, \'Segoe UI\', sans-serif" font-size="12" font-weight="500">{name}</text>\n'
            f'    <text x="774" y="{ry}" text-anchor="end" fill="{muted_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11">{pct:.0f}%</text>\n'
            f'  </g>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 280" width="960" height="280">
  <title>{DISPLAY_NAME} — Applied AI Engineer</title>
  <defs>
    <pattern id="grid-{theme}" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="{grid}" stroke-width="0.8"/>
    </pattern>
    <linearGradient id="accent-line-{theme}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{accent1}"/>
      <stop offset="50%" stop-color="{accent2}"/>
      <stop offset="100%" stop-color="{accent3}"/>
    </linearGradient>
    <linearGradient id="term-bg-{theme}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
    <clipPath id="hero-clip-{theme}">
      <rect x="0" y="0" width="960" height="280" rx="14"/>
    </clipPath>
  </defs>

  <g clip-path="url(#hero-clip-{theme})">
    <rect x="0" y="0" width="960" height="280" fill="url(#term-bg-{theme})"/>
    <rect x="0" y="0" width="960" height="280" fill="url(#grid-{theme})" opacity="{"0.7" if is_dark else "0.85"}"/>
    <rect x="0" y="0" width="960" height="3.5" fill="url(#accent-line-{theme})"/>
  </g>
  <rect x="1" y="1" width="958" height="278" rx="13" fill="none" stroke="{border}" stroke-width="1.5"/>

  <circle cx="28" cy="26" r="5.5" fill="#ef4444" opacity="0.85"/>
  <circle cx="48" cy="26" r="5.5" fill="#f59e0b" opacity="0.85"/>
  <circle cx="68" cy="26" r="5.5" fill="#10b981" opacity="0.85"/>
  <text x="480" y="30" text-anchor="middle" fill="{muted_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12">adarsh@new-delhi — ~/applied-ai — zsh</text>
  <line x1="16" y1="44" x2="944" y2="44" stroke="{divider}" stroke-width="1"/>

  <text x="34" y="76" fill="{accent1}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12.5" font-weight="600">$ whoami</text>
  <text x="34" y="116" fill="{title_col}" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-size="36" font-weight="800" letter-spacing="-0.8">{DISPLAY_NAME}</text>
  <text x="34" y="142" fill="{sub_col}" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-size="15" font-weight="500">Applied AI Engineer - BCA (AI/ML) @ BVIMR</text>

  <text x="34" y="176" fill="{accent3}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12.5">→</text>
  <text x="52" y="176" fill="{body_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12.5">Building reliable and cost-efficient <tspan fill="{accent1}" font-weight="600">LLMs</tspan> and <tspan fill="{accent3}" font-weight="600">Agents</tspan>.</text>

  <text x="34" y="200" fill="{accent2}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12.5">→</text>
  <text x="52" y="200" fill="{body_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12.5">Python, FastAPI, Docker, LangChain, LangGraph, Agentic AI</text>

  <text x="34" y="224" fill="{accent1}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12.5">→</text>
  <text x="52" y="224" fill="{body_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12.5">Learning every single day <tspan fill="{muted_col}">(Better than yesterday)</tspan></text>

  <text x="34" y="252" fill="{accent1}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12.5" font-weight="600">$</text>
  <text x="52" y="252" fill="{muted_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12.5">pytest -q &amp;&amp; git push origin main</text>
  <rect x="302" y="240" width="8" height="14" rx="1.5" fill="{accent1}">
    <animate attributeName="opacity" values="1;1;0;0" dur="1.1s" repeatCount="indefinite"/>
  </rect>

  <rect x="626" y="60" width="310" height="196" rx="11" fill="{card_bg}" stroke="{card_border}" stroke-width="1.2"/>
  <circle cx="646" cy="82" r="4" fill="{accent3}">
    <animate attributeName="opacity" values="1;0.35;1" dur="2.2s" repeatCount="indefinite"/>
  </circle>
  <text x="658" y="86" fill="{title_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11.5" font-weight="700">TOP LANGUAGES BY COMMIT</text>
  <line x1="640" y1="98" x2="922" y2="98" stroke="{divider}" stroke-width="1"/>

{chr(10).join(legend_rows)}

  <g>
    <circle cx="{cx}" cy="{cy}" r="58" fill="none" stroke="{accent1}" stroke-width="1" stroke-dasharray="14 26 6 34" opacity="0.45">
      <animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="22s" repeatCount="indefinite"/>
    </circle>
    <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{ring_track}" stroke-width="15"/>
{chr(10).join(donut_segs)}
    <text x="{cx}" y="{cy - 2}" text-anchor="middle" fill="{title_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="15" font-weight="800">TOP {len(langs)}</text>
    <text x="{cx}" y="{cy + 13}" text-anchor="middle" fill="{muted_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="8.5" letter-spacing="0.8">COMMITS</text>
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
    is_dark = theme == "dark"
    bg1 = "#0d1117" if is_dark else "#f8fafc"
    bg2 = "#111827" if is_dark else "#f1f5f9"
    border = "#30363d" if is_dark else "#cbd5e1"
    divider = "#1e293b" if is_dark else "#e2e8f0"
    grid_line = "#1e293b" if is_dark else "#e2e8f0"
    pill_bg = "#0b1120" if is_dark else "#ffffff"
    pill_border = "#1e293b" if is_dark else "#cbd5e1"
    title_col = "#f8fafc" if is_dark else "#0f172a"
    body_col = "#cbd5e1" if is_dark else "#334155"
    muted_col = "#64748b"
    accent1 = "#38bdf8" if is_dark else "#2563eb"
    accent2 = "#818cf8" if is_dark else "#6366f1"
    accent3 = "#34d399" if is_dark else "#059669"

    # Chart bounding box (right side of 960x244 card)
    x0, x1 = 336.0, 902.0
    y_top, y_bot = 58.0, 198.0
    chart_w = x1 - x0
    chart_h = y_bot - y_top

    max_val = max((v for _, v in monthly), default=10)
    # Round ceiling cleanly to next multiple of 20
    y_max = max(40, int(math.ceil(max_val / 20.0) * 20))

    n = len(monthly)
    pts: list[tuple[float, float]] = []
    for i, (_, val) in enumerate(monthly):
        px = x0 + (i / max(1, n - 1)) * chart_w
        py = y_bot - (val / y_max) * chart_h
        pts.append((px, py))

    line_d = smooth_spline_path(pts)
    area_d = f"{line_d} L {pts[-1][0]:.1f} {y_bot:.1f} L {pts[0][0]:.1f} {y_bot:.1f} Z"

    # Peak point for glowing callout
    peak_idx = max(range(n), key=lambda i: monthly[i][1])
    peak_x, peak_y = pts[peak_idx]
    peak_label, peak_val = monthly[peak_idx]
    # Keep tooltip inside chart horizontally
    tip_w = 88
    tip_x = min(max(peak_x - tip_w / 2, x0 + 6), x1 - tip_w - 6)
    tip_y = max(24.0, peak_y - 32.0)

    # Horizontal dashed gridlines & Y ticks (4 levels)
    grid_svg = []
    for step in range(5):
        frac = step / 4.0
        gy = y_bot - frac * chart_h
        val_lbl = int(round(frac * y_max))
        dash = "" if step == 0 else ' stroke-dasharray="3 5"'
        grid_svg.append(
            f'  <line x1="{x0:.1f}" y1="{gy:.1f}" x2="{x1:.1f}" y2="{gy:.1f}" stroke="{grid_line}" stroke-width="1"{dash}/>\n'
            f'  <text x="{x1 + 10:.1f}" y="{gy + 3.5:.1f}" fill="{muted_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="10">{val_lbl}</text>'
        )

    # X-axis labels (every 2nd month + last)
    x_labels = []
    for i, (lbl, _) in enumerate(monthly):
        if i % 2 == 0 or i == n - 1:
            px = pts[i][0]
            short_lbl = lbl.split()[0]
            x_labels.append(
                f'  <text x="{px:.1f}" y="{y_bot + 19:.1f}" text-anchor="middle" fill="{muted_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="10">{short_lbl}</text>'
            )

    # Subtle dots on every non-zero point
    dots_svg = []
    for i, (_, val) in enumerate(monthly):
        if val <= 0 or i == peak_idx:
            continue
        px, py = pts[i]
        dots_svg.append(
            f'  <circle cx="{px:.1f}" cy="{py:.1f}" r="2.8" fill="{bg1}" stroke="{accent1}" stroke-width="1.8"/>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 244" width="960" height="244">
  <title>{DISPLAY_NAME} — GitHub Contributions</title>
  <defs>
    <linearGradient id="contrib-bg-{theme}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
    <linearGradient id="contrib-stroke-{theme}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{accent1}"/>
      <stop offset="55%" stop-color="{accent2}"/>
      <stop offset="100%" stop-color="{accent3}"/>
    </linearGradient>
    <linearGradient id="contrib-fill-{theme}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{accent1}" stop-opacity="{"0.34" if is_dark else "0.24"}"/>
      <stop offset="60%" stop-color="{accent2}" stop-opacity="{"0.10" if is_dark else "0.08"}"/>
      <stop offset="100%" stop-color="{accent3}" stop-opacity="0.0"/>
    </linearGradient>
    <clipPath id="contrib-clip-{theme}">
      <rect x="0" y="0" width="960" height="244" rx="14"/>
    </clipPath>
  </defs>

  <g clip-path="url(#contrib-clip-{theme})">
    <rect x="0" y="0" width="960" height="244" fill="url(#contrib-bg-{theme})"/>
    <rect x="0" y="0" width="960" height="2.5" fill="url(#contrib-stroke-{theme})" opacity="0.85"/>
  </g>
  <rect x="1" y="1" width="958" height="242" rx="13" fill="none" stroke="{border}" stroke-width="1.5"/>

  <!-- Left panel: Identity (Name ONLY, no username) & Modern Metric Tiles -->
  <circle cx="38" cy="36" r="4" fill="{accent3}">
    <animate attributeName="opacity" values="1;0.35;1" dur="2.2s" repeatCount="indefinite"/>
  </circle>
  <text x="50" y="40" fill="{title_col}" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-size="18" font-weight="700" letter-spacing="-0.3">{DISPLAY_NAME}</text>
  <text x="34" y="60" fill="{muted_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="10.5" letter-spacing="0.5">GITHUB ACTIVITY · 12 MONTHS</text>

  <!-- Metric 1: Contributions -->
  <rect x="34" y="76" width="264" height="44" rx="9" fill="{pill_bg}" stroke="{pill_border}" stroke-width="1"/>
  <rect x="46" y="88" width="4" height="20" rx="2" fill="{accent1}"/>
  <text x="60" y="103" fill="{title_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="17" font-weight="800">{total_contribs:,}</text>
  <text x="284" y="102" text-anchor="end" fill="{muted_col}" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-size="11.5">Contributions</text>

  <!-- Metric 2: Public Repos -->
  <rect x="34" y="128" width="264" height="44" rx="9" fill="{pill_bg}" stroke="{pill_border}" stroke-width="1"/>
  <rect x="46" y="140" width="4" height="20" rx="2" fill="{accent2}"/>
  <text x="60" y="155" fill="{title_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="17" font-weight="800">{public_repos}</text>
  <text x="284" y="154" text-anchor="end" fill="{muted_col}" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-size="11.5">Public Repos</text>

  <!-- Metric 3: Joined -->
  <rect x="34" y="180" width="264" height="44" rx="9" fill="{pill_bg}" stroke="{pill_border}" stroke-width="1"/>
  <rect x="46" y="192" width="4" height="20" rx="2" fill="{accent3}"/>
  <text x="60" y="207" fill="{title_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="14.5" font-weight="700">{joined_label}</text>
  <text x="284" y="206" text-anchor="end" fill="{muted_col}" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-size="11.5">Active Since</text>

  <!-- Vertical separator -->
  <line x1="316" y1="24" x2="316" y2="220" stroke="{divider}" stroke-width="1"/>

  <!-- Right panel: Smooth Animated Area Spline -->
  <text x="336" y="38" fill="{body_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11" font-weight="600" letter-spacing="0.4">MONTHLY CONTRIBUTION VELOCITY</text>
  <text x="902" y="38" text-anchor="end" fill="{muted_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="10.5">last 12 months</text>

{chr(10).join(grid_svg)}

  <!-- Gradient area fill -->
  <path d="{area_d}" fill="url(#contrib-fill-{theme})">
    <animate attributeName="opacity" from="0.2" to="1" dur="0.9s" fill="freeze"/>
  </path>

  <!-- Animated spline stroke -->
  <path d="{line_d}" fill="none" stroke="url(#contrib-stroke-{theme})" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="1400" stroke-dashoffset="0">
    <animate attributeName="stroke-dashoffset" from="1400" to="0" dur="1.3s" fill="freeze"/>
  </path>

{chr(10).join(dots_svg)}

  <!-- Glowing peak beacon + pill label -->
  <circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="9" fill="{accent3}" opacity="0.22">
    <animate attributeName="r" values="6;13;6" dur="2.6s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.32;0.08;0.32" dur="2.6s" repeatCount="indefinite"/>
  </circle>
  <circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="4.2" fill="{accent3}" stroke="{bg1}" stroke-width="2"/>
  <rect x="{tip_x:.1f}" y="{tip_y:.1f}" width="{tip_w}" height="21" rx="6" fill="{pill_bg}" stroke="{accent3}" stroke-width="1"/>
  <text x="{tip_x + tip_w / 2:.1f}" y="{tip_y + 14:.1f}" text-anchor="middle" fill="{title_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="10" font-weight="700">{peak_val} · {peak_label.split()[0]}</text>

{chr(10).join(x_labels)}
</svg>
"""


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
        (ASSETS / f"contributions-{theme}.svg").write_text(
            build_contributions_svg(theme, total_contribs, public_repos, joined_label, monthly),
            encoding="utf-8",
        )
    print(f"Updated hero & contributions SVGs ({total_contribs} contribs, {public_repos} repos, top={[l[0] for l in langs]}).")


if __name__ == "__main__":
    main()
