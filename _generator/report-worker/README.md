# report-worker — فرم «گزارش مشکل» → ایمیل

Cloudflare Worker `fardatatile-report` on https://api.fardatatile.ir/report (custom domain, zone fardatatile.ir, account 7989fb4010493520c86c64ecdb7624b4).
Sends each report from `report@fardatatile.ir` to the verified Email Routing destination `salar3295s2@gmail.com` (send_email binding `MAILER`).
- POST JSON (from app.js) → `{"success":true}`; POST form (no JS) → 303 to /gozaresh/?ok=1 or ?err=1.
- Honeypot `_honey`, text 10..2000 chars, field length caps, Origin allow-list (fardatatile.ir), 5 reports / 10 min / IP per isolate.
- GET /health → {"ok":true}.
Deploy: `bash deploy.sh` with shell credentials [{"provider":"cloudflare"}] (API token "fardatatile-report-worker", vault secret df87c1ee-…).
