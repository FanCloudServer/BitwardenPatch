#!/usr/bin/env bash
set -euo pipefail
: "${DEPLOY_SSH_KEY:?Missing deployment key}"
site=work/site
test -s "$site/repo/index-v1.jar"
items=(index.html style.css site.js browser.js desktop.js versions.js repository.json data repo)
for optional in browser desktop source; do
  if [[ -d "$site/$optional" ]]; then
    items+=("$optional")
  fi
done
key="$RUNNER_TEMP/bitwarden-deploy"
trap 'rm -f "$key"' EXIT
umask 077
printf '%s\n' "$DEPLOY_SSH_KEY" | tr -d '\r' > "$key"
tar --dereference --hard-dereference -C "$site" -czf "$RUNNER_TEMP/bitwarden-site.tar.gz" "${items[@]}"
ssh -i "$key" -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile=deploy/known_hosts bitwarden-deploy@159.54.181.79 deploy \
  < "$RUNNER_TEMP/bitwarden-site.tar.gz" > "$RUNNER_TEMP/published.json"
python3 - "$site" "$RUNNER_TEMP/published.json" <<'PY'
import hashlib, json, pathlib, sys
site, published = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]).read_text().splitlines()
receipt = json.loads([line for line in published if line.strip()][-1])
local = hashlib.sha256((site / 'data/versions.json').read_bytes()).hexdigest()
if receipt.get('versions_sha256') != local:
    raise SystemExit('The server published a different version manifest')
print(f"Published {receipt['release']} with {receipt['assets']} verified assets and {receipt['bytes']} bytes")
PY
# The download site sits behind the unified login: a redirect (302) or a session-backed 200 both prove the
# release directory is routed; the receipt above proves which bytes are live.
code=$(curl -s -o /dev/null -w '%{http_code}' "${SITE_URL%/}/data/versions.json")
if [[ $code != 200 && $code != 302 ]]; then
  echo "Unexpected HTTP $code for the published site" >&2
  exit 1
fi
