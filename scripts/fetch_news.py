import html
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import feedparser

README_PATH = Path("README.md")
SVG_DIR = Path("assets/cyber-pills")
START_MARKER = "<!-- CYBER-NEWS:START -->"
END_MARKER = "<!-- CYBER-NEWS:END -->"
MAX_ITEMS = 15

# Solid AI / Neural SOC palette (label_bg, headline_bg, accent_text)
SOURCE_STYLES = {
    "BleepingComputer":     ("#4C1D95", "#1E1B4B", "#DDD6FE"),
    "ZATAZ":                ("#0E7490", "#0F172A", "#CFFAFE"),
    "SecurityWeek":         ("#1D4ED8", "#111827", "#DBEAFE"),
    "The Hacker News":      ("#6D28D9", "#13112C", "#EDE9FE"),
    "Schneier on Security": ("#0369A1", "#0B132B", "#E0F2FE"),
    "Dark Reading":         ("#4338CA", "#17153B", "#E0E7FF"),
    "Microsoft Security":   ("#0284C7", "#091526", "#E0F2FE"),
    "MSRC":                 ("#5B21B6", "#1E1B4B", "#EDE9FE"),
}
DEFAULT_STYLE = ("#312E81", "#0F172A", "#E0E7FF")

FEEDS = [
    ("BleepingComputer", "https://www.bleepingcomputer.com/feed/", 2),
    ("ZATAZ", "https://www.zataz.com/feed/", 2),
    ("SecurityWeek", "https://www.securityweek.com/feed/", 2),
    ("The Hacker News", "https://feeds.feedburner.com/TheHackersNews", 2),
    ("Schneier on Security", "https://www.schneier.com/feed/atom/", 1),
    ("Dark Reading", "https://www.darkreading.com/rss.xml", 2),
    ("Microsoft Security", "https://www.microsoft.com/en-us/security/blog/feed/", 2),
    ("MSRC", "https://api.msrc.microsoft.com/update-guide/rss", 2),
]


def truncate(text: str, max_len: int = 86) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= max_len else text[: max_len - 1].rstrip() + "…"


def render_pill_svg(source: str, title: str, label_bg: str, body_bg: str, label_fg: str) -> str:
    safe_source = html.escape(source)
    safe_title = html.escape(truncate(title))

    # Estimate widths using average glyph metrics so pills never clip
    label_w = max(125, int(len(source) * 7.6) + 28)
    body_w = max(480, int(len(truncate(title)) * 7.1) + 32)
    total_w = label_w + body_w
    height = 30

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{height}" viewBox="0 0 {total_w} {height}" role="img" aria-label="{safe_source}: {safe_title}">
  <rect x="0" y="0" width="{total_w}" height="{height}" rx="6" fill="{body_bg}"/>
  <rect x="0" y="0" width="{label_w}" height="{height}" rx="6" fill="{label_bg}"/>
  <rect x="{label_w - 6}" y="0" width="6" height="{height}" fill="{label_bg}"/>
  <text x="{label_w / 2:.1f}" y="19.5" fill="{label_fg}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="11.5" font-weight="700" text-anchor="middle">{safe_source}</text>
  <text x="{label_w + 14}" y="19.5" fill="#F8FAFC" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="12" font-weight="500">{safe_title}</text>
</svg>'''


def fetch_items() -> list[tuple[str, str, str]]:
    items: list[tuple[str, str, str]] = []
    for source, url, limit in FEEDS:
        parsed = feedparser.parse(url)
        for entry in parsed.entries[:limit]:
            title = entry.get("title", "").strip()
            link = entry.get("link", "").strip()
            if title and link:
                items.append((source, title, link))
        if len(items) >= MAX_ITEMS:
            break
    return items[:MAX_ITEMS]


def main() -> None:
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    # Remove stale SVGs from prior runs
    for old_svg in SVG_DIR.glob("pill-*.svg"):
        old_svg.unlink()

    items = fetch_items()
    if not items:
        raise RuntimeError("No cybersecurity feed items fetched; aborting README update.")

    rows = [
        "![Live Cybersecurity Threat Feed](./cyber-ticker.svg)",
        "",
        "| Source | Live Headline |",
        "| :--- | :--- |",
    ]

    for idx, (source, title, link) in enumerate(items, start=1):
        label_bg, body_bg, label_fg = SOURCE_STYLES.get(source, DEFAULT_STYLE)
        svg_path = SVG_DIR / f"pill-{idx:02d}.svg"
        svg_path.write_text(
            render_pill_svg(source, title, label_bg, body_bg, label_fg),
            encoding="utf-8",
        )
        alt_text = title.replace("[", "").replace("]", "")
        rows.append(f"| **{source}** | [![{alt_text}](./{svg_path.as_posix()})]({link}) |")

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rows.append("")
    rows.append(f"<sub>Auto-updated every 3 hours via GitHub Actions • Last sync: {now_utc}</sub>")

    new_section = "\n".join(rows)
    readme_text = README_PATH.read_text(encoding="utf-8")

    pattern = re.compile(
        rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}",
        re.DOTALL,
    )
    if not pattern.search(readme_text):
        raise ValueError(f"Could not find {START_MARKER} ... {END_MARKER} in {README_PATH}")

    updated = pattern.sub(f"{START_MARKER}\n{new_section}\n{END_MARKER}", readme_text)
    README_PATH.write_text(updated, encoding="utf-8")
    print(f"Updated {len(items)} AI-themed SVG pills in {README_PATH}")


if __name__ == "__main__":
    main()
