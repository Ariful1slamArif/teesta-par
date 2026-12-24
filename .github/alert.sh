#!/usr/bin/env bash
# Opens one issue per problem. While that issue is open, it is left alone instead of opening another every day.
set -euo pipefail
title="$1"; body="$2

Log: $GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID

Close this issue when it is solved. If the problem comes back, a new one is opened."
open=$(gh issue list --state open --limit 200 --json title,number --jq ".[] | select(.title == \"$title\") | .number" | head -n 1)
if [ -n "$open" ]; then echo "Issue $open is already open"; else gh issue create --title "$title" --body "$body"; fi
