#!/usr/bin/env bash
# scripts/paced_push.sh: Push commits one-by-one with an adjustable delay.
# Default delay: 1800s (30 minutes) to 3600s (1 hour) per user requirement.

set -euo pipefail

BRANCH="${1:-main}"
# Delay in seconds between commits (default: 1800s = 30 minutes)
DELAY_SECONDS="${2:-1800}" 

COMMITS=$(git rev-list --reverse "origin/${BRANCH}..HEAD")

if [ -z "$COMMITS" ]; then
    echo "✅ No unpushed commits found between origin/${BRANCH} and HEAD."
    exit 0
fi

TOTAL=$(echo "$COMMITS" | wc -l)
COUNT=1

echo "=========================================================="
echo "🚀 Paced Push: $TOTAL commits waiting to be pushed to origin/${BRANCH}"
echo "⏱️  Delay between pushes: ${DELAY_SECONDS}s ($((DELAY_SECONDS / 60)) minutes)"
echo "=========================================================="

for commit in $COMMITS; do
    SUBJECT=$(git log -1 --format="%s" "$commit")
    DATE=$(git log -1 --format="%cd" --date=iso "$commit")
    echo ""
    echo "----------------------------------------------------------"
    echo "[$COUNT/$TOTAL] Pushing commit $commit"
    echo "  Summary:     $SUBJECT"
    echo "  Commit Date: $DATE"
    echo "  Push Time:   $(date '+%Y-%m-%d %H:%M:%S %Z')"
    echo "----------------------------------------------------------"
    
    git push origin "$commit:$BRANCH"
    echo "✅ Successfully pushed commit $commit"
    
    if [ "$COUNT" -lt "$TOTAL" ]; then
        echo "⏳ Waiting ${DELAY_SECONDS}s ($((DELAY_SECONDS / 60)) minutes) before pushing next commit..."
        sleep "$DELAY_SECONDS"
    fi
    COUNT=$((COUNT + 1))
done

echo ""
echo "🎉 All $TOTAL commits pushed successfully to origin/${BRANCH}!"
