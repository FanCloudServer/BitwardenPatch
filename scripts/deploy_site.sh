#!/usr/bin/env bash
set -euo pipefail
: "${DEPLOY_SSH_KEY:?Missing deployment key}"
site=work/site
test -s "$site/repo/index-v1.jar"
items=(index.html style.css site.js browser.js repository.json data repo)
if [[ -d "$site/browser" ]]; then
  items+=(browser)
fi
if [[ -d "$site/source" ]]; then
  items+=(source)
fi
key="$RUNNER_TEMP/bitwarden-deploy"
trap 'rm -f "$key"' EXIT
umask 077
printf '%s\n' "$DEPLOY_SSH_KEY" | tr -d '\r' > "$key"
tar --dereference --hard-dereference -C "$site" -czf "$RUNNER_TEMP/bitwarden-site.tar.gz" "${items[@]}"
ssh -i "$key" -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile=deploy/known_hosts bitwarden-deploy@159.54.181.79 deploy < "$RUNNER_TEMP/bitwarden-site.tar.gz"
curl --fail --silent --show-error --retry 3 "$SITE_URL/repository.json" > "$RUNNER_TEMP/published-repository.json"
python3 -c 'import json,sys; assert json.load(open(sys.argv[1])) == json.load(open(sys.argv[2]))' \
  "$site/repository.json" "$RUNNER_TEMP/published-repository.json"
curl --fail --silent --show-error --retry 3 "$SITE_URL/data/versions.json" > "$RUNNER_TEMP/published-versions.json"
python3 -c 'import json,sys; assert json.load(open(sys.argv[1])) == json.load(open(sys.argv[2]))' \
  "$site/data/versions.json" "$RUNNER_TEMP/published-versions.json"
