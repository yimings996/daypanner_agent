#!/usr/bin/env bash
# Deploy the committed tree over SSH without copying local credentials.
set -euo pipefail
host=${1:?Usage: scripts/deploy-ec2.sh ubuntu@host /path/to/key.pem}
key=${2:?Missing SSH key path}
cd "$(git rev-parse --show-toplevel)"
git archive HEAD | ssh -o UserKnownHostsFile="${PLANNER_KNOWN_HOSTS:-$HOME/.ssh/known_hosts}" -o IdentitiesOnly=yes -i "$key" "$host" '
  set -eu
  mkdir -p ~/planner
  cd ~/planner
  tar xf -
  umask 077
  if [ ! -f .env ]; then
    password=$(openssl rand -hex 24)
    printf "POSTGRES_PASSWORD=%s\n" "$password" > .env
  fi
  sudo docker compose up -d --build --wait --wait-timeout 120
  curl -fsS http://127.0.0.1:8000/healthz
  curl -fsS http://127.0.0.1:8000/api/tasks >/dev/null
'
