<p align="center">
  <img src="static/icon-192.png" alt="" width="72" height="72">
</p>

<h1 align="center">Finances</h1>

<p align="center">Household spending, split expenses, and food costs for two people.</p>

<p align="center">
  <a href="../../releases/latest"><strong>Download for Windows</strong></a>
  · <a href="#screenshots">Screenshots</a>
  · <a href="#run-from-source">Run from source</a>
</p>

Finances is a local-first household ledger. Log a quick purchase or itemize a receipt, split costs the way you agreed, and see who owes whom. Spending charts show both the household total and each person's share. Grocery receipts also power purchase and price history and help estimate the cost of meals.

## Screenshots

Every screenshot uses a fictional household with seven months of grocery receipts, rent, trips, meals, and settlements.

![Household overview with September spending, a daily trend, category breakdown, and recent receipts](docs/screenshots/overview.png)

**Household overview.** See the month at a glance and open a day on the chart to review its purchases.

![Dark mode analytics with monthly bars stacked by each person's share and a table of exact amounts](docs/screenshots/analytics.png)

**Spending analytics.** Compare actual spending by week or month and drill into a period for its daily totals.

![Purchase patterns showing receipt counts, quantities, spending, and a monthly breakdown for sourdough](docs/screenshots/purchase-patterns.png)

**Purchase patterns.** Open a product to see how often you buy it, how much you bought, and what it cost each month.

## Windows desktop

1. Download `Finances-<version>-windows-x64.zip` from [Releases](../../releases/latest).
2. Extract the entire ZIP and open `Finances.exe` inside the `Finances` folder. Keep the executable and its `_internal` folder together.
3. Start with an empty ledger, or restore a Finances backup from **Settings → Data**.

The portable build includes Python and the built frontend. It requires the Microsoft Edge WebView2 Runtime. It opens a native window and runs its API on the Windows loopback interface. The ZIP is unsigned. Your records and desktop profile live under `%LOCALAPPDATA%\Finances`, so you can replace the extracted app when upgrading.

## What you can do

| Feature | How it works |
| --- | --- |
| Spending | Add quick purchases or detailed receipts with item categories and discounts. Search the ledger, view it as a calendar, and archive or restore entries. |
| Splits and settlements | Split equally, by percentage, by a fixed amount, or entirely to one person. Record payments between household members and keep a running balance. |
| Personal totals | See each person's allocated spending plus personal expenses tracked separately from the household ledger. |
| Analytics | Compare daily, weekly, and monthly spending, category totals, merchants, and weekday patterns. Exclude exceptional purchases from typical averages while including them in actual totals. |
| Food | Track quantities and item prices, reuse recipes, and estimate meal costs from receipt history. Logging a meal leaves the ledger totals unchanged. |
| Backups | Download CSV for analysis or a full JSON or SQLite backup. Restore a compatible backup from Settings. |

The app models one two-person household in EUR and is intended for local use without accounts. Amounts are stored as integer cents. A person's settlement balance is what they paid, less their allocated share, plus settlements sent, less settlements received.

## Run from source

Use Python 3.11+ and Node.js 22.12+. On Windows, run from the project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm.cmd ci
.\.venv\Scripts\python.exe scripts/dev.py
```

Open [the development app](http://127.0.0.1:5173) or [the API docs](http://127.0.0.1:8000/docs). The launcher starts both services and applies database migrations. Press Ctrl+C to stop the services. On macOS or Linux, install the same dependencies using `.venv/bin/python` and `npm`, then run Uvicorn and Vite in separate terminals.

To start the native window from source, run `npm.cmd run build` and then `.\.venv\Scripts\pythonw.exe launch.pyw`. Source runs use `backend/data/household.db` by default. Set `DATABASE_URL` to select a different database. `npm.cmd run build` also produces the Node deployment for the browser-installable PWA.

### Recreate the demo screenshots

```powershell
npm.cmd run build
npm.cmd exec -- playwright install chromium
node scripts/capture-screenshots.mjs
```

The capture script starts the built app on a temporary local port, creates a disposable SQLite database, and writes PNGs to `docs/screenshots/`.

### Build a Windows release

From a Windows x64 development setup with x64 Python:

```powershell
.\.venv\Scripts\python.exe -m pip install -r scripts\desktop-requirements.txt
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build-desktop.ps1 -Python .venv\Scripts\python.exe
```

The ZIP and SHA‑256 checksum are written to `dist/`. The GitHub Actions workflow can build a downloadable artifact on demand. Pushing a version tag matching `package.json`, such as `v1.0.0`, publishes the ZIP and checksum to GitHub Releases.

### Checks

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd run check
npm.cmd run test:desktop
```

The desktop browser tests use the built frontend and a disposable SQLite database. Install Chromium with the command above before running them.

## Project layout

- `src/` contains the SvelteKit and TypeScript interface, charts, and service worker.
- `backend/` contains the FastAPI API, SQLAlchemy accounting and SQLite models, and Alembic migrations.
- `desktop.py` and `desktop_host.py` serve the frontend and API inside the pywebview desktop app.
- `scripts/` contains local launchers, Windows packaging, and screenshot generation.
