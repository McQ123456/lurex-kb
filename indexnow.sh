#!/bin/sh
# Tell Bing (and other IndexNow engines) every KB URL changed. Bing's index feeds ChatGPT search and Copilot.
# Reads the live sitemap, so it works both locally and in GitHub Actions after a deploy.
cd "$(dirname "$0")"
KEY=$(grep -o 'INDEXNOW_KEY = "[0-9a-f]*"' build.py | cut -d'"' -f2)
URLS=$(curl -s https://kb.lurexfishing.com.au/sitemap.xml | grep -o '<loc>[^<]*' | sed 's/<loc>//' | awk '{printf "%s\"%s\"", (NR>1?",":""), $0}')
[ -z "$URLS" ] && { echo "Live sitemap not reachable yet; skipped IndexNow."; exit 0; }
curl -s -o /dev/null -w "IndexNow HTTP %{http_code}\n" -H "Content-Type: application/json; charset=utf-8" \
  -d "{\"host\":\"kb.lurexfishing.com.au\",\"key\":\"$KEY\",\"keyLocation\":\"https://kb.lurexfishing.com.au/$KEY.txt\",\"urlList\":[$URLS]}" \
  https://api.indexnow.org/indexnow
