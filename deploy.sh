#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")"

IMAGE="active-recall:local"
CANDIDATE="active-recall:candidate"
ROLLBACK="active-recall:previous"

echo "Validating configuration..."
docker compose config --quiet

mkdir -p data backups

echo "Running automated tests..."
docker build --target test .

echo "Building candidate image..."
docker build --target production -t "$CANDIDATE" .

echo "Validating candidate image..."
docker run --rm "$CANDIDATE" --help > /dev/null

if [[ -f data/active_recall.db ]]; then
    echo "Backing up database..."

    BACKUP="backups/active_recall-$(date -u +%Y%m%dT%H%M%SZ).db"

    sqlite3 data/active_recall.db ".backup '$BACKUP'"

    echo "Backup created: $BACKUP"
fi

echo "Initializing database..."
docker run --rm \
    -v "$PWD/data:/data" \
    "$CANDIDATE" init

if docker image inspect "$IMAGE" > /dev/null 2>&1; then
    echo "Preserving previous image..."
    docker tag "$IMAGE" "$ROLLBACK"
fi

echo "Activating new image..."
docker tag "$CANDIDATE" "$IMAGE"

echo "Deployment completed successfully!"