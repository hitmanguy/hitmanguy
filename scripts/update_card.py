#!/usr/bin/env python3
"""Generate dark_mode.svg and light_mode.svg GitHub profile cards.

Uses Python 3 standard library only so GitHub Actions runs cleanly with zero
external dependencies. Reads personal fields from profile_config.json and
fetches live GitHub stats via GraphQL + REST APIs.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "profile_config.json"
ASSETS_DIR = ROOT / "assets"

LUCARIO_PALETTE_LIGHT: dict[str, str] = {
    "a": "#5a5a5a",
    "b": "#101010",
    "c": "#29739c",
    "d": "#393939",
    "e": "#4a9cee",
    "f": "#838383",
    "g": "#104a7b",
    "h": "#e6e69c",
    "i": "#b4b462",
    "j": "#ffffff",
    "k": "#d5d5d5",
    "l": "#de4141",
    "m": "#a43131",
}

# Lift darkest outline slightly on dark mode so ears/mask stay crisp on #0d1117
LUCARIO_PALETTE_DARK: dict[str, str] = {
    "a": "#5a5a5a",
    "b": "#233044",
    "c": "#29739c",
    "d": "#393939",
    "e": "#4a9cee",
    "f": "#838383",
    "g": "#104a7b",
    "h": "#e6e69c",
    "i": "#b4b462",
    "j": "#ffffff",
    "k": "#d5d5d5",
    "l": "#de4141",
    "m": "#a43131",
}

LUCARIO_SPRITE: list[str] = [
    ".......................g......................",
    "......................geg.....................",
    "......................geg.....................",
    ".............gg.......geeb....................",
    ".............beg.....ceeeb....................",
    ".............beeg....geeeg....................",
    ".............beecg...ggeecb...................",
    ".............bedcb...gddecb...................",
    "..............bddcb..gddecb...................",
    "..............badgdddgcdccb...................",
    "..............bcgdaaagecccb...................",
    "...............beafaeeeeecab..................",
    "...............baffeeeeeeaabd.................",
    "..............deffaeeeeeaaaabd................",
    "..............baffeeeeaaaaaabddd..............",
    "..............bfffefaaabaaaaabddd.............",
    "..............dffffaabmjaaaaabdddd............",
    ".............dffffabmbljaaacbdddddb...........",
    "............dffffaaalljaaaccbbddaaab..........",
    "...........daffaaaaaaaaacccbdbdaaaab..........",
    "...........baaaaaacccccccccbddbaaaaab.........",
    "............bbbcccccddcccgbdddbaaaaab.........",
    "............daabbbbbcccgbb.bdddbaaaab.........",
    "............bdaaadagggcb....bdddbaadb.........",
    "....aaa......bbddbbiccchbb...bbb.bbb..........",
    "..bddffd........bhhdidhhib............aa......",
    ".bffadfad......badihhhhihhbb........dbffd.....",
    ".bdffabad.....affbbihhhidaaab......dafdfad....",
    "bffadabb......dfbjjkfhhdffagb......bfffbad....",
    "baffabad......daabkkdhhiffgcd.....bfadfaab....",
    ".dabbaad.....gcbaabbhhhdaagccd....bfffbad.....",
    ".daaaaaad....gccbbdhhhhdaabged..ddabffaada....",
    "..daaaaaad..gecg..bhhhiidb.beegdcdaaaaaakd....",
    "...baaaaeecgecb...bihidd....beeeaaaaaaakjja...",
    "....bbaaeeeeeb...biiiid......gecaaaaaabddkka..",
    "......bbaeecb....biiiid......beeecabbb...ddd..",
    "........bbbg....biiiiiib......bdbbb...........",
    "...............baihhidaabb....................",
    ".............bdaadhdhaaaagbb............cc....",
    "...........cgegaaadaaaaadeeeb..........ceeg...",
    "..........ceeeeddaaaaaddeeeeeb........ceeeeg..",
    ".........ceeeeeecbbbdcceeeeeceb.....ggeeecccg.",
    "........geeeeeeecccccceeeeeeecb...ggeeecccccg.",
    "........geeeeeecccccceeeeeeececbggcccccbbccccg",
    ".......gceeeeeeccccccceeeeeecccbccccccb..bbccg",
    ".......gceeeeeccgbbccceeeeeccccbccccbb.....bcg",
    ".......gccceeccccg.bgcceeeecccccbggg........bb",
    "........gccccccccg...bccecccccccb.............",
    ".........bcccccgg.....bgccccccccb.............",
    "..........bbbbbb........bccccgbb..............",
    "...........bdddd.........bbbgaad..............",
    "............bdddb..........daaad..............",
    "............bdddb...........baaaa.............",
    "...........bdddb.............baaad............",
    "..........dadddd..............daaad...........",
    ".......bddfaadb...............ddaaad..........",
    ".....bdfffffad.................baaffaa........",
    "...bdffadfffb..................bafffffad......",
    "..bfdfaffffab...................dfffffffd.....",
    "..badadffabb....................bffaffaffb....",
    "...bbbbbbb......................daffdffdab....",
    ".................................baadaadb.....",
    "..................................bbbbbd......",
]

CAPTION = "[ #448 LUCARIO ]"

# Line width in monospace characters for the right-hand spec panel
SPEC_WIDTH = 62

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "header_bg": "#161b22",
        "header_text": "#8b949e",
        "divider": "#21262d",
        "dot_r": "#f85149",
        "dot_y": "#d29922",
        "dot_g": "#3fb950",
        "ascii_frame": "#58a6ff",
        "ascii_core": "#d2a8ff",
        "ascii_caption": "#79c0ff",
        "aura": "#38bdf8",
        "aura_opacity": "0.17",
        "title": "#e6edf3",
        "section": "#8b949e",
        "key_primary": "#58a6ff",
        "key_secondary": "#e3b341",
        "dots": "#30363d",
        "value": "#e6edf3",
        "muted": "#6e7681",
        "accent": "#d2a8ff",
        "add": "#3fb950",
        "del": "#f85149",
        "quote": "#c9d1d9",
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "header_bg": "#f6f8fa",
        "header_text": "#57606a",
        "divider": "#d8dee4",
        "dot_r": "#cf222e",
        "dot_y": "#9a6700",
        "dot_g": "#1a7f37",
        "ascii_frame": "#0969da",
        "ascii_core": "#8250df",
        "ascii_caption": "#0969da",
        "aura": "#0ea5e9",
        "aura_opacity": "0.11",
        "title": "#1f2328",
        "section": "#57606a",
        "key_primary": "#0969da",
        "key_secondary": "#9a6700",
        "dots": "#d0d7de",
        "value": "#1f2328",
        "muted": "#8c959f",
        "accent": "#8250df",
        "add": "#1a7f37",
        "del": "#cf222e",
        "quote": "#24292f",
    },
}


def get_token() -> str:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        return token
    try:
        out = subprocess.check_output(["gh", "auth", "token"], text=True, stderr=subprocess.DEVNULL)
        return out.strip()
    except Exception:
        return ""


def api_request(url: str, token: str, method: str = "GET", payload: dict[str, Any] | None = None) -> tuple[int, Any]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "hitmanguy-profile-card-updater",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="ignore")
        try:
            body = json.loads(raw) if raw else None
        except Exception:
            body = raw
        return e.code, body
    except Exception:
        return 0, None


def fetch_github_stats(username: str, token: str) -> dict[str, Any]:
    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER) {
          totalCount
          nodes {
            name
            nameWithOwner
            isPrivate
            isFork
            stargazerCount
            diskUsage
            defaultBranchRef {
              target {
                ... on Commit {
                  history(first: 1) { totalCount }
                }
              }
            }
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges { size node { name } }
            }
          }
        }
        contributionsCollection {
          totalCommitContributions
          restrictedContributionsCount
          contributionCalendar { totalContributions }
        }
      }
    }
    """
    status, data = api_request(
        "https://api.github.com/graphql",
        token,
        method="POST",
        payload={"query": query, "variables": {"login": username}},
    )
    if status != 200 or not isinstance(data, dict) or "data" not in data or not data["data"].get("user"):
        raise RuntimeError(f"GraphQL query failed (HTTP {status}): {data}")

    user = data["data"]["user"]
    repos = user["repositories"]["nodes"]
    owned_repos = [r for r in repos if not r.get("isFork")]

    total_repos = len(owned_repos)
    public_repos = sum(1 for r in owned_repos if not r.get("isPrivate"))
    total_stars = sum(r.get("stargazerCount", 0) for r in repos)
    followers = user["followers"]["totalCount"]

    total_commits = 0
    for r in owned_repos:
        ref = r.get("defaultBranchRef")
        if ref and ref.get("target") and ref["target"].get("history"):
            total_commits += ref["target"]["history"]["totalCount"]

    contrib_commits = user["contributionsCollection"].get("totalCommitContributions", 0)
    contrib_total = user["contributionsCollection"]["contributionCalendar"].get("totalContributions", 0)
    display_commits = max(total_commits, contrib_commits)

    # Fetch additions/deletions via REST code_frequency on owned non-fork repos (concurrently)
    total_add = 0
    total_del = 0
    code_freq_hits = 0
    lang_bytes = 0
    cf_repos: list[str] = []
    for r in owned_repos:
        for edge in (r.get("languages") or {}).get("edges") or []:
            lang_bytes += edge.get("size", 0)
        if r.get("defaultBranchRef"):
            cf_repos.append(r["nameWithOwner"])

    def _fetch_cf(repo_name: str) -> tuple[bool, int, int]:
        cf_url = f"https://api.github.com/repos/{repo_name}/stats/code_frequency"
        cf_status, cf_data = api_request(cf_url, token)
        if cf_status == 202:
            time.sleep(1.5)
            cf_status, cf_data = api_request(cf_url, token)
        if cf_status == 200 and isinstance(cf_data, list):
            add_sum = 0
            del_sum = 0
            for week in cf_data:
                if isinstance(week, list) and len(week) >= 3:
                    add_sum += max(0, int(week[1]))
                    del_sum += abs(int(week[2]))
            return True, add_sum, del_sum
        return False, 0, 0

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(_fetch_cf, name) for name in cf_repos]
        for fut in as_completed(futures):
            ok, a, d = fut.result()
            if ok:
                code_freq_hits += 1
                total_add += a
                total_del += d

    # Note: if GitHub hasn't cached code_frequency yet for any repo, fall back
    # to estimating approximate source LOC from language bytes (~38 bytes/line).
    loc_is_estimate = False
    if code_freq_hits == 0 and lang_bytes > 0:
        loc_is_estimate = True
        est_lines = max(1, lang_bytes // 38)
        total_add = est_lines
        total_del = 0

    return {
        "total_repos": total_repos,
        "public_repos": public_repos,
        "stars": total_stars,
        "followers": followers,
        "commits": display_commits,
        "contributions_year": contrib_total,
        "loc_add": total_add,
        "loc_del": total_del,
        "loc_net": max(0, total_add - total_del),
        "loc_is_estimate": loc_is_estimate,
        "code_freq_hits": code_freq_hits,
    }


def make_kv_row(
    key: str,
    value: str,
    key_color: str,
    value_color: str,
    dots_color: str,
    width: int = SPEC_WIDTH,
) -> str:
    prefix = f". {key}:"
    # Truncate value safely if it ever exceeds remaining width
    min_dots = 2
    max_val_len = width - len(prefix) - min_dots - 2
    if len(value) > max_val_len:
        value = value[: max(1, max_val_len - 1)] + "…"
    dots_count = max(min_dots, width - len(prefix) - len(value) - 2)
    dots = "." * dots_count
    return (
        f'<tspan fill="{dots_color}">. </tspan>'
        f'<tspan fill="{key_color}">{escape(key)}:</tspan>'
        f'<tspan fill="{dots_color}"> {dots} </tspan>'
        f'<tspan fill="{value_color}">{escape(value)}</tspan>'
    )


def make_section_row(title: str, title_color: str, line_color: str, width: int = SPEC_WIDTH) -> str:
    lead = f"- {title} "
    dashes = "-" * max(3, width - len(lead))
    return (
        f'<tspan fill="{line_color}">- </tspan>'
        f'<tspan fill="{title_color}" font-weight="600">{escape(title)}</tspan>'
        f'<tspan fill="{line_color}"> {dashes}</tspan>'
    )


def make_dual_stat_row(
    k1: str,
    v1: str,
    k2: str,
    v2: str,
    key_color: str,
    val_color: str,
    dots_color: str,
    sep_color: str,
    width: int = SPEC_WIDTH,
) -> str:
    half_left = width // 2 - 2
    half_right = width - half_left - 3

    p1 = f". {k1}:"
    d1 = "." * max(2, half_left - len(p1) - len(v1) - 2)

    p2 = f"{k2}:"
    d2 = "." * max(2, half_right - len(p2) - len(v2) - 2)

    return (
        f'<tspan fill="{dots_color}">. </tspan>'
        f'<tspan fill="{key_color}">{escape(k1)}:</tspan>'
        f'<tspan fill="{dots_color}"> {d1} </tspan>'
        f'<tspan fill="{val_color}">{escape(v1)}</tspan>'
        f'<tspan fill="{sep_color}"> | </tspan>'
        f'<tspan fill="{key_color}">{escape(k2)}:</tspan>'
        f'<tspan fill="{dots_color}"> {d2} </tspan>'
        f'<tspan fill="{val_color}">{escape(v2)}</tspan>'
    )


def make_loc_row(stats: dict[str, Any], theme: dict[str, str], width: int = SPEC_WIDTH) -> str:
    key = "Lines of Code"
    add_s = f"{stats['loc_add']:,}++"
    if stats["loc_is_estimate"]:
        val_plain = f"~{stats['loc_net']:,} est."
        return make_kv_row(key, val_plain, theme["key_secondary"], theme["value"], theme["dots"], width)

    del_s = f"{stats['loc_del']:,}--"
    net_s = f"{stats['loc_net']:,}"
    val_full = f"{net_s} ({add_s}, {del_s})"
    prefix = f". {key}:"
    dots_count = max(2, width - len(prefix) - len(val_full) - 2)
    dots = "." * dots_count
    return (
        f'<tspan fill="{theme["dots"]}">. </tspan>'
        f'<tspan fill="{theme["key_secondary"]}">{escape(key)}:</tspan>'
        f'<tspan fill="{theme["dots"]}"> {dots} </tspan>'
        f'<tspan fill="{theme["value"]}">{escape(net_s)} </tspan>'
        f'<tspan fill="{theme["dots"]}">(</tspan>'
        f'<tspan fill="{theme["add"]}">{escape(add_s)}</tspan>'
        f'<tspan fill="{theme["dots"]}">, </tspan>'
        f'<tspan fill="{theme["del"]}">{escape(del_s)}</tspan>'
        f'<tspan fill="{theme["dots"]}">)</tspan>'
    )


def render_lucario_sprite(theme_name: str, center_x: float = 164.0, top_y: float = 68.0, px: float = 5.6) -> list[str]:
    palette = LUCARIO_PALETTE_DARK if theme_name == "dark" else LUCARIO_PALETTE_LIGHT
    sprite_w = len(LUCARIO_SPRITE[0])
    start_x = center_x - (sprite_w * px) / 2.0
    elems: list[str] = []
    # Run-length encode horizontal pixels per row for compact, crisp SVG output
    for y_idx, row in enumerate(LUCARIO_SPRITE):
        y = top_y + y_idx * px
        x_idx = 0
        n = len(row)
        while x_idx < n:
            ch = row[x_idx]
            if ch == ".":
                x_idx += 1
                continue
            run_end = x_idx + 1
            while run_end < n and row[run_end] == ch:
                run_end += 1
            run_w = (run_end - x_idx) * px
            color = palette[ch]
            x = start_x + x_idx * px
            # +0.15px overlap prevents hairline anti-aliasing seams between rects
            elems.append(
                f'    <rect x="{x:.2f}" y="{y:.2f}" width="{run_w + 0.15:.2f}" height="{px + 0.15:.2f}" fill="{color}"/>'
            )
            x_idx = run_end
    return elems


def render_svg(config: dict[str, Any], stats: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    width_px = 920
    height_px = 546
    header_h = 34
    font_size = 13
    line_h = 18.0
    font_family = "'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"

    # Left column: Lucario (#448) pixel-art sprite
    sprite_elems = render_lucario_sprite(theme_name, center_x=166.0, top_y=66.0, px=5.65)
    caption_y = 456.0
    caption_elem = (
        f'  <text x="166" y="{caption_y:.1f}" text-anchor="middle" class="mono" '
        f'fill="{t["ascii_caption"]}" font-weight="600" letter-spacing="0.6">{escape(CAPTION)}</text>'
    )

    # Right column: spec panel
    contact = config.get("contact", {})
    linkedin_val = contact.get("linkedin") or "coming soon"
    linkedin_color = t["value"] if contact.get("linkedin") else t["muted"]
    portfolio_val = contact.get("portfolio") or "coming soon"
    portfolio_color = t["value"] if contact.get("portfolio") else t["muted"]

    handle = config["handle"]
    header_dashes = "-" * max(4, SPEC_WIDTH - len(handle) - 1)
    repos_str = f"{stats['total_repos']} (Pub:{stats['public_repos']})"

    rows: list[str] = [
        f'<tspan fill="{t["title"]}" font-weight="700">{escape(handle)}</tspan><tspan fill="{t["divider"]}"> {header_dashes}</tspan>',
        make_kv_row("Focus", config["focus"], t["key_primary"], t["value"], t["dots"]),
        make_kv_row("Location", config["location"], t["key_primary"], t["value"], t["dots"]),
        make_kv_row("Tracks", config["tracks"], t["key_primary"], t["value"], t["dots"]),
        make_kv_row("Languages", config["languages"], t["key_primary"], t["value"], t["dots"]),
        make_kv_row("Tooling", config["tooling"], t["key_primary"], t["value"], t["dots"]),
        "",
        make_kv_row("Hobbies.Software", config["hobbies_software"], t["key_primary"], t["value"], t["dots"]),
        make_kv_row("Hobbies.Hardware", config["hobbies_hardware"], t["key_primary"], t["value"], t["dots"]),
        make_kv_row("On.Repeat", config["favorite_track"], t["accent"], t["accent"], t["dots"]),
        "",
        make_section_row("Contact", t["section"], t["divider"]),
        make_kv_row("Email", contact.get("email", ""), t["key_secondary"], t["value"], t["dots"]),
        make_kv_row("GitHub", contact.get("github", config["username"]), t["key_secondary"], t["value"], t["dots"]),
        make_kv_row("LinkedIn", linkedin_val, t["key_secondary"], linkedin_color, t["dots"]),
        make_kv_row("Portfolio", portfolio_val, t["key_secondary"], portfolio_color, t["dots"]),
        "",
        make_section_row("GitHub Stats", t["section"], t["divider"]),
        make_dual_stat_row("Repos", repos_str, "Stars", f"{stats['stars']:,}", t["key_secondary"], t["value"], t["dots"], t["divider"]),
        make_dual_stat_row("Commits", f"{stats['commits']:,}", "Followers", f"{stats['followers']:,}", t["key_secondary"], t["value"], t["dots"], t["divider"]),
        make_loc_row(stats, t),
    ]

    spec_x = 342
    spec_y_start = 82
    spec_elements: list[str] = []
    for idx, row in enumerate(rows):
        if not row:
            continue
        y = spec_y_start + idx * line_h
        spec_elements.append(
            f'  <text x="{spec_x}" y="{y:.1f}" xml:space="preserve">{row}</text>'
        )

    # Quote footer
    quote_line = f'"{config["quote"]}"  - {config["quote_source"]}'
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width_px}" height="{height_px}" viewBox="0 0 {width_px} {height_px}" role="img" aria-label="Sahil Chauhan GitHub profile card">
  <style>
    .mono {{
      font-family: {font_family};
      font-size: {font_size}px;
      text-rendering: geometricPrecision;
    }}
    .small {{
      font-family: {font_family};
      font-size: 11.5px;
      text-rendering: geometricPrecision;
    }}
  </style>

  <defs>
    <radialGradient id="lucario-aura" cx="50%" cy="48%" r="50%">
      <stop offset="0%" stop-color="{t['aura']}" stop-opacity="{t['aura_opacity']}"/>
      <stop offset="65%" stop-color="{t['aura']}" stop-opacity="0.03"/>
      <stop offset="100%" stop-color="{t['aura']}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <!-- Window Container -->
  <rect x="0.75" y="0.75" width="{width_px - 1.5}" height="{height_px - 1.5}" rx="12" ry="12" fill="{t['bg']}" stroke="{t['border']}" stroke-width="1.5"/>

  <!-- Header Bar -->
  <path d="M 1 12.75 Q 1 1 12.75 1 L {width_px - 12.75} 1 Q {width_px - 1} 1 {width_px - 1} 12.75 L {width_px - 1} {header_h} L 1 {header_h} Z" fill="{t['header_bg']}"/>
  <line x1="1" y1="{header_h}" x2="{width_px - 1}" y2="{header_h}" stroke="{t['divider']}" stroke-width="1"/>
  <circle cx="22" cy="17.5" r="5" fill="{t['dot_r']}" opacity="0.88"/>
  <circle cx="38" cy="17.5" r="5" fill="{t['dot_y']}" opacity="0.88"/>
  <circle cx="54" cy="17.5" r="5" fill="{t['dot_g']}" opacity="0.88"/>
  <text x="{width_px / 2:.1f}" y="21.5" text-anchor="middle" fill="{t['header_text']}" class="small">{escape(handle)}: ~/profile</text>

  <!-- Subtle vertical divider -->
  <line x1="322" y1="{header_h + 18}" x2="322" y2="{height_px - 62}" stroke="{t['divider']}" stroke-width="1" stroke-dasharray="3,4"/>

  <!-- Left Column: Lucario (#448) Aura & Pixel Sprite -->
  <ellipse cx="166" cy="252" rx="116" ry="152" fill="url(#lucario-aura)"/>
  <g id="lucario-sprite" shape-rendering="crispEdges">
{chr(10).join(sprite_elems)}
  </g>
{caption_elem}

  <!-- Right Column: Spec Panel -->
  <g class="mono">
{chr(10).join(spec_elements)}
  </g>

  <!-- Footer Quote Bar -->
  <line x1="22" y1="{height_px - 48}" x2="{width_px - 22}" y2="{height_px - 48}" stroke="{t['divider']}" stroke-width="1"/>
  <text x="26" y="{height_px - 20}" class="small" fill="{t['quote']}" font-style="italic">{escape(quote_line)}</text>
  <text x="{width_px - 26}" y="{height_px - 20}" text-anchor="end" class="small" fill="{t['muted']}">synced {updated}</text>
</svg>
"""
    return svg


def main() -> int:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    username = config["username"]
    token = get_token()
    if not token:
        print("ERROR: No GITHUB_TOKEN found and `gh auth token` failed.", file=sys.stderr)
        return 1

    print(f"Fetching GitHub stats for {username}...")
    stats = fetch_github_stats(username, token)
    print(f"Stats: {json.dumps(stats)}")

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        out_path = ASSETS_DIR / f"{theme}_mode.svg"
        svg = render_svg(config, stats, theme)
        out_path.write_text(svg, encoding="utf-8")
        print(f"Wrote {out_path} ({len(svg)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
