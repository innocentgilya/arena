# StudyArena

Books and past papers for students, by grade, with learner profiles, a personal shelf,
Q&A, and paid plans through Paystack.

```
StudyArena/
├── BookShelf/           Django settings and URLs
├── web/                 the website (HTML/CSS) for desktop browsers
├── api/, learning/      REST API for the app, and the learning/compete engine  →  /api/...
├── library/, userauths/, payments/, settings/, social/   models from the original site
├── studyarena_app/      Flutter app: Android, iOS (phone + iPad), one codebase
├── Dockerfile, deploy/  Google Cloud Run deployment (see DEPLOY.md)
└── requirements.txt     server dependencies
```

## Run the backend

You need Python 3.10+ and PostgreSQL.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env            # then fill it in: secret key, DATABASE_URL, Paystack test keys
createuser --createdb studyarena --pwprompt && createdb -O studyarena studyarena
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver 0.0.0.0:8000
```

All settings come from `.env` locally and from environment variables in production. Nothing
secret goes in the code. Run the tests with `.venv/bin/python manage.py test`. They need the
database user to be allowed to create databases (`--createdb` above).

To run the Flutter app in the Android emulator against this server:

```bash
flutter emulators --launch Pixel_8a_Edited_API_36
cd studyarena_app && flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

Deploying to Google Cloud: see **DEPLOY.md**.

## Run the app

```bash
cd studyarena_app
flutter pub get
flutter run -d chrome          # web
flutter run -d <android-id>    # Android phone / tablet / emulator
flutter run -d <ios-id>        # iPhone / iPad
```

By default the app looks for the backend on port 8000 of your machine: `localhost` on web and
iOS, `10.0.2.2` on the Android emulator. For a real phone or tablet on your Wi-Fi, or for
production, point it at the server:

```bash
flutter run --dart-define=API_BASE_URL=http://192.168.1.20:8000
flutter build web --dart-define=API_BASE_URL=https://api.yourdomain.com
flutter build apk --dart-define=API_BASE_URL=https://api.yourdomain.com
```

The layout adapts to screen width: bottom tabs on phones, and a side navigation rail on tablets
and in the browser. The web build can be installed to a home screen as a PWA.

## API overview

All endpoints need `Authorization: Bearer <access token>` except register, login, refresh, and plans.

| Endpoint | What it does |
|---|---|
| `POST /api/auth/register/` | `{email, username, password, accept_terms: true, adult_or_allowed: true}` → user + tokens |
| `POST /api/auth/login/` | `{email, password}` → `{access, refresh}` |
| `POST /api/auth/refresh/` | `{refresh}` → new access token |
| `GET  /api/auth/me/` | user, active subscription, profile count |
| `GET/POST /api/profiles/`, `GET/PATCH/DELETE /api/profiles/{id}/` | learner profiles (POST enforces the plan's profile limit) |
| `GET /api/books/?grade=3&subject=Maths&search=alg` | catalog |
| `GET /api/books/{id}/pages/`, `.../pages/{n}/` | page shapes, then one page as a picture marked with the reader's email; needs an active plan. The PDF itself is never sent |
| `GET /api/learn/offline/`, `POST /api/learn/offline/sync/` | questions for practising offline, and the answers saved meanwhile |
| `GET /api/past-papers/…` | same as books |
| `GET/POST /api/profiles/{id}/shelf/` | saved books (`{book: id}`) |
| `PATCH/DELETE /api/profiles/{id}/shelf/{book_id}/` | mark reading / remove |
| `GET /api/plans/` | subscription plans |
| `POST /api/payments/initialize/` | `{plan}` → Paystack checkout URL + reference |
| `POST /api/payments/verify/` | `{reference}` → the server checks with Paystack, then activates the plan |
| `POST /api/payments/webhook/` | Paystack calls this after each payment (signed with the secret key), so plans activate even if the student closes the page |
| `GET/POST /api/questions/`, `POST /api/questions/{id}/answers/` | Q&A, posted as `{profile: id, …}` |
| `GET /api/meta/` | grade and subject lists |

## Payments and renewals

- A plan starts when Paystack confirms payment: either when the student returns from Paystack, or through the webhook, whichever comes first. Activating twice is harmless.
- **Renewing early adds the new days after the current plan ends**, so nobody loses days.
- **Renewal reminders:** `manage.py send_renewal_reminders` (add `--dry-run` to preview) emails the account holder 3 days before the end, on the last day, and once within a week after it ends. Each goes once per payment. Locally the emails print to the console. In production a daily schedule runs it (DEPLOY.md, step 8). The same command also sends the exam reminders learners set with "Remind me" on the home page (alone: `manage.py send_exam_reminders`).
- The website home and account pages, and the app's Home screen, show a "plan ends in N days / has ended" banner with a Renew button.
- Payments › Payments in the admin shows how each plan was paid (card, mobile money...), and Payments › Renewal reminders shows what was sent.

## Production notes

- Deployment, secrets, database and storage are covered in **DEPLOY.md**.
- With `DJANGO_DEBUG=False` the server requires `DJANGO_SECRET_KEY` and `DATABASE_URL`, sends
  HTTPS-only cookies and security headers, and keeps uploads in a private Cloud Storage bucket
  (`GS_BUCKET_NAME`).
- Only set `CORS_ALLOWED_ORIGINS` if a Flutter web build is served from another address.
- Books open as page pictures, and `screen_protector` blocks screenshots while one is open.
- The app never sells plans, names a price or links to the plans page: Apple and Google forbid it.

## Learning paths, practice and exams

The app's Home, Learn and Exams tabs come from the `learning` app (API under `/api/learn/`).

- **Syllabus:** Kenyan 8-4-4 (Forms 1–4) and CBC (Grades 7–9) maths topics. Load or refresh them with:
  ```bash
  .venv/bin/python manage.py seed_kenya_maths
  ```
  This also adds the learning paths (levels) and their starter questions **as drafts**. Running it again skips anything already there.
  - 8-4-4: Algebraic Expressions, Linear Equations (Form 1); Indices and Logarithms, Pythagoras' Theorem, Quadratic Expressions and Equations I, Trigonometry I, Gradient and Equations of Straight Lines (Form 2); Further Logarithms, Probability, Surds (Form 3).
  - CBC: Fractions (Grade 7); Rates, Ratio, Proportions and Percentages (Grade 8).
  - The questions live in `learning/syllabus/logarithms.py`, `paths_844.py` and `paths_cbc.py`. A test checks those files are well formed.
- **Only approved questions reach students.** Staff accounts review them at **/review/** on the website (also in the account menu as *Review questions*). It shows each question with the maths, the correct answer and the working. Approve or reject one at a time, or tick several and use *Approve selected*. Use *Edit* to fix a question in the admin. The admin list (**Learning › Questions**, filter *Status = Draft*, action *Approve*) still works too.
- **Upload questions from Excel:** staff open **/manage/questions/** (also in the account menu), download the template, fill it in, then choose the file and any diagram pictures. The page checks every row and shows a preview before saving. Rows with mistakes and repeats are left out, and the rest are saved as drafts for review. The code is in `learning/question_import.py`.
- **AI-drafted questions** (saved as drafts for you to review):
  ```bash
  ant auth login   # or set ANTHROPIC_API_KEY
  .venv/bin/python manage.py draft_questions --topic "Indices and Logarithms" --count 20
  ```
  Use `--dry-run` to preview without saving. The command uses `claude-opus-5-5` with server-side refusal fallbacks enabled.
- **Game rules:** correct answers earn 10 XP (more for harder questions), wrong answers 2 XP. A level is mastered when the latest answers in it reach the level's accuracy target. That unlocks the next level. Daily goals and streaks (with streak freezes) are tracked per profile.
- **Custom exams** draw random approved questions from the topics a student picks, with an optional timer. They are marked on the server.

## Compete: weekly challenges, monthly exams, tournaments, leaderboards and trophies

- **Weekly challenge**: every Monday (Nairobi time) a 15-question, 20-minute challenge is created automatically for each syllabus from approved questions. Everyone gets the same questions and one attempt, ranked by score and then speed, plus 25 XP for taking part. Edit a challenge's questions in the admin under **Learning › Challenges and monthly exams**. When the week closes, the top 10 earn placing trophies (Top ten, Podium, Champion), which are celebrated the next time each winner opens the app.
- **Monthly exam**: on the 1st of each month, a 40-question, 60-minute mock paper is created for each syllabus, spread across topics and ordered from easier to harder. One attempt, ranked like the weekly challenge, 75 XP for taking part, and placing trophies when the month ends.
- **Tournaments**: knockout competitions in rounds. Learners join until the first round closes, sit each round once inside its window, and only the best `advance` of each round go through; the final decides the winner. The top three get prize XP (the winner's amount, then half, then a quarter) and trophies. A tournament can be limited to one grade and to chosen topics, and later rounds lean towards harder questions. Rounds settle on their own the first time anyone opens the tournament after a round closes; the admin action *Settle closed rounds now* does it on demand.
  - Create one in the admin under **Learning › Tournaments** (add rounds inline), or with the standard format:
    `.venv/bin/python manage.py create_tournament --title "Form 3 Maths Cup" --curriculum ke-844 --starts 2027-01-11 --rounds 3 --days 7 --grade "Grade 11" --prize "Certificate and 300 XP"`
    (3 rounds: Qualifier → top 32, Semi-final → top 8, Final.)
- **Leaderboards**: XP this week or all time, for everyone, the learner's school, or their grade. Learners appear by first name and last initial.
- **Trophies**: 37 trophies in bronze, silver, gold and diamond, defined in `learning/achievements.py` (streaks, questions answered, levels and topics mastered, fast and perfect exams, challenges, monthly exams, tournaments, XP).
- **Celebrations**: trophies, mastered levels, new XP levels, daily goals and great exam results play a sound and show confetti and a card, on the web and in the app. The speaker button in the web top bar turns sounds off. The sounds are generated by `tools/make_sounds.py`.
- **API**: `/api/learn/challenges/current/` (add `kind=monthly` for the monthly exam), `/api/learn/tournaments/`, `/api/learn/tournaments/<id>/`, `/api/learn/tournaments/<id>/join/`, `/api/learn/tournaments/<id>/rounds/<n>/start/`, `/api/learn/challenges/<id>/start/`, `/api/learn/challenges/<id>/leaderboard/`, `/api/learn/leaderboard/`, `/api/learn/trophies/`. Answer and exam-submit responses include `celebrations`.
- The front page photos of students with a phone, tablet and laptop are free stock photos from Pexels (photos 5965930, 6437607 and 5896921 on pexels.com).
