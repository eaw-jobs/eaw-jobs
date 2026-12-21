#!/usr/bin/env bash
# Commit whatever the run changed in data/, docs/ and jobs/ and push it to main.
# Retries with a rebase if another run pushed in the meantime.
set -euo pipefail
msg="${1:-Update}"
git config user.name  "eaw-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -A data docs jobs
if git diff --cached --quiet; then
  echo "Nothing changed."
  exit 0
fi
git commit -q -m "$msg"
for attempt in 1 2 3 4 5; do
  if git push -q origin HEAD:main; then
    echo "Saved: $msg"
    exit 0
  fi
  echo "Push rejected (attempt $attempt), rebasing on the latest main..."
  git pull -q --rebase origin main
  sleep $((attempt * 3))
done
echo "::error::Could not save the run's changes to the repo after 5 attempts."
exit 1
