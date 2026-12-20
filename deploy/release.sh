#!/usr/bin/env bash
# Release a new version of the StudyArena server to Cloud Run.
#   1. builds the server image with Cloud Build,
#   2. runs database migrations with that image (Cloud Run job "studyarena-migrate")
#      and points the daily reminders job at it,
#   3. switches the live service to the new image.
# First-time setup is in DEPLOY.md. Usage:  deploy/release.sh
set -euo pipefail

PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null)}"
REGION="${REGION:-africa-south1}"
SERVICE="${SERVICE:-studyarena}"
REPO="${REPO:-studyarena}"

if [ -z "$PROJECT_ID" ]; then
  echo "Set PROJECT_ID or run: gcloud config set project YOUR_PROJECT_ID" >&2
  exit 1
fi

cd "$(dirname "$0")/.."
TAG="$(date +%Y%m%d-%H%M%S)"
if git rev-parse --short HEAD >/dev/null 2>&1; then TAG="$TAG-$(git rev-parse --short HEAD)"; fi
IMAGE="$REGION-docker.pkg.dev/$PROJECT_ID/$REPO/server:$TAG"

echo "==> Building $IMAGE"
gcloud builds submit --project "$PROJECT_ID" --region "$REGION" --tag "$IMAGE" .

echo "==> Running database migrations"
gcloud run jobs update studyarena-migrate --project "$PROJECT_ID" --region "$REGION" --image "$IMAGE"
gcloud run jobs execute studyarena-migrate --project "$PROJECT_ID" --region "$REGION" --wait

if gcloud run jobs describe studyarena-reminders --project "$PROJECT_ID" --region "$REGION" >/dev/null 2>&1; then
  gcloud run jobs update studyarena-reminders --project "$PROJECT_ID" --region "$REGION" --image "$IMAGE"
fi

echo "==> Deploying the service"
gcloud run deploy "$SERVICE" --project "$PROJECT_ID" --region "$REGION" --image "$IMAGE"

echo "==> Live at: $(gcloud run services describe "$SERVICE" --project "$PROJECT_ID" --region "$REGION" --format='value(status.url)')"
