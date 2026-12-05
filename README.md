# CANIVRO Wholesale

**Offline Windows desktop application — Stock, Accounts, Sales & Purchases**

## Desktop interface update · 0.5.4

Version 0.5.4 introduces an inset photo panel, a clearer sign-in form with inline errors, a password visibility control, and redesigned Stock and Accounts entry cards. Tables and tabs share a consistent native style. Existing authentication, business records and role permissions are preserved. Download the new Windows package and extract it into a separate application folder; launching an older executable continues to show its old interface.

## Download the complete software

[![Download CANIVRO for Windows 64-bit](https://img.shields.io/badge/DOWNLOAD%20CANIVRO-Windows%2064--bit-17365D?style=for-the-badge)](https://github.com/agix-1233/CANIVRO/releases/latest/download/Canivro-win-x64.zip)

**[Download Windows 64-bit (recommended)](https://github.com/agix-1233/CANIVRO/releases/latest/download/Canivro-win-x64.zip)** · [Download Windows 32-bit](https://github.com/agix-1233/CANIVRO/releases/latest/download/Canivro-win-x86.zip) · [All releases](https://github.com/agix-1233/CANIVRO/releases)

These links automatically download the latest published Windows package, including the executable and its required runtime files. Sign in to GitHub using an account with access to this private repository.

1. Download the Windows ZIP using the link above.
2. Right-click the ZIP and choose **Extract All**.
3. Open the extracted folder and double-click **Canivro.exe**.
4. Create your administrator account. ALI is prefilled; choose a password of at least 12 characters.

No Python, Access, browser or internet connection is required after downloading and extracting the Windows package. Keep all extracted files together.

After sign-in, choose **Stock** or **Accounts**. Staff only see the work area allowed by their role; administrators can open either. The two areas use the same local database.

**Do not use the green Code → Download ZIP button:** GitHub automatically generates a source-code archive there, not the compiled application.

> Desktop preview: keep your original Taleb software and verified backups intact until accounting, legacy report parity, printing and workstation acceptance are confirmed.

Supported packaging targets are Windows 10 and 11, x64 and x86. Windows XP cannot run this Python 3.12 package. This desktop release has a local database and does not yet provide a tested central hub with native workstation clients. Do not put the SQLite database on a shared network folder. See [parity and deployment status](docs/release-readiness.md).

The existing database location is unchanged: %LOCALAPPDATA%\\Canivro. Keep a verified backup before upgrading. Do not point a preview release at production data until it passes your workstation acceptance tests. The desktop app reuses the current accounting, import, permissions and PDF generation functions in-process.

The desktop preview provides stock, contacts, documents, reports, label printing, archive import, administration and backups. It is not a claim of full legacy Access parity. The original invoice margins and barcode profiles remain in the existing PDF generators. Compare printouts on the original printer at actual size. Historical journals, exchange rates, statutory reports and legacy-specific workflow parity still need reconciliation.

The sign-in photo fits the available Windows panel as the window changes size. To show your family image, save the original JPG as `%LOCALAPPDATA%\Canivro\login-photo.jpg` (or a PNG as `login-photo.png`). The photo stays inside the sign-in editorial panel with a light silver tint; it is not stored in GitHub. If no custom photo is present, the bundled menswear image is used.

Run from source using Python 3.12:
```
python -m pip install -r requirements.txt
python run_desktop.py
python -m unittest discover -s tests -v
```

The previous browser/server source remains available for development and LAN testing via run_canivro.py, but it is not the default Windows desktop application.

See docs/access-baseline.md, docs/legacy-object-map.md, docs/barcode-printing.md and docs/rollout-and-parity.md for the original Taleb preservation and acceptance criteria.

<details>
<summary>Historical documentation (older browser-based releases; not the current desktop startup instructions)</summary>

# Canivro Wholesale

Canivro is standalone wholesale software with its own application accounts and database. One computer runs the application and keeps the database. Staff on that computer or another workstation use Canivro in a web browser.

## Start on Windows

1. Download **Canivro-win-x64.zip** or **Canivro-win-x86.zip** from [Releases](https://github.com/agix-1233/CANIVRO/releases/latest) and extract the whole ZIP to a normal local folder.
2. Open **Start Canivro.cmd** and create the first administrator when prompted. The browser opens automatically. Keep the server window open as you work.
3. On an empty database use **Import Access data** and choose the Taleb data back end, typically `EstTaleb26T.mdb`. Review the opening totals and choose whether to import or retain an archive.
4. Add staff accounts, categories, and locations in **Administration**. Use **Stock** to add size and color variants and receive stock. Use **Accounts** to add your customers and suppliers. **Sales & purchases** posts invoices and returns.
5. To use your family photo, put the original file at `%LOCALAPPDATA%\Canivro\login-photo.jpg` or `login-photo.png`. The sign-in page keeps the original framing and puts the silver tint on screen.

The ZIP includes the runtime and is unsigned. Windows 11 and Windows 10 x64/x86 are the packaging targets. Windows on Arm can use x64 emulation on supported editions. The Windows build does not depend on Access, Office or an installed Python.

## Shared workstations and storage

Set the main computer to run Canivro while staff are working. Keep its SQLite database on the main computer's local disk. For LAN use run `Canivro.exe --host 0.0.0.0 --behind-https` behind a trusted HTTPS reverse proxy. In that mode bind Canivro to loopback instead if the proxy is on the same main computer. Allow staff through the proxy address and keep the backend port private. `--allow-lan-http` is available for isolated network testing.

The database and backups default to `%LOCALAPPDATA%\Canivro`. Use `--data PATH` to choose a persistent directory. An online backup runs daily during the default 23:00 hour while the server is running. Set another hour with `--backup-hour`. An administrator can back up immediately. Copy completed backups to protected storage on a separate device. To verify a restore, use a new directory and copy a verified archive to `canivro.sqlite3`, then start a separate test instance with `--data` and a different port. The SQLite file contains role assignments and password hashes along with business records.

## What this release covers

- Stock, size and color variants, categories, locations, receipts, issues and transfers.
- Sales and purchase invoices, referenced partial returns, customer and supplier contacts, receipts and payments, cheques and balanced journal vouchers.
- Stock, document, journal, trial-balance and contact-activity reports with CSV export. USD, LBP and EUR are posted and reported separately.
- Original three- and four-across A4 barcode page profiles, design-group batches, document and report PDF print previews, role administration, audit history and database backups.

Use actual shop cases to reconcile production results before choosing a cutover. This release has its own accounting chart, numbering and report layouts. Exchange-rate conversion, tax and statutory reports, cost valuation, period close, and full historical migration require validation and further implementation. The [Access object inventory](docs/legacy-object-map.md) lists the source reports and screens for that comparison. See [migration and printing](docs/standalone-cutover.md) to bring in approved opening data and calibrate labels.

## Source layout

- `canivro/` contains HTTP routes, operations, SQL schema, printing, import, HTML, styles and client code.
- `tests/` contains transaction, access control, barcode, backup and import checks.
- `docs/` holds operational and archive references.
- `legacy-launcher/` keeps the earlier Access launcher source as a historical reference.

Run from source with Python 3.12 and a virtual environment.

```console
python -m pip install -r requirements.txt
python run_canivro.py --open
python -m unittest discover -s tests -v
```

</details>
