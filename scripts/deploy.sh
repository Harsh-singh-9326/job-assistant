#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="/home/ubuntu/autonomous-job-agent"
LOG_DIR="$REPO_DIR/logs"
LOG_FILE="$LOG_DIR/deploy.log"
LOCK_FILE="/tmp/agenthunt-deploy.lock"
MODE="${1:---if-changed}"

mkdir -p "$LOG_DIR"

exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  exit 0
fi

cd "$REPO_DIR"
export HOME="${HOME:-/home/ubuntu}"
export PATH="/usr/local/bin:/usr/bin:/bin:/home/ubuntu/.local/bin:$PATH"

log() {
  echo "[$(date -u '+%Y-%m-%dT%H:%M:%SZ')] $*" | tee -a "$LOG_FILE"
}

git fetch origin main --quiet

OLD_SHA="$(git rev-parse HEAD)"
NEW_SHA="$(git rev-parse origin/main)"
BEHIND_COUNT="$(git rev-list --count HEAD..origin/main)"

if [ "$MODE" = "--if-changed" ] && [ "$BEHIND_COUNT" -eq 0 ]; then
  exit 0
fi

# Discard build-generated metadata noise if present
git checkout -- frontend/next-env.d.ts 2>/dev/null || true

# Never overwrite real uncommitted tracked edits silently
if ! git diff --quiet || ! git diff --cached --quiet; then
  log "SKIP: Working tree has uncommitted tracked changes; commit or stash before auto-deploy."
  exit 0
fi

if [ "$BEHIND_COUNT" -gt 0 ]; then
  log "DEPLOY START: Updating main $OLD_SHA -> $NEW_SHA ($BEHIND_COUNT new commit(s))"
  if ! git merge --ff-only origin/main >>"$LOG_FILE" 2>&1; then
    log "ERROR: Fast-forward merge failed (branch diverged). Manual resolution needed."
    exit 1
  fi
  CHANGED_FILES="$(git diff --name-only "$OLD_SHA" "$NEW_SHA")"
else
  log "DEPLOY FORCE START: Re-applying current HEAD $OLD_SHA"
  CHANGED_FILES=$'backend/\nfrontend/'
fi

BACKEND_CHANGED=false
FRONTEND_CHANGED=false
REQ_CHANGED=false
PKG_CHANGED=false

if echo "$CHANGED_FILES" | grep -q '^backend/requirements\.txt$'; then REQ_CHANGED=true; fi
if echo "$CHANGED_FILES" | grep -q '^backend/'; then BACKEND_CHANGED=true; fi
if echo "$CHANGED_FILES" | grep -q '^frontend/package\.json$'; then PKG_CHANGED=true; fi
if echo "$CHANGED_FILES" | grep -q '^frontend/'; then FRONTEND_CHANGED=true; fi

if [ "$REQ_CHANGED" = true ]; then
  log "Installing updated Python requirements..."
  pip3 install --break-system-packages -q -r "$REPO_DIR/backend/requirements.txt" >>"$LOG_FILE" 2>&1
fi

if [ "$BACKEND_CHANGED" = true ]; then
  log "Compiling backend Python modules and restarting agenthunt-backend..."
  (cd "$REPO_DIR/backend" && python3 -m compileall -q app/) >>"$LOG_FILE" 2>&1
  sudo systemctl restart agenthunt-backend
fi

if [ "$PKG_CHANGED" = true ]; then
  log "Installing updated frontend npm dependencies..."
  (cd "$REPO_DIR/frontend" && npm install --no-audit --no-fund) >>"$LOG_FILE" 2>&1
fi

if [ "$FRONTEND_CHANGED" = true ]; then
  log "Building Next.js production bundle and restarting agenthunt-frontend..."
  (cd "$REPO_DIR/frontend" && npm run build) >>"$LOG_FILE" 2>&1
  sudo systemctl restart agenthunt-frontend
fi

API_CODE="000"
for _ in $(seq 1 12); do
  API_CODE="$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/openapi.json || echo 000)"
  if [ "$API_CODE" = "200" ]; then break; fi
  sleep 1
done
WEB_CODE="$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:5443/ || echo 000)"
COMMIT_MSG="$(git log -1 --pretty='%h %an: %s')"

log "DEPLOY COMPLETE ($COMMIT_MSG) | Backend=$API_CODE | Frontend=$WEB_CODE"
