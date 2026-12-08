# Finances

I started building Finances after moving abroad to keep track of what we spend and who paid for what. I use and update it every day, and I'm sharing it here as an example of what I build in my spare time.

## What it does

- Tracks purchases and splits expenses between two people.
- Shows where the money goes and who owes what.
- Keeps a history of grocery prices and estimates what meals cost.

I built it with SvelteKit, TypeScript, FastAPI, and SQLite. The app keeps your data on your computer, and you can export a backup in Settings.

## Download for Windows

[Download from GitHub Releases](https://github.com/AjlaBeca/FinancesApp/releases/latest). Choose the Windows x64 ZIP, extract the whole folder, and open `Finances.exe`. The app uses Microsoft Edge WebView2 and stores your data in `%LOCALAPPDATA%\Finances`.

## Screenshots

These screenshots use made-up data.

**Monthly overview**

![Monthly spending, category totals, and recent purchases](docs/screenshots/overview.png)

**Spending by person**

![Monthly spending split between two people in dark mode](docs/screenshots/analytics.png)

**Grocery purchase history**

![Product quantities and spending broken down by month](docs/screenshots/purchase-patterns.png)

## Run from source

On Windows, with Python 3.11+ and Node.js 22.12+, run these from the project folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm.cmd --prefix frontend ci
.\.venv\Scripts\python.exe scripts/dev.py
```

Open [Finances in your browser](http://127.0.0.1:5173).

## Project layout

- `frontend/` has the SvelteKit interface and browser tests.
- `backend/` has the FastAPI server, SQLite models, migrations, and Python tests.
- `desktop/` has the Windows app launcher code and packaging configuration.
- `scripts/` has tools for running and building the app.
- `docs/` has the screenshots and an example environment file.
- `.github/workflows/` tells GitHub how to build and publish the Windows ZIP when a version tag is pushed.
