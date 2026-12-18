#!/bin/sh
# Entry point: prepare /data/fugleramme, pass the app options to fugleramme as
# FUGLERAMME_* variables, find the Ingress prefix, then drop to uid 1000 and
# run fugleramme behind gate.py. Runs as root.
set -eu

DATA=/data/fugleramme
mkdir -p "$DATA"
chown -R 1000:1000 "$DATA"

# Options from Home Assistant. They seed fugleramme's settings until the first
# save on its admin page; after that the admin page wins.
eval "$(python - <<'PY'
import json, shlex, sys
try:
    opts = json.load(open("/data/options.json"))
except (OSError, ValueError) as err:
    print(f"run.sh: no usable options.json ({err})", file=sys.stderr)
    opts = {}
for key in ("detector_url", "primary_language", "web_resolution", "web_aspect", "log_level"):
    value = opts.get(key)
    if value not in (None, ""):
        print(f"export FUGLERAMME_{key.upper()}={shlex.quote(str(value))}")
PY
)"

# The Ingress prefix, for fugleramme's redirects and cookie path. Without a
# Supervisor (local tests) keep any FUGLERAMME_BASE_PATH already set.
entry=$(python - <<'PY'
import json, os, sys, urllib.request
req = urllib.request.Request(
    "http://supervisor/addons/self/info",
    headers={"Authorization": "Bearer " + os.environ.get("SUPERVISOR_TOKEN", "")},
)
try:
    with urllib.request.urlopen(req, timeout=3) as resp:
        data = json.load(resp)["data"]
except Exception as err:
    print(f"run.sh: Supervisor API not reachable ({err})", file=sys.stderr)
    sys.exit(0)
# The hostname is for DOCS.md's picture URLs. ingress_entry holds the Ingress
# token, so it stays out of the log.
print(f"run.sh: hostname={data.get('hostname')}", file=sys.stderr)
print(data.get("ingress_entry") or "")
PY
)
if [ -n "$entry" ]; then
    export FUGLERAMME_BASE_PATH="$entry"
fi
if [ -n "${FUGLERAMME_BASE_PATH:-}" ]; then
    echo "run.sh: Ingress base path set"
else
    echo "run.sh: Ingress base path not set"
fi

# The Supervisor tokens stay here: the processes facing the network never get them.
exec env -u SUPERVISOR_TOKEN -u HASSIO_TOKEN HOME=/home/fugleramme \
    setpriv --reuid=1000 --regid=1000 --init-groups python /app/gate.py
