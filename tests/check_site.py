"""Check the static GitHub Pages site. Run python tests/check_site.py."""
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1] / "docs"


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.h1 = 0
        self.path = path
        self.html = path.read_text(encoding="utf8")
        self.feed(self.html)
        self.close()
        assert self.h1 == 1, path
        if path.name != "404.html":
            schema = re.findall(r'<script type="application/ld\+json">(.+?)</script>', self.html, re.S)
            assert len(schema) == 1 and json.loads(schema[0])["url"].startswith("https://" + domain)
        assert not re.search(r"final.year (IT )?student|expected completion|seeking internships", self.html, re.I)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            assert a["id"] not in self.ids, (self.path, a["id"])
            self.ids.add(a["id"])
        self.h1 += tag == "h1"
        if tag == "img":
            assert {"alt", "width", "height"} <= a.keys(), a
        if a.get("target") == "_blank":
            assert "noreferrer" in a["rel"] or "noopener" in a["rel"], a
        for key in ("src", "href"):
            if key in a:
                self.links.append(a[key])
        if "srcset" in a:
            self.links.extend(x.strip().split()[0] for x in a["srcset"].split(","))
        if a.get("property") == "og:image":
            self.links.append(urlsplit(a["content"]).path)
        for key in ("aria-controls", "aria-labelledby"):
            self.links.extend("#" + label for label in a.get(key, "").split())


domain = (ROOT / "CNAME").read_text().strip()
pages = {path: Page(path) for path in ROOT.glob("*.html")}
checks = 0
for path, page in pages.items():
    for link in page.links:
        url = urlsplit(link)
        if url.scheme in ("https", "mailto"):
            continue
        assert not url.scheme and not url.netloc, link
        target = ROOT / url.path.lstrip("/") if url.path else path
        if target == ROOT:
            target = ROOT / "index.html"
        assert target.is_file(), (path, link)
        if url.fragment:
            if target in pages:
                assert url.fragment in pages[target].ids, (path, link)
            else:
                assert target.suffix == ".svg" and f'id="{url.fragment}"' in target.read_text(encoding="utf8"), link
        checks += 1
home = pages[ROOT / "index.html"].html
icons = set()
for page in pages.values():
    icon = re.search(r'<link rel="icon" href="([^"]+)"', page.html)[1].lstrip("/")
    icons.add(icon)
    if 'class="brandmark"' in page.html:
        assert f'<img src="{icon}"' in page.html.split('class="brandmark"')[1].split('</a>')[0]
assert len(icons) == 1
assert 'href="#engagement"' in home and 'Project Manager — RAMIFY OS' in home
assert not re.search(r'Professional experience|Bennett.s Petroleum|McDonald.s|Gadget and Gear|retail and hospitality', home, re.I)
assert home.count('class="project-card ') == 5
hero = home.split('id="home"')[1].split('</section>')[0]
about = home.split('id="about"')[1].split('</section>')[0]
awards = home.split('<section class="section shell" id="awards"')[1].split('</section>')[0]
assert 'award' not in hero.lower() and 'winner' not in hero.lower()
assert 'href="#awards"' in about and 'Roll of Excellence' in about
assert awards.count('WINNER · 2026') == 2 and 'KIT300 ICT Project' in awards
assert 'FINALIST · 2026' in awards and awards.count('<li>') == 3
assert "Roll of Excellence 2026" in awards and "8 December 2026" in awards
assert 'Sciences-and-Engineering-December-2026.pdf#page=2' in awards
assert 'CompTIA A+' in home and 'In progress' in home
assert pages[ROOT / "case-studies.html"].html.count('class="case-study ') == 5
assert (ROOT / "Billal_Hossain_Shishir_CV.pdf").read_bytes().startswith(b"%PDF-")
assert {loc.text for loc in ET.parse(ROOT / "sitemap.xml").iterfind(".//{*}loc")} == {
    "https://" + domain + "/", "https://" + domain + "/case-studies.html"}
print(f"{len(pages)} pages and {checks} local references passed, including fragments, ARIA and assets.")
