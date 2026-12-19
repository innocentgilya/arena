# StudyArena server (Django website + API) for Google Cloud Run.
# Build and deploy with:  gcloud run deploy studyarena --source .   (see DEPLOY.md)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8080

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Collect CSS/JS/images into staticfiles/ (served by WhiteNoise). The values here are
# only for this build step; the real ones come from Cloud Run at run time.
RUN DJANGO_DEBUG=False DJANGO_SECRET_KEY=build-only DATABASE_URL=postgres://build@localhost/build \
    python manage.py collectstatic --noinput

# Run as an ordinary user, not root.
RUN useradd --create-home --uid 10001 app && chown -R app /app
USER app

# One process per container with several threads; Cloud Run adds containers as traffic grows.
CMD exec gunicorn BookShelf.wsgi:application --bind :$PORT --workers 2 --threads 8 --timeout 0 \
    --access-logfile - --error-logfile -
