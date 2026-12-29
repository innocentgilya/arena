# Deploying StudyArena to Google Cloud

This guide puts the StudyArena **server** (the Django website and the API the phone and tablet app use) on Google Cloud. You do the first-time setup once (about an hour). After that, each release is one command: `deploy/release.sh`.

| Part | Google Cloud service | Notes |
|---|---|---|
| Website + API | **Cloud Run** (service `studyarena`) | Runs the `Dockerfile`. Adds copies as traffic grows and scales down to zero when idle. |
| Database | **Cloud SQL for PostgreSQL** (`studyarena-db`) | Daily automatic backups. |
| Uploads (PDFs, covers, profile pictures) | **Cloud Storage** bucket, **private** | PDFs are streamed through Django, which checks the subscription. Images get links that expire after 2 hours. |
| Passwords and keys | **Secret Manager** | Nothing secret is stored in the code or in git. |
| Database updates | **Cloud Run job** (`studyarena-migrate`) | Runs `manage.py migrate` before each release. |
| Renewal reminders | **Cloud Run job** (`studyarena-reminders`) + **Cloud Scheduler** | Emails plans ending soon, every morning at 9:00 Nairobi time. |

Region: `africa-south1` (Johannesburg), the closest to Kenya. If Google says a service isn't available there, use `europe-west1` throughout.

Rough cost for a pilot: **USD 15–40 a month**. Most of it is the always-on database. Set a budget alert (step 10) so you're never surprised.

---

## 0. Before you start (security)

1. **Change the Railway database password.** It was committed to git in `BookShelf/.env` and is still in old commits, so treat it as public. Change it in the Railway dashboard, or delete that database if you no longer use it.
2. **Make new Paystack keys.** The old *test* keys were written in `settings.py`, which is in git, so regenerate them in the Paystack dashboard (Settings › API Keys & Webhooks). Keep **live** keys only in Secret Manager, never in a file.
3. **Install the Google Cloud CLI** and sign in:
   ```bash
   brew install --cask google-cloud-sdk
   gcloud auth login
   ```
4. Create a project with billing turned on at https://console.cloud.google.com, then:
   ```bash
   export PROJECT_ID=your-project-id
   export REGION=africa-south1
   gcloud config set project $PROJECT_ID
   ```

## 1. Turn on the services

```bash
gcloud services enable run.googleapis.com sqladmin.googleapis.com secretmanager.googleapis.com \
  cloudbuild.googleapis.com artifactregistry.googleapis.com storage.googleapis.com iamcredentials.googleapis.com cloudscheduler.googleapis.com

gcloud artifacts repositories create studyarena --repository-format=docker --location=$REGION
```

## 2. An identity for the server

The server runs as its own service account, with only the permissions it needs.

```bash
gcloud iam service-accounts create studyarena-run --display-name="StudyArena server"
export SA=studyarena-run@$PROJECT_ID.iam.gserviceaccount.com

gcloud projects add-iam-policy-binding $PROJECT_ID --member=serviceAccount:$SA --role=roles/cloudsql.client
gcloud projects add-iam-policy-binding $PROJECT_ID --member=serviceAccount:$SA --role=roles/secretmanager.secretAccessor
# Lets the server sign short-lived image links without a key file:
gcloud iam service-accounts add-iam-policy-binding $SA --member=serviceAccount:$SA --role=roles/iam.serviceAccountTokenCreator
```

## 3. The database

```bash
gcloud sql instances create studyarena-db --database-version=POSTGRES_17 --edition=ENTERPRISE \
  --tier=db-f1-micro --region=$REGION --storage-size=10 --storage-auto-increase \
  --backup-start-time=23:00   # 23:00 UTC = 02:00 in Nairobi

gcloud sql databases create studyarena --instance=studyarena-db
export DB_PASSWORD=$(python3 -c "import secrets; print(secrets.token_urlsafe(24))")
gcloud sql users create studyarena --instance=studyarena-db --password="$DB_PASSWORD"
export CONN=$PROJECT_ID:$REGION:studyarena-db
```

`db-f1-micro` is the cheapest size and fine for a pilot (Google gives it no uptime guarantee). Move up to `db-g1-small` or a dedicated-core size as you grow: `gcloud sql instances patch studyarena-db --tier=...`.

## 4. The storage bucket for uploads

```bash
export BUCKET=$PROJECT_ID-studyarena-media
gcloud storage buckets create gs://$BUCKET --location=$REGION \
  --uniform-bucket-level-access --public-access-prevention
gcloud storage buckets add-iam-policy-binding gs://$BUCKET --member=serviceAccount:$SA --role=roles/storage.objectAdmin

# Copy your current uploads (book PDFs, covers, profile pictures) from this computer:
gcloud storage rsync media gs://$BUCKET --recursive
```

## 5. Secrets

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50), end='')" | gcloud secrets create django-secret-key --data-file=-
printf '%s' "postgres://studyarena:$DB_PASSWORD@%2Fcloudsql%2F$PROJECT_ID%3A$REGION%3Astudyarena-db/studyarena" \
  | gcloud secrets create database-url --data-file=-
printf '%s' 'sk_live_or_test_...' | gcloud secrets create paystack-secret-key --data-file=-
printf '%s' 'pk_live_or_test_...' | gcloud secrets create paystack-public-key --data-file=-
printf '%s' 'your-smtp-password' | gcloud secrets create email-password --data-file=-   # see step 8
```

The database address points at the Cloud SQL connection socket (`/cloudsql/PROJECT:REGION:INSTANCE`, written with `%2F` and `%3A` because it sits inside a URL). To change a secret later, use `gcloud secrets versions add NAME --data-file=-`, then redeploy.

## 6. Copy your data into Cloud SQL

This copies your local PostgreSQL database (users, profiles, questions, books, payments) into Cloud SQL through Google's secure proxy.

```bash
brew install cloud-sql-proxy
cloud-sql-proxy $CONN --port 5433 &          # leave it running in this terminal

pg_dump --no-owner --no-privileges "$(grep ^DATABASE_URL .env | cut -d= -f2-)" \
  | psql "postgres://studyarena:$DB_PASSWORD@127.0.0.1:5433/studyarena"

kill %1                                       # stop the proxy
```

To start with an empty database instead, skip this step. The migrate job in step 7 creates the tables, and you then create an admin with `manage.py createsuperuser` through the proxy.

## 7. First deploy

```bash
export IMAGE=$REGION-docker.pkg.dev/$PROJECT_ID/studyarena/server:first
gcloud builds submit --region $REGION --tag $IMAGE .

COMMON=(--region $REGION --service-account $SA
  --set-env-vars "DJANGO_DEBUG=False,GS_BUCKET_NAME=$BUCKET,GS_SA_EMAIL=$SA"
  --set-secrets "DJANGO_SECRET_KEY=django-secret-key:latest,DATABASE_URL=database-url:latest,PAYSTACK_SECRET_KEY=paystack-secret-key:latest,PAYSTACK_PUBLIC_KEY=paystack-public-key:latest,EMAIL_HOST_PASSWORD=email-password:latest")

# The job that updates the database before each release:
gcloud run jobs create studyarena-migrate --image $IMAGE "${COMMON[@]}" \
  --set-cloudsql-instances $CONN --command python --args manage.py,migrate,--noinput
gcloud run jobs execute studyarena-migrate --region $REGION --wait

# The website + API:
gcloud run deploy studyarena --image $IMAGE "${COMMON[@]}" \
  --add-cloudsql-instances $CONN --allow-unauthenticated \
  --cpu 1 --memory 1Gi --min-instances 0 --max-instances 4 --concurrency 40
```

Django only answers requests for addresses it knows, so tell it the address Cloud Run gave you:

```bash
export URL=$(gcloud run services describe studyarena --region $REGION --format='value(status.url)')
gcloud run services update studyarena --region $REGION \
  --update-env-vars "DJANGO_ALLOWED_HOSTS=${URL#https://},CSRF_TRUSTED_ORIGINS=$URL,SITE_URL=$URL"
echo $URL
```

Open the URL: the StudyArena front page should load. Sign in, open a book, and open `/admin/`.

`--min-instances 0` is cheapest, but the first visit after a quiet spell takes a few seconds while the server starts. Set `--min-instances 1` (a few dollars a month more) once you have real users.

## 8. Payments webhook and renewal reminders

**Paystack webhook.** Paystack tells the server about every successful payment, even when the student closes the page before returning to StudyArena. In the Paystack dashboard › Settings › API Keys & Webhooks, set the **Webhook URL** to:

```
https://YOUR-CLOUD-RUN-URL/api/payments/webhook/
```

Do this separately for test mode and live mode. The server only accepts webhooks signed with your Paystack secret key.

**Email.** Password resets and reminders need an email provider that offers SMTP. Brevo, Mailgun, SendGrid and Zoho all have free or cheap plans, as does Google Workspace if you use it. Verify your sending domain with the provider so emails don't land in spam. Put the password in the `email-password` secret (step 5), then:

```bash
gcloud run services update studyarena --region $REGION --update-env-vars \
  "EMAIL_HOST=smtp-relay.brevo.com,EMAIL_PORT=587,EMAIL_HOST_USER=you@example.com,DEFAULT_FROM_EMAIL=StudyArena <hello@yourdomain.com>"
```

**Daily reminders.** This is a job that emails plans ending in 3 days, ending today, or ended in the last week, and sends the exam reminders learners asked for, plus a schedule that runs it every morning:

```bash
gcloud run jobs create studyarena-reminders --image $IMAGE "${COMMON[@]}" \
  --set-cloudsql-instances $CONN --command python --args manage.py,send_renewal_reminders
gcloud run jobs update studyarena-reminders --region $REGION --update-env-vars \
  "SITE_URL=$URL,EMAIL_HOST=smtp-relay.brevo.com,EMAIL_PORT=587,EMAIL_HOST_USER=you@example.com,DEFAULT_FROM_EMAIL=StudyArena <hello@yourdomain.com>"

gcloud run jobs add-iam-policy-binding studyarena-reminders --region $REGION \
  --member=serviceAccount:$SA --role=roles/run.invoker
gcloud scheduler jobs create http studyarena-reminders --location $REGION \
  --schedule "0 9 * * *" --time-zone "Africa/Nairobi" --http-method POST \
  --uri "https://run.googleapis.com/v2/projects/$PROJECT_ID/locations/$REGION/jobs/studyarena-reminders:run" \
  --oauth-service-account-email $SA
```

If Cloud Scheduler isn't offered in `africa-south1`, create only the schedule in `europe-west1`; it can still start the job in Johannesburg. To try it straight away, run `gcloud run jobs execute studyarena-reminders --region $REGION --wait`. Each reminder goes once per payment, so running it twice is harmless. The admin (Payments › Renewal reminders) shows what was sent.

## 9. Point the apps at the server

- **Phone and tablet app:** build it with the new address:
  ```bash
  cd studyarena_app
  flutter build apk --release --dart-define=API_BASE_URL=$URL      # Android
  flutter build ipa --dart-define=API_BASE_URL=$URL                # iPhone/iPad (needs Xcode)
  ```
- **Flutter web build on another address** (only if you host it): add that address to `CORS_ALLOWED_ORIGINS` on the service.
- **Social sign-in (Google, Microsoft, Apple):** in `/admin/` › Sites, change `example.com` to your domain, and add the new callback URLs in each provider's console.

## 10. Releasing updates

After the first deploy, every update is:

```bash
deploy/release.sh
```

It builds the image, runs `migrate` with it, then switches traffic to the new version. Cloud Run keeps old versions, so to undo a bad release, send traffic back to the previous revision in the Cloud Run console (Revisions tab).

## 11. Keep an eye on it

- **Budget alert:** Billing › Budgets & alerts › create a budget (e.g. USD 50) with email alerts.
- **Logs and errors:** Cloud Run › studyarena › Logs. Django errors appear there.
- **Backups:** Cloud SQL › studyarena-db › Backups. They run daily, and Google keeps 7 by default.

## 12. Your own domain (later)

When you have a domain (e.g. `studyarena.co.ke`):

1. Connect it to the service. Cloud Run's own domain mapping isn't offered in every region, so if `africa-south1` doesn't have it, put **Firebase Hosting** (simplest) or a **load balancer** in front of Cloud Run.
2. Update the Paystack webhook URL and `SITE_URL` (the address used in email links) to the new domain.
3. Add the domain: `--update-env-vars "^@^DJANGO_ALLOWED_HOSTS=studyarena.co.ke,www.studyarena.co.ke@CSRF_TRUSTED_ORIGINS=https://studyarena.co.ke,https://www.studyarena.co.ke"` (the `^@^` lets the values contain commas).
4. Once everything has worked over HTTPS for a few weeks, raise `DJANGO_HSTS_SECONDS` to `31536000` (one year).
