#!/bin/bash
# Rebuild the GitHub Pages site from ft/status.js + ft/exams.js and push it. Run with GitHub credentials (provider github).
# Steps: pull --rebase → data validation + unit tests → build into the clone → static output checks →
#        sync the generator source into _generator/ → commit → push (one rebase retry if the push races).
# Any failure stops before committing; the live site stays as it was.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
FT=$(dirname "$HERE")
REPO=/workspace/work/ft_repo
export FT_DATA=${FT_DATA:-/workspace/work/ft_data}
if [ ! -d "$REPO/.git" ]; then rm -rf "$REPO"; git clone -q -c http.sslCAInfo="$SSL_CERT_FILE" https://github.com/qqsalar1/fardatatile.git "$REPO"; fi
cd "$REPO"
# the clone only holds generated output: start every run from the remote state (also clears a half-finished rebase)
git rebase --abort >/dev/null 2>&1 || true
git fetch -q origin main && git checkout -q -B main origin/main && git reset -q --hard origin/main
# 1. data validation + precedence tests (fast, no browser)
python3 -m unittest discover -s "$HERE/tests" -q 2>&1 | tail -3
# 2. build (validates status.js/exams.js first; exits 2 with a clear message on bad data)
python3 "$HERE/build.py" "$REPO"
# 3. static output checks (links, sitemap, manifest, favicons, emitted status.json)
python3 "$HERE/tests/check_site.py" "$REPO" --data "$FT_DATA"
# 4. keep the generator source in the repo so the site is reproducible (not hand-edited HTML)
G="$REPO/_generator"
rm -rf "$G"; mkdir -p "$G/sitegen/static" "$G/sitegen/tests" "$G/ft_data" "$REPO/.github/workflows"
cp "$HERE"/build.py "$HERE"/ftdata.py "$HERE"/legacy_status.py "$HERE"/make_icons.py "$HERE"/config.json "$HERE"/publish.sh "$HERE"/Vazirmatn-var.ttf "$G/sitegen/"
cp "$HERE"/static/app.js "$HERE"/static/style.css "$HERE"/static/Vazirmatn.woff2 "$HERE"/static/favicon.svg "$HERE"/static/favicon.ico \
   "$HERE"/static/og.png "$HERE"/static/apple-touch-icon.png "$HERE"/static/icon-192.png "$HERE"/static/icon-512.png "$HERE"/static/icon-maskable-512.png "$G/sitegen/static/"
cp "$HERE"/tests/*.py "$G/sitegen/tests/"
cp "$FT/status.js" "$FT/exams.js" "$G/"
if [ -d "$FT/report-worker" ]; then mkdir -p "$G/report-worker"; cp "$FT"/report-worker/worker.js "$FT"/report-worker/README.md "$FT"/report-worker/deploy.sh "$G/report-worker/"; fi
[ -f "$FT/UPDATE.md" ] && cp "$FT/UPDATE.md" "$G/UPDATE.md"
cp "$FT_DATA"/ft-index.js "$FT_DATA"/ft-p[0-9][0-9].js "$G/ft_data/"
cp "$HERE/README.md" "$REPO/README.md"
cp "$HERE/ci.yml" "$REPO/.github/workflows/ci.yml"
git add -A
if git diff --cached --quiet; then echo "no changes"; exit 0; fi
git -c user.name=qqsalar1 -c user.email=370704983+qqsalar1@users.noreply.github.com commit -qm "${FT_COMMIT_MSG:-به‌روزرسانی وضعیت $(TZ=Asia/Tehran date '+%Y-%m-%d %H:%M')}"
if ! git push -q origin main; then
  git pull -q --rebase origin main || { git rebase --abort; echo "push raced with another publish and could not rebase; run publish.sh again" >&2; exit 1; }
  git push -q origin main
fi
echo "pushed $(git rev-parse --short HEAD)"
