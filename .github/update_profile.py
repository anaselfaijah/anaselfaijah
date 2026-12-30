"""Refresh the profile from public GitHub data, leaving the intro alone."""
import base64
import json
import math
import os
import re
from collections import Counter
from html import escape
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

USER = "anaselfaijah"
ROOT = Path(__file__).resolve().parents[1]
PR_LIMIT = 5
PROJECTS = {
    "actualbudget/actual": ("Actual Budget", "actual.png"),
    "passbolt/passbolt_browser_extension": ("Passbolt", "passbolt.png"),
    "robinherbots/inputmask": ("Inputmask", "inputmask.png"),
    "python/mypy": ("mypy", "mypy.png"),
    "bcuninstaller/bulk-crap-uninstaller": ("BCUninstaller", "bcu.png"),
}
START = "<!-- recent-prs:start -->"
END = "<!-- recent-prs:end -->"
PALETTE = ("#6cebd2", "#ffba83", "#b89bff", "#ff8db4", "#8cc9ff", "#ffd571", "#91e899")
FONT = "Consolas, 'Liberation Mono', 'Courier New', monospace"
SANS = "'Segoe UI', Helvetica, Arial, sans-serif"
PR_ICON = "M5 9v6M12 6h4q3 0 3 3v6M15 3l-3 3 3 3M5 3a3 3 0 1 0 .01 0M5 15a3 3 0 1 0 .01 0M19 15a3 3 0 1 0 .01 0"
MERGED_ICON = "M6 8v8M6 8q1 10 10 10M6 2a3 3 0 1 0 .01 0M6 16a3 3 0 1 0 .01 0M19 15a3 3 0 1 0 .01 0"


def github(path, **params):
    url = f"https://api.github.com/{path}"
    if params:
        url += "?" + urlencode(params)
    req = Request(url, headers={"Accept": "application/vnd.github+json",
                                "User-Agent": USER + "-readme"})
    if token := os.getenv("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + token)
    with urlopen(req, timeout=25) as response:
        return json.load(response)


def fetch():
    repos = []
    page = 1
    while True:
        batch = github(f"users/{USER}/repos", type="owner", per_page=100, page=page)
        for repo in batch:
            if repo["private"] or repo["fork"] or repo["name"].lower() == USER:
                continue
            name = quote(repo["name"], safe="")
            langs = github(f"repos/{USER}/{name}/languages")
            repos.append({"langs": langs, "stars": repo["stargazers_count"]})
        if len(batch) < 100:
            break
        page += 1

    query = f"author:{USER} is:pr is:public"
    prs = github("search/issues", q=query, sort="created", order="desc", per_page=PR_LIMIT)
    merged = github("search/issues", q=query + " is:merged", per_page=1)
    if prs["incomplete_results"] or merged["incomplete_results"]:
        raise RuntimeError("Incomplete search results, keeping the previous profile")
    if len(prs["items"]) != min(PR_LIMIT, prs["total_count"]) or merged["total_count"] > prs["total_count"]:
        raise RuntimeError("Inconsistent PR counts")
    return repos, prs["total_count"], merged["total_count"], prs["items"]


def text(x, y, label, size, color, weight=600, anchor="start", font=FONT):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-family="{font}" '
            f'font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">'
            f'{escape(str(label))}</text>')


def panel(x, y, heading, accent, height):
    return f'''<g transform="translate({x} {y})">
  <rect x="1" y="1" width="488" height="{height-2}" rx="18" fill="url(#sky)" stroke="#3b345c" stroke-width="2"/>
  <path d="M29 28l9 8-9 8m13 0h11" stroke="{accent}" stroke-width="3.5" stroke-linejoin="round" fill="none"/>
  {text(67, 43, heading, 24, "#fff0d3", 700)}
  <path fill="{accent}" d="M447 24h3v7h6v3h-6v7h-3v-7h-6v-3h6z"/>
  <path fill="#9780d3" d="M462 39h2v4h4v2h-4v4h-2v-4h-4v-2h4zM429 39h3v3h-3z"/>
  <path stroke="#40375e" d="M27 64h436"/>'''


def pixel_cat(cx, cy):
    pixels = [
        ".b.............b.",
        ".bb...........bb.",
        ".bfb.........bfb.",
        ".bpfbbfffffbbfpb.",
        ".bppffrfrfrffppb.",
        ".bffffrfrfrffffb.",
        "bffffffrffffffffb",
        "brffbbfffffbbffrb",
        "bfffbbfffffbbfffb",
        "bfppfwfwwwfwfppfb",
        "bfwwwwwpmpwwwwwfb",
        ".bwwwmmwmmwwwwwb.",
        "..bbwwwwwwwwwbb..",
        "....bbbbbbbbb....",
    ]
    colors = dict(b="#120f2c", f="#ffb562", w="#fff0bd", r="#d46545",
                  p="#fb898a", m="#993d49")
    result = [f'<g transform="translate({cx-34} {cy-28}) scale(4)" shape-rendering="crispEdges">']
    for key, color in colors.items():
        path = "".join(f"M{x} {y}h1v1h-1Z" for y, row in enumerate(pixels)
                       for x, pixel in enumerate(row) if pixel == key)
        result.append(f'<path fill="{color}" d="{path}"/>')
    return "".join(result) + "</g>"


def languages(repos):
    sizes = Counter()
    for repo in repos:
        sizes.update(repo["langs"])
    total = sum(sizes.values())
    if not total:
        raise ValueError("No language data returned")
    return [(lang, 100 * n / total) for lang, n in sizes.most_common() if n > 0]


def chart(repos, prs, merged, mobile=False):
    langs = languages(repos)
    stars = sum(repo["stars"] for repo in repos)
    alt = ", ".join(f"{lang} {value:.2f}%" for lang, value in langs)
    extra = max(0, len(langs) - 5) * 31
    height = 246 + extra
    center = 154 + extra // 2
    w, h = (490, height + 266) if mobile else (1000, height)
    svg = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
<title>Languages and GitHub stats for {USER}</title>
<desc>Code by bytes in original public repositories. {escape(alt)}. {len(repos)} repositories, {stars} stars, {prs} public pull requests, {merged} merged.</desc>
<defs><linearGradient id="sky" x2="95%" y2="100%"><stop stop-color="#211c44"/><stop offset="1" stop-color="#13132e"/></linearGradient></defs>''',
           panel(0, 0, "languages", PALETTE[0], height)]
    angle = -90
    circ = math.tau * 63
    gap = min(3.0, min(p for _, p in langs) * circ / 250) if len(langs) > 1 else 0
    spacing = min(44, (153 + extra) / len(langs))
    for i, (lang, pct) in enumerate(langs):
        color = PALETTE[i % len(PALETTE)]
        arc = circ * pct / 100 - gap
        svg.append(f'<circle cx="105" cy="{center}" r="63" stroke="{color}" stroke-width="15" fill="none" stroke-dasharray="{arc:.4f} {circ-arc:.4f}" transform="rotate({angle:.4f} 105 {center})"/>')
        angle += pct * 3.6
        y = round(center + spacing * (i - (len(langs) - 1) / 2))
        svg.append(f'<rect x="204" y="{y-6}" width="12" height="12" rx="3" fill="{color}"/>')
        label = lang if len(lang) <= 16 else lang[:15] + "…"
        svg.append(text(228, y + 7, label, min(20, 220 // len(label)), "#eae8ff", 500, font=SANS))
        svg.append(text(460, y + 7, "<0.01%" if pct < 0.01 else f"{pct:.2f}%", 21, color, 700, "end"))
    svg.extend([pixel_cat(105, center), '</g>'])
    offset = 0 if mobile else extra // 2
    svg.append(panel(0 if mobile else 510, height + 20 if mobile else 0,
                     "github stats", PALETTE[1], 246 if mobile else height))
    svg.append(f'<g transform="translate(0 {offset})">')
    icons = [
        "M5 19V5a2 2 0 0 1 2-2h12v14H7a2 2 0 0 0 0 4h12v-4M9 7h6",
        "M12 2l3 6.4 7 1-5.1 5 1.2 7-6.1-3.3-6.1 3.3 1.2-7-5.1-5 7-1z",
        PR_ICON,
        MERGED_ICON,
    ]
    svg.append('<path d="M239 86v136M28 153h434" stroke="#3c355a"/>')
    for i, (value, label) in enumerate([(len(repos), "repositories"), (stars, "stars"),
                                        (prs, "pull requests"), (merged, "merged")]):
        x = 33 + (i % 2) * 231
        y = 116 + (i // 2) * 75
        color = (PALETTE[0], PALETTE[1], PALETTE[3], PALETTE[2])[i]
        svg.append(f'<path transform="translate({x} {y-20}) scale(1.42)" stroke="{color}" d="{icons[i]}" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round" fill="none"/>')
        svg.append(text(x + 52, y - 1, value, 31, "#fff0d3", 700))
        svg.append(text(x + 52, y + 21, label, 19, "#cbc4e5", 500, font=SANS))
    return "\n".join(svg + ["</g>", "</g>", "</svg>\n"])


def project_image(owner, logo):
    # GitHub renders these badges as standalone SVGs, so embed the image.
    if logo:
        image = (ROOT / ".github" / "logos" / logo).read_bytes()
        mime = "image/png"
    else:
        # Use the repository owner's public avatar for new projects.
        try:
            with urlopen(f"https://avatars.githubusercontent.com/{owner}?s=64", timeout=5) as response:
                mime = response.headers.get_content_type()
                image = response.read(65537)
        except OSError:
            return None
        if mime not in {"image/png", "image/jpeg", "image/webp"} or not 0 < len(image) <= 65536:
            return None
    return f"data:{mime};base64," + base64.b64encode(image).decode("ascii")


def pr_badge(pr, slot):
    match = re.fullmatch(r"https://github\.com/([a-zA-Z0-9._-]+)/([a-zA-Z0-9._-]+)/pull/(\d+)",
                         pr["html_url"])
    if not match:
        raise ValueError("Unexpected public PR link")
    owner, project, number = match.groups()
    name, logo = PROJECTS.get(f"{owner}/{project}".lower(), (project, None))
    label = name if len(name) <= 13 else name[:12] + "…"
    state = "merged" if pr["pull_request"].get("merged_at") else pr["state"]
    if state == "open" and pr.get("draft"):
        state = "draft"
    color = {"open": "#79ebd3", "merged": "#c7a6ff", "closed": "#ff92a7", "draft": "#bcb7d4"}[state]
    image = project_image(owner, logo)
    if image:
        icon = f'<image x="11" y="12" width="26" height="26" xlink:href="{image}"/>'
    else:
        icon = f'<path transform="translate(12 13)" d="{PR_ICON}" fill="none" stroke="#211c44" stroke-width="2"/>'
    title = f"{owner}/{project} #{number} ({state})"
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="148" height="50" viewBox="0 0 148 50" role="img">
<title>{title}</title>
<rect x=".5" y=".5" width="147" height="49" fill="#1b193a" stroke="{color}" stroke-opacity=".6" rx="10"/>
<rect x="7" y="8" width="34" height="34" rx="8" fill="#f7f6ff"/>
{icon}
{text(48, 21, label, 13, "#fff0d3", 650, font=SANS)}
{text(48, 38, f"#{number} · {state}", 12 if len(number) <= 5 else 11, color, 600, font=SANS)}
</svg>
'''
    file = f"pr-{slot}.svg"
    link = (f'  <a href="{match[0]}" title="{title}">'
            f'<img src="./assets/{file}" alt="{title}"></a>')
    return file, svg, link


def update(root, data):
    repos, total, merged, recent = data
    readme = (root / "README.md").read_text(encoding="utf-8")
    if readme.count(START) != 1 or readme.count(END) != 1 or readme.index(END) < readme.index(START):
        raise ValueError("Missing or misplaced markers in README.md")

    files = {"assets/stats.svg": chart(repos, total, merged),
             "assets/stats-mobile.svg": chart(repos, total, merged, mobile=True)}
    links = []
    for slot, pr in enumerate(recent, 1):
        file, svg, link = pr_badge(pr, slot)
        files["assets/" + file] = svg
        links.append(link)

    block = "\n".join(['<p align="center">', *links, "</p>"]) if links else ""
    before = readme.split(START)[0]
    after = readme.split(END)[1]
    files["README.md"] = before + START + "\n" + block + "\n" + END + after
    (root / "assets").mkdir(exist_ok=True)
    for name, content in files.items():
        path = root / name
        if not path.exists() or path.read_text(encoding="utf-8") != content:
            path.write_bytes(content.encode("utf-8"))
    for slot in range(len(links) + 1, PR_LIMIT + 1):
        (root / "assets" / f"pr-{slot}.svg").unlink(missing_ok=True)


if __name__ == "__main__":
    update(ROOT, fetch())
