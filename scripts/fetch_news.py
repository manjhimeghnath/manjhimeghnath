import argparse
import html
import re
from datetime import datetime, timezone
from pathlib import Path

import feedparser

START_MARKER = "<!-- CYBER-NEWS:START -->"
END_MARKER = "<!-- CYBER-NEWS:END -->"
MAX_ITEMS = 15

# Solid AI / Neural SOC palette: (label_bg, body_bg, label_fg)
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


def clean_alt(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", html.unescape(text)).strip()
    return re.sub(r"[\[\]!|]", "", cleaned).strip()


def truncate(text: str, max_len: int = 86) -> str:
    cleaned = clean_alt(text)
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1].rstrip() + "…"


def render_pill_svg(source: str, title: str, label_bg: str, body_bg: str, label_fg: str) -> str:
    safe_source = html.escape(source)
    short_title = truncate(title)
    safe_title = html.escape(short_title)

    label_w = max(125, int(len(source) * 7.6) + 28)
    body_w = max(480, int(len(short_title) * 7.1) + 32)
    total_w = label_w + body_w
    height = 30

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{height}" '
        f'viewBox="0 0 {total_w} {height}" role="img" aria-label="{safe_source}: {safe_title}">\n'
        f'  <rect x="0" y="0" width="{total_w}" height="{height}" rx="6" fill="{body_bg}"/>\n'
        f'  <rect x="0" y="0" width="{label_w}" height="{height}" rx="6" fill="{label_bg}"/>\n'
        f'  <rect x="{label_w - 6}" y="0" width="6" height="{height}" fill="{label_bg}"/>\n'
        f'  <text x="{label_w / 2:.1f}" y="19.5" fill="{label_fg}" '
        f'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" '
        f'font-size="11.5" font-weight="700" text-anchor="middle">{safe_source}</text>\n'
        f'  <text x="{label_w + 14}" y="19.5" fill="#F8FAFC" '
        f'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" '
        f'font-size="12" font-weight="500">{safe_title}</text>\n'
        f"</svg>"
    )


def extract_existing_items(markdown_text: str) -> list[tuple[str, str, str]]:
    block_match = re.search(
        rf"{re.escape(START_MARKER)}(.*?){re.escape(END_MARKER)}",
        markdown_text,
        flags=re.DOTALL,
    )
    if not block_match:
        raise ValueError(f"Markers {START_MARKER} ... {END_MARKER} not found.")

    items: list[tuple[str, str, str]] = []
    for line in block_match.group(1).splitlines():
        line = line.strip()
        # Match linked SVG pills: | **Source** | [![alt](./path.svg)](https://...) |
        pill_match = re.match(
            r"^\|\s*\*\*(.+?)\*\*\s*\|\s*\[!\[(.+?)\]\([^)]+\)\]\((https?://[^)\s]+)\)\s*\|$",
            line,
        )
        if pill_match:
            source, alt, link = pill_match.groups()
            items.append((source.strip(), clean_alt(alt), link.strip()))
            continue

        # Match plain links: | **Source** | [Title](https://...) |
        link_match = re.match(
            r"^\|\s*\*\*(.+?)\*\*\s*\|\s*\[(.+?)\]\((https?://[^)\s]+)\)\s*\|$",
            line,
        )
        if link_match:
            source, title, link = link_match.groups()
            items.append((source.strip(), clean_alt(title), link.strip()))

    if not items:
        raise RuntimeError("No existing Markdown table rows found inside CYBER-NEWS markers.")
    return items[:MAX_ITEMS]


def fetch_rss_items(fallback_items: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    items: list[tuple[str, str, str]] = []
    seen_urls: set[str] = set()

    for source, url, limit in FEEDS:
        try:
            parsed = feedparser.parse(url)
            added = 0
            for entry in parsed.entries:
                title = str(entry.get("title", "")).strip()
                link = str(entry.get("link", "")).strip()
                if title and link and link not in seen_urls:
                    items.append((source, clean_alt(title), link))
                    seen_urls.add(link)
                    added += 1
                    if added >= limit or len(items) >= MAX_ITEMS:
                        break
        except Exception:
            continue
        if len(items) >= MAX_ITEMS:
            break

    # Top up from existing items if RSS feeds are rate-limited or blocked
    for item in fallback_items:
        if len(items) >= MAX_ITEMS:
            break
        if item[2] not in seen_urls:
            items.append(item)
            seen_urls.add(item[2])

    return items[:MAX_ITEMS]


def build_section(
    items: list[tuple[str, str, str]],
    svg_dir: Path,
    banner_path: Path,
    source_note: str,
) -> str:
    svg_dir.mkdir(parents=True, exist_ok=True)
    for old_svg in svg_dir.glob("pill-*.svg"):
        old_svg.unlink()

    banner_ref = "./cyber-ticker.svg" if banner_path.exists() else f"./{svg_dir.as_posix()}/pill-01.svg"
    lines = [
        f"![Live Cybersecurity Threat Feed]({banner_ref})",
        "",
        "| Source | Live Headline |",
        "| :--- | :--- |",
    ]

    for idx, (source, title, link) in enumerate(items, start=1):
        label_bg, body_bg, label_fg = SOURCE_STYLES.get(source, DEFAULT_STYLE)
        svg_path = svg_dir / f"pill-{idx:02d}.svg"
        svg_path.write_text(
            render_pill_svg(source, title, label_bg, body_bg, label_fg),
            encoding="utf-8",
        )
        safe_alt = clean_alt(title)
        rel_svg = f"./{svg_path.as_posix()}"
        lines.append(f"| **{source}** | [![{safe_alt}]({rel_svg})]({link}) |")

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines.extend(
        [
            "",
            f"<sub>Auto-updated every 3 hours via GitHub Actions • {source_note} • Last sync: {now_utc}</sub>",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Update CYBER-NEWS section with AI-themed SVG pills.")
    parser.add_argument("--file", default="README.md", help="Target Markdown file path.")
    parser.add_argument("--svg-dir", default="assets/cyber-pills", help="Output directory for SVG pills.")
    parser.add_argument("--banner", default="cyber-ticker.svg", help="Optional top ticker SVG path.")
    parser.add_argument(
        "--from-existing",
        action="store_true",
        help="Decorate existing URLs already inside the Markdown block instead of fetching RSS.",
    )
    args = parser.parse_args()

    md_path = Path(args.file)
    svg_dir = Path(args.svg_dir)
    banner_path = Path(args.banner)
    original_text = md_path.read_text(encoding="utf-8")

    existing_items: list[tuple[str, str, str]] = []
    try:
        existing_items = extract_existing_items(original_text)
    except Exception:
        existing_items = []

    if args.from_existing:
        if not existing_items:
            raise RuntimeError("No existing rows found to migrate.")
        items = existing_items
        source_note = "Migrated from existing feeds"
    else:
        items = fetch_rss_items(existing_items)
        source_note = "RSS sync"

    if not items:
        raise RuntimeError("No cybersecurity feed items available; aborting README update.")

    new_section = build_section(items, svg_dir, banner_path, source_note)
    pattern = re.compile(
        rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}",
        flags=re.DOTALL,
    )
    if not pattern.search(original_text):
        raise ValueError(f"Could not find {START_MARKER} ... {END_MARKER} in {md_path}")

    updated_text = pattern.sub(f"{START_MARKER}\n{new_section}\n{END_MARKER}", original_text)
    md_path.write_text(updated_text, encoding="utf-8")
    print(f"Updated {len(items)} pills in {md_path} ({source_note}).")


if __name__ == "__main__":
    main()
