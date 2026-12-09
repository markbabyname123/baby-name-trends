# Baby Name Trends

Live: https://baby-name-trends.pages.dev

Owned by Daniel Vahab. Free, no registration, no paid APIs.

How it updates: `.github/workflows/refresh.yml` rebuilds the site from free public data on a schedule and publishes it as the release asset `current/site.zip`. `markbabyname123/civic-sites` > `.github/workflows/daily-data-sites-deploy.yml` (which holds the Cloudflare token) deploys that snapshot to the Cloudflare Pages project `baby-name-trends` every day. No secrets live in this repo.

## Generator notes

# Baby name site (SSA data)
Static site generator: ~20k name pages, top-100 pages for every year, A-Z indexes, sitemap.
1. Push this folder to a new GitHub repo.
2. Repo > Settings > Secrets: CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID.
3. Repo > Settings > Variables: SITE_NAME, SITE_URL (your domain), CF_PROJECT (Cloudflare Pages project name), ADSENSE_CLIENT (optional).
4. Actions > "Build and deploy" > Run workflow. Local test: `python build.py` then serve `dist/`.
Env knobs: MIN_TOTAL (default 1000 births to get a page; raise it for fewer, stronger pages).
Data: https://www.ssa.gov/oact/babynames/ (public domain). Keep the attribution footer.
