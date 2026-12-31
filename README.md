# long-one.run sites

Free browser tools running on one server; the static ones have no backend.

| Site | URL | What it does |
| --- | --- | --- |
| ResumeForge 简历工坊 | https://kingkong.long-one.run/ | Browser resume editor: edit, preview, print to PDF |
| 公式精灵 FormulaBot | https://longone.long-one.run/ | Plain Chinese sentence -> Excel/WPS formula, with a browsable catalogue |
| 个税计算器 TaxCalc | https://gesui.long-one.run/ | Salary and year-end bonus tax: cumulative withholding, separate vs merged bonus, rate table |
| 房贷计算器 LoanCalc | https://fangdai.long-one.run/ | Annuity vs declining-balance monthly payment, total interest, yearly schedule, early repayment |
| 小工具集 DevTools | https://devtools.long-one.run/ | JSON formatter, regex tester, UUID, Base64, timestamp, random password |
| 单位换算 UnitCalc | https://danwei.long-one.run/ | Length, weight, area, volume and temperature conversion |
| 字数统计 WordCount | https://zishu.long-one.run/ | Chinese characters, English words, chars, lines, paragraphs, plus split and cleanup |
| 日期计算 DateCalc | https://riqi.long-one.run/ | Days between dates, weeks and year-month span, workdays, birthday countdown |

Site index at https://long-one.run/ links all eight tool sites. Source repo at https://github.com/longguang3000-pixel/long-one-sites

## Layout on disk

- `/srv/resume-forge` static resume editor
- `/srv/site-hub` bare-domain index (also serves `/sitemap.xml` and `/robots.txt`)
- `/srv/tax-calc`, `/srv/loan-calc`, `/srv/dev-tools` static tool sites
- `/srv/unit-calc`, `/srv/date-calc` and the WordCount root static tool sites
- `/opt/excelbot` Flask app (gunicorn unix socket, nginx `proxy_protocol` upstream)

## Notes

- Static pages send `Cache-Control: no-cache`, so edits show up immediately.
- Every page carries JSON-LD (`WebApplication` / `TechArticle` / `FAQPage` / `BreadcrumbList`) and a 1200x630 OG image.
- TLS for every host is terminated by nginx's `stream` SNI map on 443, forwarded to `127.0.0.1:10443`; certs come from certbot webroot validation and renew automatically.
- IndexNow key lives at the root of every host, all submissions return 202.
