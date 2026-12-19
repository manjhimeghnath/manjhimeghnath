import html
import re
from datetime import datetime, timezone
import feedparser

# Replace or add your exact 15 RSS feed URLs here
FEEDS = [
    ("The Hacker News", "https://feeds.feedburner.com/TheHackersNews"),
    ("BleepingComputer", "https://www.bleepingcomputer.com/feed/"),
    ("Krebs on Security", "https://krebsonsecurity.com/feed/"),
    ("CISA Advisories", "https://www.cisa.gov/cybersecurity-advisories/all.xml"),
    ("MSRC", "https://api.msrc.microsoft.com/update-guide/rss"),
    ("Microsoft Security", "https://www.microsoft.com/en-us/security/blog/feed/"),
    ("NIST NVD", "https://nvd.nist.gov/feeds/xml/cve/misc/nvd-rss.xml"),
    ("CERT-FR", "https://www.cert.ssi.gouv.fr/feed/"),
    ("ENISA", "https://www.enisa.europa.eu/news/enisa-news/RSS"),
    ("ZATAZ", "https://www.zataz.com/feed/"),
    ("LeMagIT Secu", "https://www.lemagit.fr/rss/Securite.xml"),
    ("SANS ISC", "https://isc.sans.edu/rssfeed.xml"),
    ("Schneier on Security", "https://www.schneier.com/feed/atom/"),
    ("Dark Reading", "https://www.darkreading.com/rss.xml"),
    ("SecurityWeek", "https://feeds.feedburner.com/securityweek"),
]

MAX_HEADLINES = 15
SVG_PATH = "cyber-ticker.svg"
README_PATH = "README.md"


def clean_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def fetch_latest():
    items = []
    for source, url in FEEDS:
        try:
            parsed = feedparser.parse(url)
            for entry in parsed.entries[:2]:  # take top 2 per source
                title = clean_text(entry.get("title", ""))
                link = entry.get("link", "")
                if not title or not link:
                    continue
                pub = entry.get("published_parsed") or entry.get("updated_parsed")
                ts = datetime(*pub[:6], tzinfo=timezone.utc).timestamp() if pub else 0
                items.append({"source": source, "title": title, "link": link, "ts": ts})
        except Exception as e:
            print(f"Skipping {source}: {e}")

    # Sort newest first and keep top MAX_HEADLINES
    items.sort(key=lambda x: x["ts"], reverse=True)
    return items[:MAX_HEADLINES]


def generate_svg(items):
    count = len(items)
    if count == 0:
        return
    duration_per_item = 4  # seconds per headline
    total_duration = count * duration_per_item

    text_blocks = []
    for i, item in enumerate(items):
        delay = i * duration_per_item
        short_title = item["title"]
        if len(short_title) > 85:
            short_title = short_title[:82] + "..."
        safe_source = html.escape(item["source"].upper())
        safe_title = html.escape(short_title)

        text_blocks.append(f"""
        <g class="slide" style="animation-delay: {delay}s;">
          <text x="155" y="42" fill="#38bdf8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" font-weight="700">[{safe_source}]</text>
          <text x="155" y="64" fill="#f8fafc" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, Helvetica, Arial, sans-serif" font-size="14" font-weight="600">{safe_title}</text>
        </g>""")

    pct_in = round((0.4 / total_duration) * 100, 2)
    pct_hold = round(((duration_per_item - 0.5) / total_duration) * 100, 2)
    pct_out = round((duration_per_item / total_duration) * 100, 2)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="86" viewBox="0 0 840 86">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0f172a"/>
      <stop offset="100%" stop-color="#1e293b"/>
    </linearGradient>
    <style>
      .pulse {{
        animation: pulse 1.5s infinite;
      }}
      @keyframes pulse {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.25; }}
      }}
      .slide {{
        opacity: 0;
        animation: cycle {total_duration}s infinite;
      }}
      @keyframes cycle {{
        0% {{ opacity: 0; transform: translateY(8px); }}
        {pct_in}% {{ opacity: 1; transform: translateY(0); }}
        {pct_hold}% {{ opacity: 1; transform: translateY(0); }}
        {pct_out}% {{ opacity: 0; transform: translateY(-8px); }}
        100% {{ opacity: 0; }}
      }}
    </style>
  </defs>

  <rect width="840" height="86" rx="10" fill="url(#bg)" stroke="#334155" stroke-width="1.5"/>
  
  <!-- Left Badge -->
  <rect x="14" y="18" width="122" height="50" rx="6" fill="#0b1120" stroke="#ef4444" stroke-width="1"/>
  <circle cx="30" cy="43" r="5" fill="#ef4444" class="pulse"/>
  <text x="42" y="39" fill="#ef4444" font-family="ui-monospace, monospace" font-size="11" font-weight="800">LIVE INTEL</text>
  <text x="42" y="54" fill="#94a3b8" font-family="ui-monospace, monospace" font-size="9">15 FEEDS SYNC</text>

  <!-- Rotating Headlines -->
  {''.join(text_blocks)}
</svg>"""

    with open(SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg)


def update_readme(items):
    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"<!-- CYBER-NEWS:START -->",
        f"![Live Cybersecurity Threat Feed](./{SVG_PATH})",
        "",
        "| Source | Headline |",
        "| :--- | :--- |",
    ]
    for item in items:
        safe_title = item["title"].replace("|", "\\|")
        lines.append(f"| **{item['source']}** | [{safe_title}]({item['link']}) |")

    lines.append(f"\n<sub>Auto-updated every 3 hours via GitHub Actions • Last sync: {now_utc}</sub>")
    lines.append("<!-- CYBER-NEWS:END -->")

    block = "\n".join(lines)
    pattern = r"<!-- CYBER-NEWS:START -->.*?<!-- CYBER-NEWS:END -->"
    if re.search(pattern, content, flags=re.DOTALL):
        new_content = re.sub(pattern, block, content, flags=re.DOTALL)
    else:
        new_content = content + "\n\n" + block + "\n"

    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(new_content)


if __name__ == "__main__":
    latest = fetch_latest()
    generate_svg(latest)
    update_readme(latest)
