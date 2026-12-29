# long-one.run sites

Free browser tools running on one server, no backend for the static ones.

| Site | URL | What it does |
| --- | --- | --- |
| ResumeForge 简历工坊 | https://kingkong.long-one.run/ | Browser resume editor: edit, preview, print to PDF |
| 公式精灵 FormulaBot | https://longone.long-one.run/ | Plain Chinese sentence -> Excel/WPS formula, with a browsable catalogue |
| 个税计算器 TaxCalc | https://gesui.long-one.run/ | Salary and year-end bonus tax: cumulative withholding, separate vs merged bonus计税, rate table |
| 房贷计算器 LoanCalc | https://fangdai.long-one.run/ | Annuity vs declining-balance monthly payment, total interest, yearly schedule, early repayment |
| 小工具集 DevTools | https://devtools.long-one.run/ | JSON formatter, regex tester, UUID, Base64, timestamp, random password — all local in the browser |

Site index at https://long-one.run/ links all five tool sites. Source repo at https://github.com/longguang3000-pixel/long-one-sites

## Layout on disk

- `/srv/resume-forge` static resume editor
- `/srv/site-hub` bare-domain index (also serves `/sitemap.xml` and `/robots.txt`)
- `/srv/tax-calc`, `/srv/loan-calc`, `/srv/dev-tools` static tool sites
- `/opt/excelbot` Flask app (gunicorn unix socket, nginx `proxy_protocol` upstream)

## Repo folders

- `resume-forge/` — static files
- `excelbot/` — Flask app plus templates
- `site-hub/` — bare-domain page, sitemap, robots
- `tax-calc/`, `loan-calc/`, `dev-tools/` — static tool sites
- `nginx/` — the config files that serve them

## Notes

- Static pages send `Cache-Control: no-cache`, so edits show up immediately.
- FormulaBot's index and sitemap live on the bare domain: https://long-one.run/ and https://long-one.run/sitemap.xml
- TLS for every host is terminated by nginx's `stream` SNI map on 443, forwarded to `127.0.0.1:10443`; certs come from certbot webroot validation.
