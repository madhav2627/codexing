# Codexing — Private Competitive Coding & Learning Platform

**Codexing** is a full-stack private coding education and competitive programming platform built with **Flask**, **SQLAlchemy + Alembic**, **Tailwind CSS**, **Monaco Editor**, **Chart.js**, and **Judge0 CE** integration.

Designed with a minimal Linear/Vercel/GitHub-inspired dark-first UI (with light theme switching), Codexing combines structured interactive courses, a LeetCode-style problem solver with hidden test case grading, a VS Code-like Practice IDE, weekly timed contests, leaderboards, achievements, and a role-based Admin Panel.

---

## Core Capabilities

### Student Workspace
- **Minimal Dashboard**: Personalized greeting, active language badge, 4 compact stats (Problems Solved, Total XP, Streak, Global Rank), Continue Learning card, Today's Daily Challenge with countdown, Recent Activity, and Friends Leaderboard preview.
- **Interactive Learn Path**: Complete **15-module Python curriculum** with explanations, runnable examples, step-by-step breakdowns, common mistakes, quizzes, an embedded Monaco playground, and linked practice problems.
- **Problems Platform**: **52 curated Python challenges** across 14 categories with search, difficulty/topic/status filters, sorting, real-world case studies, hints, custom input testing, public + hidden test case grading, and submission history.
- **Practice IDE**: Three-pane Monaco Editor workspace with language selector, saved snippets, previous session history, stdin/stdout panels, and isolated execution.
- **Weekly Contests**: Upcoming, active, and past coding contests with registration, server-side deadline validation, contest standings, and submission history.
- **Leaderboard, Daily Challenge & Gamification**: Daily/Weekly/Monthly/All-Time leaderboards driven by idempotent `xp_transactions`, coding streaks, and 8 automatically unlocked achievement badges.
- **Community & Notifications**: Friends activity feed, problem-linked discussions and comments, and an in-app notification dropdown and history page.

### Admin Panel (`HOST` & `ADMIN` RBAC)
- **Role-Based Access Control**: Strict backend authorization separating `STUDENT`, `ADMIN`, and `HOST` (only `HOST` can manage roles and global platform settings).
- **Problem Manager & Bulk Import/Export**: Full structured problem editor, draft/publish/archive, duplicate, reference solution testing, **JSON/CSV bulk upload with validation preview**, and full JSON export.
- **Learning Content & Test Case Managers**: Manage modules, quizzes, practice checks, and public/hidden test cases.
- **Student & Invitation Management**: Approve, suspend, or reactivate accounts, generate/revoke private invitation codes, and manage roles.
- **Contest Manager, Chart.js Analytics & Platform Settings**: Schedule/start/end contests, inspect submission analytics, broadcast announcements, and monitor compiler health.

---

## Tech Stack

- **Backend**: Python 3.12, Flask 3, Flask-SQLAlchemy, Flask-Migrate (Alembic), Flask-Limiter, Gunicorn
- **Database**: SQLite (local development) / PostgreSQL (production)
- **Frontend**: HTML5, Tailwind CSS, JavaScript, Monaco Editor, Chart.js
- **Code Execution**: Judge0 CE (RapidAPI or self-hosted Docker via `docker-compose.judge0.yml`) + restricted Python local subprocess sandbox (`python -I -B`, AST import/builtin guard)

---

## Project Structure

```text
├── app/
│   ├── __init__.py          # App factory, CSRF, security headers, /healthz
│   ├── config.py            # Development / Testing / Production configs
│   ├── extensions.py        # SQLAlchemy, Flask-Migrate, Flask-Limiter
│   ├── cli.py               # `flask seed` and `flask create-host` commands
│   ├── auth/                # Server-side DB sessions, scrypt hashing, RBAC, email
│   ├── compiler/            # Judge0 CE client + isolated Python sandbox
│   ├── models/              # 25+ relational models
│   ├── routes/              # Modular REST APIs and dedicated HTML pages
│   ├── seeds/               # Roles, languages, 15 Python modules, 52 problems
│   ├── services/            # XP ledger, achievements, daily challenge, bulk import
│   ├── static/              # Compiled Tailwind CSS, JS helpers, Monaco & Chart.js
│   └── templates/           # Auth, Student, and Admin views
├── migrations/              # Alembic schema migrations
├── tests/                   # Pytest suite (workflows, RBAC, seed verification)
├── render.yaml              # Render Blueprint (Web Service + PostgreSQL)
├── docker-compose.judge0.yml
├── Dockerfile
├── Procfile
├── start.bat                # Windows one-click app launcher
├── start-admin.bat          # Windows one-click Admin Panel launcher
└── run.py
```

---

## Running Locally (Windows / macOS / Linux)

### Windows Quick Launch
- Double-click **`start.bat`** to start Codexing and open `http://127.0.0.1:5000`.
- Double-click **`start-admin.bat`** to launch/open the Admin Panel at `http://127.0.0.1:5000/admin`.

### Manual Setup
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env

$env:FLASK_APP="run.py"
.\.venv\Scripts\flask.exe db upgrade
.\.venv\Scripts\flask.exe seed
.\.venv\Scripts\python.exe run.py
```
*(Linux/macOS: activate `.venv/bin/activate`, run `export FLASK_APP=run.py`, then the same `flask` commands.)*

### Running Automated Tests
```powershell
.\.venv\Scripts\pytest.exe -v
```

---

## Hosting on Render (Recommended)

Codexing includes a ready-to-deploy **`render.yaml`** Blueprint and PostgreSQL support.

### Option A: One-Click Blueprint Deploy (Easiest)
1. Push this repository to GitHub (`https://github.com/madhav2627/codexing.git`).
2. Sign in to [Render](https://render.com) and click **New +** &rarr; **Blueprint**.
3. Connect the `madhav2627/codexing` repository. Render reads `render.yaml` and automatically provisions:
   - **`codexing-db`** (Managed PostgreSQL)
   - **`codexing`** (Python Web Service)
4. When prompted by Render for unsynced environment variables, enter:
   - `HOST_EMAIL`: Your admin email (e.g., `mp7553696@gmail.com`)
   - `HOST_PASSWORD`: Your chosen admin password
   - *(Optional)* `JUDGE0_API_URL` & `JUDGE0_API_KEY` (leave blank if using the built-in Python sandbox initially; set `COMPILER_PROVIDER=judge0` once configured)
5. Click **Apply**. On first startup, Render automatically runs `flask db upgrade`, seeds the 15 Python modules + 52 problems (`--no-demo-users`), creates your `HOST` account, and starts Gunicorn.

### Option B: Manual Render Web Service + PostgreSQL
1. In Render, create a **PostgreSQL** database (`codexing-db`) and copy its **Internal Database URL**.
2. Create a **New Web Service** connected to `madhav2627/codexing`:
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**:
     ```bash
     sh -c "flask db upgrade && flask seed --no-demo-users && flask create-host && exec gunicorn --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120 run:app"
     ```
   - **Health Check Path**: `/healthz`
3. Add Environment Variables:
   - `FLASK_APP=run.py`
   - `FLASK_ENV=production`
   - `SECRET_KEY=<generate a strong random string>`
   - `DATABASE_URL=<Internal Database URL from Render Postgres>`
   - `SESSION_COOKIE_SECURE=true`
   - `REQUIRE_EMAIL_VERIFICATION=false` *(set to `true` after configuring `MAIL_SERVER`, `MAIL_USERNAME`, `MAIL_PASSWORD`)*
   - `COMPILER_PROVIDER=local_sandbox` *(or `judge0` with `JUDGE0_API_URL` + `JUDGE0_API_KEY`)*
   - `HOST_NAME=Madhav`
   - `HOST_EMAIL=<your admin email>`
   - `HOST_PASSWORD=<your admin password>`
   - `DEFAULT_INVITE_CODE=CREW-2026`

### Enabling Multi-Language Judge0 CE in Production
To support **C, C++, Java, and JavaScript** alongside Python in production:
1. Obtain a Judge0 CE endpoint (RapidAPI `https://judge0-ce.p.rapidapi.com` or self-hosted via `docker-compose.judge0.yml`).
2. In Render Environment Variables, set:
   - `COMPILER_PROVIDER=judge0`
   - `JUDGE0_API_URL=https://judge0-ce.p.rapidapi.com` *(or your Judge0 server URL)*
   - `JUDGE0_API_KEY=<your key>`

### Enabling Password Reset & Verification Emails on Render
Render Free Tier blocks outbound SMTP ports (`25`, `465`, `587`), so standard SMTP servers (like `smtp.gmail.com`) cannot connect on free instances. Codexing supports HTTPS email APIs out of the box:
- **Option 1 (Resend or Brevo HTTPS API — works on Render Free Tier)**:
  - Create a free API key at [Resend](https://resend.com) or [Brevo](https://www.brevo.com), and add `RESEND_API_KEY` (or `BREVO_API_KEY`) + `MAIL_FROM` in Render Environment Variables.
- **Option 2 (Admin One-Time Reset Link — zero setup)**:
  - Admins / Host can open **Admin Panel &rarr; Student Management** and click **Reset Link** next to any student to generate and copy a one-time 60-minute password reset link directly.
