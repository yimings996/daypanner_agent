#!/usr/bin/env bash
# Installed separately from the release tree. Only host-managed compose files run.
set -euo pipefail
cd "$HOME/planner"
exec 9>.release.lock
flock -n 9 || exit 0
repo=yimings996/daypanner_agent
api=https://api.github.com/repos/$repo
fetch() { curl --max-time 30 --retry 2 -fsSL "$1"; }
sha=$(fetch "$api/commits/main" | python3 -c 'import json,sys; print(json.load(sys.stdin)["sha"])')
[[ $sha =~ ^[0-9a-f]{40}$ ]]
old=$(cat .release 2>/dev/null || true)
[[ $old != "$sha" ]] || exit 0
fetch "$api/actions/workflows/ci.yml/runs?branch=main&event=push&head_sha=$sha&per_page=1" |
  python3 -c 'import json,sys
runs=json.load(sys.stdin)["workflow_runs"]
if not runs or runs[0]["head_sha"]!=sys.argv[1] or runs[0]["conclusion"]!="success":
    print("Awaiting successful CI for",sys.argv[1])
    sys.exit(2)' "$sha" || { rc=$?; if [[ $rc == 2 ]]; then exit 0; fi; exit "$rc"; }
src=$(mktemp -d)
trap 'rm -rf "$src"' EXIT
fetch "https://codeload.github.com/$repo/tar.gz/$sha" | tar xz -C "$src" --strip-components=1
sudo docker build -q -t "planner-release:$sha" "$src"
sudo docker build -q --build-arg UI_MODE=showcase -t "planner-showcase:$sha" "$src"
activate() {
  sudo env RELEASE="$1" docker compose -f compose.yaml -f compose.ec2.yaml up -d --no-build --wait --wait-timeout 120 &&
  curl -fsS http://127.0.0.1:8000/api/tasks >/dev/null &&
  curl -fsS -H 'Content-Type: application/json' -d '{"preview":"study"}' http://127.0.0.1:8081/api/demo | grep -q 'calendar conflict' &&
  [[ $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8081/api/tasks) == 404 ]]
}
if ! activate "$sha"; then
  if [[ -n $old ]]; then activate "$old"; fi
  exit 1
fi
echo "$sha" > .release
echo "Activated $sha"
