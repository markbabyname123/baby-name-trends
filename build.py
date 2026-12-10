import json
#!/usr/bin/env python3
"""Baby name site generator. Source: U.S. Social Security Administration (public domain).
Usage: python build.py   (downloads names.zip if missing, writes ./dist)"""
import csv, io, os, re, shutil, sys, zipfile, urllib.request
from collections import defaultdict
from html import escape
from pathlib import Path

SITE_NAME = os.getenv("SITE_NAME", "Name Trends")
SITE_URL = os.getenv("SITE_URL", "https://example.com").rstrip("/")
MIN_TOTAL = int(os.getenv("MIN_TOTAL", "1000"))   # min births since 1880 to get a page
ADSENSE = os.getenv("ADSENSE_CLIENT", "")          # e.g. ca-pub-1234567890
DATA = Path(os.getenv("NAMES_ZIP", "names.zip"))
BUNDLED = Path(os.getenv("BUNDLED_NAMES_ZIP", "data/names.zip"))  # official SSA names.zip committed to this repo
SSA_URL = "https://www.ssa.gov/oact/babynames/names.zip"
OUT = Path("dist")
SEX = {"F": "girls", "M": "boys"}

def latest_year(path):
    """Return the newest yobYYYY year inside a valid zip, or None."""
    try:
        with zipfile.ZipFile(path) as z:
            ys = [int(m.group(1)) for n in z.namelist()
                  if (m := re.match(r"yob(\d{4})\.txt$", os.path.basename(n)))]
        return max(ys) if ys else None
    except Exception:
        return None

def load_data_file():
    """Pick the dataset: try SSA live first; if SSA blocks scripted requests (HTTP 403) or fails,
    use the committed official SSA copy in data/names.zip. Whichever covers the newest year wins,
    so a future SSA release is used automatically and the site never drops back to older data."""
    candidates = []  # (latest_year, priority, path)
    live = Path("names.live.zip")
    print("Downloading", SSA_URL)
    try:
        req = urllib.request.Request(SSA_URL, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept": "application/zip,application/octet-stream,*/*"})
        live.write_bytes(urllib.request.urlopen(req, timeout=120).read())
        y = latest_year(live)
        if y is None:
            raise ValueError("response was not a valid SSA names zip")
        candidates.append((y, 1, live))
        print(f"SSA download ok, data through {y}")
    except Exception as e:
        print("SSA download failed:", e)
    if os.getenv("NAMES_ZIP") and DATA.exists() and (y := latest_year(DATA)):
        candidates.append((y, 2, DATA))  # explicit override via NAMES_ZIP env
    if BUNDLED.exists() and (y := latest_year(BUNDLED)):
        candidates.append((y, 0, BUNDLED))
    if not candidates:
        sys.exit("No usable SSA names dataset (live download failed and data/names.zip missing)")
    y, _, chosen = max(candidates, key=lambda c: (c[0], c[1]))
    print(f"Using {chosen} (data through {y})")
    return chosen

def load():
    counts = defaultdict(dict)  # (name, sex) -> {year: births}
    with zipfile.ZipFile(load_data_file()) as z:
        for fn in z.namelist():
            m = re.match(r"yob(\d{4})\.txt$", os.path.basename(fn))
            if not m:
                continue
            year = int(m.group(1))
            for name, sex, c in csv.reader(io.TextIOWrapper(z.open(fn), "utf-8")):
                counts[(name, sex)][year] = int(c)
    return counts

def ranks(counts):
    by = defaultdict(list)
    for (name, sex), ys in counts.items():
        for y, c in ys.items():
            by[(y, sex)].append((-c, name))
    rk = defaultdict(dict)  # (name, sex) -> {year: rank}
    top = {}
    for (y, sex), lst in by.items():
        lst.sort()
        top[(y, sex)] = [(n, -c) for c, n in lst[:100]]
        for i, (c, n) in enumerate(lst, 1):
            rk[(n, sex)][y] = i
    return rk, top

CSS = """
:root{--bg:#f6f8fa;--ink:#14213d;--mute:#5b6678;--line:#dde3ea;--f:#c2255c;--m:#1971c2;--card:#fff}
@media(prefers-color-scheme:dark){:root{--bg:#10151f;--ink:#e8edf5;--mute:#98a3b5;--line:#263041;--f:#f06595;--m:#4dabf7;--card:#171e2b}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
a{color:var(--m)}main,header .in,footer .in{max-width:880px;margin:0 auto;padding:0 18px}
header{border-bottom:1px solid var(--line);background:var(--card)}header .in{display:flex;gap:18px;align-items:baseline;padding-top:14px;padding-bottom:14px;flex-wrap:wrap}
header a.logo{font:700 1.25rem Georgia,serif;color:var(--ink);text-decoration:none}header nav a{margin-right:14px;color:var(--mute);text-decoration:none}
h1{font:700 2.3rem/1.15 Georgia,serif;margin:28px 0 8px}h2{font:700 1.4rem Georgia,serif;margin:34px 0 10px}
.lede{color:var(--mute);margin:0 0 18px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:4px 16px;padding:0;list-style:none}
.stats{display:flex;gap:28px;flex-wrap:wrap;margin:14px 0}.stats div b{display:block;font:700 1.7rem Georgia,serif}.stats span{color:var(--mute);font-size:.9rem}
.f b,.f h2{color:var(--f)}.m b,.m h2{color:var(--m)}svg{width:100%;height:auto;display:block}
.line-f{stroke:var(--f)}.line-m{stroke:var(--m)}.axis{fill:var(--mute);font-size:11px}
table{border-collapse:collapse;width:100%}td,th{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left}
.two{display:grid;grid-template-columns:1fr 1fr;gap:28px}@media(max-width:640px){.two{grid-template-columns:1fr}h1{font-size:1.8rem}}
.az a{display:inline-block;padding:2px 8px;margin:2px;border:1px solid var(--line);border-radius:4px;text-decoration:none}
footer{margin-top:50px;border-top:1px solid var(--line);color:var(--mute);font-size:.88rem;padding:18px 0}
"""

def slug(n): return re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")

def page(path, title, desc, body, urls):
    ads = (f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={escape(ADSENSE)}" crossorigin="anonymous"></script>' if ADSENSE else "")
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><meta name="description" content="{escape(desc)}"><link rel="canonical" href="{SITE_URL}{path}">
<link rel="stylesheet" href="/style.css">{ads}</head><body>
<header><div class="in"><a class="logo" href="/">{escape(SITE_NAME)}</a><nav><a href="/top/">Top names by year</a><a href="/names/a/">A–Z</a></nav></div></header>
<main>{body}</main><footer><div class="in">Data: U.S. Social Security Administration, public domain. Counts include only names given to 5 or more babies of one sex in a year. Not affiliated with the SSA.</div></footer></body></html>"""
    d = OUT / path.strip("/")
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(html, encoding="utf-8")
    urls.append(path)

def chart(series, cls):
    ys = sorted(series)
    if len(ys) < 2: return ""
    W, H, P = 640, 190, 28
    x0, x1, mx = ys[0], ys[-1], max(series.values())
    pts = " ".join(f"{P + (y-x0)/(x1-x0)*(W-2*P):.1f},{H-P-series[y]/mx*(H-2*P):.1f}" for y in ys)
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Births per year, {x0} to {x1}">'
            f'<polyline fill="none" stroke-width="2.5" class="{cls}" points="{pts}"/>'
            f'<text class="axis" x="{P}" y="{H-8}">{x0}</text><text class="axis" x="{W-P}" y="{H-8}" text-anchor="end">{x1}</text>'
            f'<text class="axis" x="{P}" y="14">{mx:,} births (peak)</text></svg>')

def main():
    counts = load()
    rk, top = ranks(counts)
    latest = max(y for ys in counts.values() for y in ys)
    years = sorted({y for ys in counts.values() for y in ys}, reverse=True)
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir()
    (OUT / "style.css").write_text(CSS)
    urls = []
    names = defaultdict(dict)
    for (n, s), ys in counts.items():
        names[n][s] = ys
    total = {n: sum(sum(ys.values()) for ys in sx.values()) for n, sx in names.items()}
    keep = sorted([n for n in names if total[n] >= MIN_TOTAL], key=lambda n: -total[n])

    def toplist(y, s, k):
        return "".join(f'<li><a href="/name/{slug(n)}/">{escape(n)}</a></li>' if total.get(n, 0) >= MIN_TOTAL else f"<li>{escape(n)}</li>" for n, _ in top[(y, s)][:k])

    for n in keep:
        body, desc_bits = f"<h1>{escape(n)}: name popularity and trends</h1>", []
        for s in ("F", "M"):
            ys = names[n].get(s)
            if not ys or sum(ys.values()) < 100: continue
            tot, (py, pc) = sum(ys.values()), max(ys.items(), key=lambda kv: kv[1])
            last = max(ys); r = rk[(n, s)]
            rows = "".join(f"<tr><td>{y}</td><td>#{r[y]:,}</td><td>{ys[y]:,}</td></tr>" for y in sorted(ys, reverse=True)[:10])
            cls = "f" if s == "F" else "m"
            desc_bits.append(f"{tot:,} {SEX[s]} named {n} since 1880")
            body += f"""<section class="{cls}"><h2>{escape(n)} as a {'girl' if s=='F' else 'boy'}'s name</h2>
<div class="stats"><div><b>{tot:,}</b><span>babies since 1880</span></div><div><b>{py}</b><span>peak year ({pc:,} births)</span></div>
<div><b>{'#'+format(r[latest],',') if latest in r else 'Unranked'}</b><span>rank in {latest}</span></div></div>
{chart(ys, 'line-'+cls)}<h3>Last 10 years on record</h3><table><tr><th>Year</th><th>Rank</th><th>Births</th></tr>{rows}</table></section>"""
        sim = [m for m in keep if m != n and m[:2] == n[:2]][:12]
        if sim:
            body += "<h2>Similar names</h2><ul class='grid'>" + "".join(f'<li><a href="/name/{slug(m)}/">{escape(m)}</a></li>' for m in sim) + "</ul>"
        page(f"/name/{slug(n)}/", f"{n} Name Popularity, Rank and Trends ({latest})",
             f"How popular is the name {n}? " + "; ".join(desc_bits) + f". See rank and yearly trend through {latest}.", body, urls)

    for y in years:
        body = f"<h1>Most popular baby names in {y}</h1><p class='lede'>Top 100 girls' and boys' names from SSA records.</p><div class='two'>"
        for s, c in (("F", "f"), ("M", "m")):
            body += f"<section class='{c}'><h2>Top girls</h2>" .replace("girls", SEX[s]) + "<ol>" + toplist(y, s, 100) + "</ol></section>"
        page(f"/top/{y}/", f"Top 100 Baby Names of {y} (Girls and Boys)", f"The 100 most popular girl and boy baby names in the US in {y}, from Social Security data.", body + "</div>", urls)
    page("/top/", "Most Popular Baby Names by Year", "Browse the top US baby names for every year since 1880.",
         "<h1>Top baby names by year</h1><ul class='grid'>" + "".join(f'<li><a href="/top/{y}/">{y}</a></li>' for y in years) + "</ul>", urls)

    letters = sorted({n[0].lower() for n in keep if n[0].isalpha()})
    az = '<p class="az">' + "".join(f'<a href="/names/{l}/">{l.upper()}</a>' for l in letters) + "</p>"
    for l in letters:
        lst = [n for n in keep if n[0].lower() == l]
        page(f"/names/{l}/", f"Baby Names Starting With {l.upper()}", f"{len(lst):,} names starting with {l.upper()}, ranked by popularity.",
             f"<h1>Names starting with {l.upper()}</h1>{az}<ul class='grid'>" + "".join(f'<li><a href="/name/{slug(n)}/">{escape(n)}</a></li>' for n in sorted(lst)) + "</ul>", urls)

    home = f"<h1>US baby name popularity, {latest}</h1><p class='lede'>Rank and yearly trend for {len(keep):,} names, updated from Social Security data.</p>{az}<div class='two'>"
    for s, c in (("F", "f"), ("M", "m")):
        home += f"<section class='{c}'><h2>Top {SEX[s]} {latest}</h2><ol>{toplist(latest, s, 20)}</ol></section>"
    page("/", f"{SITE_NAME}: Baby Name Popularity and Trends", f"Look up any baby name's rank, popularity and trend since 1880 using US Social Security data.", home + "</div>", urls)

    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    for i in range(0, len(urls), 45000):
        chunk = urls[i:i + 45000]
        (OUT / ("sitemap.xml" if i == 0 else f"sitemap{i//45000+1}.xml")).write_text(
            '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
            "".join(f"<url><loc>{SITE_URL}{u}</loc></url>" for u in chunk) + "</urlset>")
    print(f"Built {len(urls):,} pages for data through {latest}")

if __name__ == "__main__":
    main()
