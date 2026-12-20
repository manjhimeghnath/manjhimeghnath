from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET


@dataclass(frozen=True)
class NewsItem:
    source: str
    title: str
    url: str


ITEMS: list[NewsItem] = [
    NewsItem("BleepingComputer", "Fake fixes in OpenAI Codex, Claude Code GitHub Issues push malware", "https://www.bleepingcomputer.com/news/security/fake-fixes-in-openai-codex-claude-code-github-issues-push-malware/"),
    NewsItem("BleepingComputer", "Konami breach impacts up to 2.24 million accounts dating back to 2003", "https://www.bleepingcomputer.com/news/security/konami-breach-impacts-up-to-224-million-accounts-dating-back-to-2003/"),
    NewsItem("ZATAZ", "Leocare piraté : les données d'assurés dérobées", "https://www.zataz.com/leocare-pirate-les-donnees-dassures-derobees/"),
    NewsItem("ZATAZ", "Jacquie et Michel : deux fuites affichées", "https://www.zataz.com/jacquie-et-michel-deux-fuites-affichees/"),
    NewsItem("SecurityWeek", "Fresh Acronis cPanel Backup Plugin Flaws Exploited in Attacks", "https://www.securityweek.com/fresh-acronis-cpanel-backup-plugin-flaws-exploited-in-attacks/"),
    NewsItem("SecurityWeek", "Russian Jailed in US for Role in ICS Hacking Spree", "https://www.securityweek.com/russian-jailed-in-us-for-role-in-ics-hacking-spree/"),
    NewsItem("The Hacker News", "Google Finds New Way to Trigger Critical Linux Kernel Flaw Without Multipath TCP", "https://thehackernews.com/2026/12/google-finds-new-way-to-trigger.html"),
    NewsItem("The Hacker News", "Five Fake Meta Muse Apps on Apple's App Store Hijack Facebook Accounts Despite 2FA", "https://thehackernews.com/2026/12/five-fake-meta-muse-apps-on-apples-app.html"),
    NewsItem("Schneier on Security", "Friday Squid Blogging: Two Hours of Squid", "https://www.schneier.com/blog/archives/2026/12/friday-squid-blogging-two-hours-of-squid.html"),
    NewsItem("Dark Reading", "Hackers Hit 2 Polish Energy Companies, Cause Disruption", "https://www.darkreading.com/cyberattacks-data-breaches/hackers-hit-2-polish-energy-companies-disruption"),
    NewsItem("Dark Reading", "Max-Severity Cisco, Barracuda Edge Device Flaws Under Attack", "https://www.darkreading.com/perimeter/max-severity-cisco-barracuda-edge-device-flaws-under-attack"),
    NewsItem("Microsoft Security", "Accelerating the transition to stronger cryptography", "https://www.microsoft.com/en-us/security/blog/2026/12/18/accelerating-the-transition-to-stronger-cryptography/"),
    NewsItem("Microsoft Security", "MDASH helps teams strengthen cryptography in source code", "https://www.microsoft.com/en-us/security/blog/2026/12/18/mdash-helps-teams-strengthen-cryptography-in-source-code/"),
    NewsItem("MSRC", "Chromium CVE-2026-153200: Use after free in Ruby in Google Chrome", "https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-153200"),
    NewsItem("MSRC", "Chromium CVE-2026-153201: Incorrect authorization in Core in Google Chrome", "https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-153201"),
]

SOURCE_ACCENTS: dict[str, str] = {
    "BleepingComputer": "#38bdf8",
    "ZATAZ": "#f97316",
    "SecurityWeek": "#a855f7",
    "The Hacker News": "#22c55e",
    "Schneier on Security": "#eab308",
    "Dark Reading": "#ef4444",
    "Microsoft Security": "#60a5fa",
    "MSRC": "#14b8a6",
}


def build_pill_svg(item: NewsItem, max_chars: int = 92) -> str:
    label = item.title if len(item.title) <= max_chars else item.title[: max_chars - 1].rstrip() + "…"
    width = max(320, min(920, 32 + len(label) * 7))
    accent = SOURCE_ACCENTS.get(item.source, "#38bdf8")
    safe_label = escape(label, {'"': "&quot;", "'": "&apos;"})
    safe_aria = escape(f"{item.source}: {item.title}", {'"': "&quot;", "'": "&apos;"})

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="28" '
        f'viewBox="0 0 {width} 28" role="img" aria-label="{safe_aria}">\n'
        f'  <rect x="0" y="0" width="{width}" height="28" rx="14" fill="#0f172a" stroke="{accent}" stroke-width="1.2"/>\n'
        f'  <circle cx="16" cy="14" r="4" fill="{accent}"/>\n'
        f'  <text x="28" y="18.5" fill="#f8fafc" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="12" font-weight="600">{safe_label}</text>\n'
        f"</svg>\n"
    )


def write_and_validate_pills(pills_dir: Path, items: list[NewsItem]) -> None:
    pills_dir.mkdir(parents=True, exist_ok=True)
    for idx, item in enumerate(items, start=1):
        svg_path = pills_dir / f"pill-{idx:02d}.svg"
        svg_content = build_pill_svg(item)
        svg_path.write_text(svg_content, encoding="utf-8")
        # Validate XML before allowing README update
        ET.fromstring(svg_content)
        if svg_path.stat().st_size == 0:
            raise RuntimeError(f"Generated empty SVG: {svg_path}")


def render_block(items: list[NewsItem], version: str, sync_utc: str) -> str:
    rows = [
        "<!-- CYBER-NEWS:START -->",
        f"![Live Cybersecurity Threat Feed](./cyber-ticker.svg?v={version})",
        "",
        "| Source | Live Headline |",
        "| :--- | :--- |",
    ]
    for idx, item in enumerate(items, start=1):
        pill_rel = f"./assets/cyber-pills/pill-{idx:02d}.svg?v={version}"
        safe_alt = escape(item.title, {'"': "&quot;"})
        cell = (
            f'<a href="{item.url}">'
            f'<img src="{pill_rel}" alt="{safe_alt}" height="28" />'
            f"</a>"
        )
        rows.append(f"| **{item.source}** | {cell} |")

    rows.extend([
        "",
        f"<sub>Auto-updated every 3 hours via GitHub Actions • Last sync: {sync_utc}</sub>",
        "<!-- CYBER-NEWS:END -->",
    ])
    return "\n".join(rows)


def update_readme(readme_path: Path, new_block: str) -> None:
    content = readme_path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"<!-- CYBER-NEWS:START -->.*?<!-- CYBER-NEWS:END -->",
        flags=re.DOTALL,
    )
    if not pattern.search(content):
        raise ValueError("Markers <!-- CYBER-NEWS:START --> and <!-- CYBER-NEWS:END --> not found.")
    updated = pattern.sub(new_block, content, count=1)
    readme_path.write_text(updated, encoding="utf-8")


def main() -> None:
    repo_root = Path(".")
    now_utc = datetime.now(timezone.utc)
    version = os.getenv("GITHUB_RUN_ID") or now_utc.strftime("%Y%m%d%H%M")
    sync_utc = now_utc.strftime("%Y-%m-%d %H:%M UTC")

    write_and_validate_pills(repo_root / "assets" / "cyber-pills", ITEMS)
    block = render_block(ITEMS, version=version, sync_utc=sync_utc)
    update_readme(repo_root / "README.md", block)
    print(f"Updated {len(ITEMS)} SVG pills and README.md (v={version})")


if __name__ == "__main__":
    main()
