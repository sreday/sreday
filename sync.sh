#! /usr/bin/env bash
set -o xtrace

# usage:
# ./sync.sh 2026-nyc-q4 --dry-run
# find . -maxdepth 1 -name "2026-*" -exec ./sync.sh {} \;
# (upcoming events at the top; finished ones in past/ follow the template too since 2026-12-11: sync them the same way, build, compare)

rsync -var \
    --exclude "_db/*" \
    --exclude "assets/*" \
    --exclude "_templates/venue.html" \
    --exclude "metadata.yml" \
    _event_template/ $1 $2
