# SpendWise

A personal monthly expense tracker for US dollars and Cambodian riel, built with
Flask, SQLite, SQLAlchemy, Bootstrap 5 and Chart.js.

## Run it on your computer

You need Python 3.11 or newer.

**Windows**

```
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

**macOS or Linux**

```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:5000 and create an account. The database is created for you
at `instance/spendwise.db`. Back up that file to back up all your data.

If port 5000 is in use, set another one first: `set PORT=8000` on Windows (Command
Prompt), `export PORT=8000` on macOS or Linux.

## Run the tests

```
python -m pytest
```

## Where things are

```
run.py               starts the site on your computer
wsgi.py              starts the site on a server
config.py            settings, read from .env
app/
  __init__.py        builds the app, error pages, security headers
  models.py          database tables
  forms.py           forms and server-side checks
  constants.py       categories, currencies, default exchange rate
  routes/            one file per section of the site
  services/          calculations: currency, budgets, goals, charts, reports
  templates/         HTML pages (_macros.html has the reusable pieces)
  static/css/app.css colours and layout
  static/js/         app.js (forms, theme, dialogs) and charts.js
  static/vendor/     Bootstrap, Chart.js, icons and fonts, so no internet is needed
tests/               automated tests
```

## How the numbers work

- **Balance** is income minus expenses. Money added to a savings goal is still yours,
  so it shows under Savings and is not subtracted from the balance.
- **Remaining budget** uses the "All spending" limit if the month has one. Otherwise it
  adds up the category limits and the spending in those categories.
- **Currency**: each record keeps the amount and currency you typed. Totals are converted
  when a page opens, using the rate in Settings. Changing the rate also changes the
  converted totals of past months, but never the records. New accounts start at
  4,100 riel for 1 dollar; set your own rate in Settings.

## Put it on Vercel

Vercel's servers are temporary, so a SQLite file saved there disappears and everyone is
logged out. SpendWise therefore uses an online Postgres database on Vercel. Your own
computer keeps using SQLite.

1. In the Vercel project, open **Storage**, create a **Neon** Postgres database and connect
   it to the project. This adds `DATABASE_URL` for you.
2. Open **Settings > Environment Variables** and add `SECRET_KEY`. Create the value with
   `python3 -c "import secrets; print(secrets.token_hex(32))"`. Keep it the same from then
   on: changing it logs everyone out.
3. Redeploy. The tables are created on the first visit.

Always open the project's main address (shown under **Domains**). Each deployment also gets
its own address with random letters, and browsers keep a separate login for each one.

## Put it on another server

1. Set these environment variables on the server (see `.env.example`):
   - `SECRET_KEY`: a long random string
   - `HTTPS_ONLY=1`: once the site is served over HTTPS
   - `BEHIND_PROXY=1`: on hosts such as Render or Railway, or behind Nginx
2. Start it with the included `Dockerfile` or `Procfile`, or run
   `gunicorn --workers 1 --threads 4 wsgi:app` on Linux.
3. Keep the `instance/` folder on a **persistent disk**. On hosts that erase files at each
   deploy, the SQLite database would be lost.

Keep one worker: login attempt limits are counted in that process's memory.

The app creates missing tables but does not alter existing ones. If you later add a column
to `models.py`, add Flask-Migrate or update the table yourself.

There is no "forgot password" email, because that needs an email service.
