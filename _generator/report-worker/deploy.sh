#!/bin/bash
# Upload worker.js as Worker «fardatatile-report» with the send_email binding. Needs credentials provider cloudflare.
set -euo pipefail
cd "$(dirname "$0")"
A=7989fb4010493520c86c64ecdb7624b4; CF=https://api.cloudflare.com/client/v4
META='{"main_module":"worker.js","compatibility_date":"2024-11-01","bindings":[{"type":"send_email","name":"MAILER","destination_address":"salar3295s2@gmail.com"}],"observability":{"enabled":true}}'
curl -sf -X PUT "$CF/accounts/$A/workers/scripts/fardatatile-report" \
  -F "metadata=$META;type=application/json" -F "worker.js=@worker.js;type=application/javascript+module" | jq -c '{success,id:.result.id,errors}'
