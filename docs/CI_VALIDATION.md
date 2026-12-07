# DeliveryIQ validation without the Windows database

The additional quality workflow runs Python 3.13, the complete offline pytest
suite, Ruff lint and formatting checks, and a disposable SQL Server 2022
Developer container with generated synthetic data. It checks the exact branch
HEAD rather than the PR merge ref. Results are evidence for the tested source
revision and fixture only, not Snapshot #1 or Power BI Desktop.

The SQL job generates a masked ephemeral password, binds the database to
runner loopback, refuses a preexisting project database, creates all required
objects, loads six synthetic CSVs, checks idempotent replay, runs validation
and independent delivery reconciliation, exports baseline and BI views,
reconciles raw commercial cents, and evaluates the snapshot builder. No
production connection, real Olist data or publishable aggregate is involved.
The local SQL Server and Power BI Desktop release gates remain mandatory.

## Recover local runtime prerequisites

Preserve the existing checkout and uncommitted Codex files. Inspect
`git status --short` and commit only reviewed, non-secret code/docs before
synchronizing with the remote. No raw CSVs, .env files or private exports.

In Windows PowerShell, inspect available interpreters and drivers:

```powershell
py -0p
Get-OdbcDriver | Where-Object Name -eq 'ODBC Driver 18 for SQL Server' |
    Select-Object Name, Platform
Get-Service | Where-Object Name -match '^MSSQL' |
    Select-Object Name, Status
```

If 3.13 is missing, install the official Python 3.13 x64 distribution
using the approved host installer. Then, from the repository root:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -c "import pyodbc; print(pyodbc.drivers())"
.\.venv\Scripts\python.exe -m pytest -q -m "not sqlserver"
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

If package downloads fail, use the host's approved network or an offline
wheelhouse. Do not lower the Python requirement to make the tests pass.
SQLCMD and its missing resource DLL are not required for Python-based SQL
connectivity. Use SSMS for deployment and pyodbc for the data pipeline once
the correct host, ODBC 18 driver, database and authorized SQL login are
available. The existing project uses SQL authentication; a running Windows
service does not prove that TCP/IP or SQL authentication is enabled.
Keep credentials only in the ignored .env, never in chat.

After installing dependencies, follow BI_V2_HANDOFF.md for real-source
validation, SQL deployment, local exports and Power BI integration. Do not
copy CI synthetic results into the production dashboard.
