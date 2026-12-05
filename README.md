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
