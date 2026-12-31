# long-one.run sites

Fifteen sites on one server. Eight are browser calculators and editors with no backend; seven are services that actually run every day and write their own data.

| Site | URL | What it does |
| --- | --- | --- |
| ResumeForge 简历工坊 | https://kingkong.long-one.run/ | Browser resume editor: edit, preview, print to PDF |
| 公式精灵 FormulaBot | https://longone.long-one.run/ | Plain Chinese sentence -> Excel/WPS formula, with a browsable catalogue |
| 个税计算器 TaxCalc | https://gesui.long-one.run/ | Salary and year-end bonus tax: cumulative withholding, separate vs merged bonus, rate table |
| 房贷计算器 LoanCalc | https://fangdai.long-one.run/ | Annuity vs declining-balance monthly payment, total interest, yearly schedule, early repayment |
| 小工具集 DevTools | https://devtools.long-one.run/ | JSON formatter, regex tester, UUID, Base64, timestamp, random password |
| 单位换算 UnitCalc | https://danwei.long-one.run/ | Length, weight, area, volume and temperature conversion |
| 字数统计 WordCount | https://zishu.long-one.run/ | Chinese characters, English words, chars, lines, paragraphs, plus split and cleanup |
| 日期计算 DateCalc | https://riqi.long-one.run/ | Days between dates, workdays, birthday countdown |
| 变更监控 WatchChanges | https://jiankong.long-one.run/ | Fetches ten pages that change (nginx advisories, Node vulns, OpenSSL, Debian tracker, CISA KEV, State Council, tax bureau, PBOC, Firefox releases) once a day and keeps a diff timeline |
| 实测数据 ProbeSet | https://cesuo.long-one.run/ | Measured on this box: DNS resolution, TLS handshake with version and cipher, response time, gzip ratio, 16-thread throughput, with raw JSON kept |
| 值守 Watchdog | https://shouwei.long-one.run/ | Domain expiry via RDAP, certificate days left with hostname verification, per-site availability, systemd and cron state, alerts page |
| 归档柜 ArchiveBox | https://archive.long-one.run/ | Upload text-ish files, they get parsed locally and indexed in SQLite FTS5 with the trigram tokenizer, so Chinese keywords hit |
| 店长台账 ShopLedger | https://dianzhang.long-one.run/ | Booking ledger in SQLite: rejects slot collisions, status moves to confirmed/visited/done; payment channel not wired yet |
| 办事清单 TaskChecklist | https://banshi.long-one.run/ | Errand broken into sourced steps: documents, counter, deadlines, common rejection reasons |
| 二手追踪 ResaleTrack | https://ershou.long-one.run/ | Ledger of things you list for sale: listing date, price history, daily link-alive check |

The bare domain https://long-one.run/ is the index page for all fifteen. Repo: https://github.com/longguang3000-pixel/long-one-sites

## Layout on disk

- `/srv/site-hub` bare-domain index (`/sitemap.xml`, `/robots.txt`, `og.png`)
- `/srv/resume-forge`, `/srv/tax-calc`, `/srv/loan-calc`, `/srv/dev-tools`, `/srv/unit-calc`, `/srv/date-calc` static tool sites
- `/opt/excelbot` Flask app (gunicorn unix socket, nginx `proxy_protocol` upstream)
- `/opt/watcher/watch.py` cron `10 6 * * *`, snapshots under `/srv/jiankong/snap/`
- `/opt/watchdog/check.py` cron `25 6 * * *`
- `/opt/probe/probe.py` cron `35 6 * * *`, history in `history.json`
- `/opt/archive/server.py` stdlib HTTP server on `127.0.0.1:4500`, systemd `archive.service`
- `/opt/shopkeep/server.py` stdlib HTTP server on `127.0.0.1:4501`, systemd `shopkeep.service`
- `/opt/checklist/verify.py` cron `45 6 * * *`, checks sixteen official source pages and writes reachability into `/srv/banshi/checks.json`
- `/opt/resale/check.py` cron `50 6 * * *`, checks listing links daily and records price changes in `/opt/resale/history.json`
- `/srv/jiankong`, `/srv/cesuo`, `/srv/shouwei`, `/srv/archive`, `/srv/dianzhang`, `/srv/banshi`, `/srv/ershou` service roots

## Notes

- Static pages send `Cache-Control: no-cache`, so edits show up immediately.
- Tool pages carry JSON-LD (`WebApplication` / `TechArticle` / `FAQPage` / `BreadcrumbList`) and a 1200x630 OG image; the index carries an `ItemList` of fifteen entries.
- TLS is terminated by nginx's `stream` SNI map on 443, forwarded to `127.0.0.1:10443`; certs come from certbot webroot validation and renew automatically.
- `archive` and `dianzhang` are proxied inside a `location` block; their sitemap, favicon png and favicon.ico are served as static aliases so the dynamic handler never touches them.
- SQLite databases, snapshot directories, raw measurement JSON and logs are gitignored; only code, page sources and nginx fragments are committed.

## Daily automation (as it actually runs)

| Script | Cron | What it writes |
| --- | --- | --- |
|  |  | fetches 12 pages that change, stores snapshots under , records per-line diffs |
|  |  | builds  and , stamps each hub card with its last run, refreshes the daily change banner |
|  |  | domain expiry via RDAP, TLS certificate days left with hostname validation, availability of 16 addresses, service and cron status |
|  |  | DNS resolution across 16 hosts (NXDOMAIN recorded), TLS handshake, latency percentiles from 20 samples per address, gzip ratio, concurrent throughput into  |
|  |  | re-checks 16 official source pages behind the 8 task checklists, marks unreachable sources honestly |
|  |  | keeps listing links verified and records price changes together with the previous value |
|  | on demand | renders  from the resale ledger |
|  | systemd , loopback :4500 | upload, FTS5 trigram search with an  filter,  metadata export |
|  | systemd , loopback :4501 | booking ledger in sqlite, slot-conflict rejection, , , ,  |

## Endpoints beyond the landing pages

- `jiankong.long-one.run/changes.html` — per-line diffs with the source URL and fetch time
- `jiankong.long-one.run/feed.xml` — Atom feed of recorded changes
- `cesuo.long-one.run/raw.json` — the full measurement record, plus a ten-run comparison table
- `shouwei.long-one.run/alerts.html` — alert history; `feed.xml` for the alert feed
- `archive.long-one.run/browse` — walk the archive by day; `/files.json` dumps metadata; `/search?q=...&ext=md` filters by extension; identical uploads are rejected by hash
- `dianzhang.long-one.run/week` — Monday-to-Sunday schedule; `/export.csv` downloads the whole ledger; `/search?customer=...` looks up bookings
- `banshi.long-one.run` and `ershou.long-one.run` — each page states when it was last verified and how many sources or links were reachable

## What the pages say about themselves

- `archive.long-one.run` front page also accepts a pasted note (it posts JSON to `/upload`) and lists files grouped by day; identical content is rejected by hash
- `dianzhang.long-one.run/status/new`, `/status/visited`, `/status/done` filter the ledger, `/search?customer=...` looks up by customer name
- `jiankong.long-one.run` lists every watched target with its last change date and how many days it has stayed unchanged
- `shouwei.long-one.run` shows the next fire time of each cron job together with the script path
- `cesuo.long-one.run` TLS table reports version, cipher and negotiated ALPN (h2 on every resolved host)
- `banshi.long-one.run` and `ershou.long-one.run` serve their verification data as JSON next to the page

Every service page has its own methodology page (`/methodology.html` for the static ones,
`/methodology` for the two sqlite-backed services) covering where data lives, how it is
checked, and what is exported. The directory links all seven.

## Latest additions

- Archive search bolds the matched term while still escaping the rest of the snippet
- Archive browse filters by extension (`?ext=.md`) and says plainly when a filter is empty
- Archive front page accepts a pasted note and posts it to `/upload` as JSON
- Ledger has `/status/<status>` views with a count line, `/search?customer=...`, `/week`, `/export.csv`
- Watchdog lists the next fire time of every cron job and the hosts still waiting for an A record
- Measurement page shows the latest run's DNS and throughput averages plus a ten-run comparison table
- Directory links all seven methodology pages and lists what each service actually does
- ResaleTrack totals the asking price across listings and breaks the count down by platform
- ShopLedger's weekly view states how many bookings occupy how many slots for the current week
- ShopLedger front page counts the week's bookings that are not marked done yet
- ErrandList counts listed errands and the total number of documents they ask for
- Measure reports the average TLS handshake time and the fastest host with its ALPN
- Watchdog states signed certificate count, average days left, and nearest expiry
- ShopLedger front page counts the week's bookings that are not marked done yet
- ErrandList counts listed errands and the total number of documents they ask for
- Measure reports the average TLS handshake time and the fastest host with its ALPN
- Watchdog states signed certificate count, average days left, and nearest expiry
- Directory card copy names the newest summary each service page shows
